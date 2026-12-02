"""Creation-only day-one setup sequence, prevalidation and existing-resource readback."""

import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy
import json
import time
from types import SimpleNamespace as Model
import unittest
from unittest.mock import AsyncMock, Mock, patch

from scripts.configure_project import configure
from scripts.deployment_auth import ProvisioningError
from scripts.provision_memory import DEFAULT_DEFINITION
from src.program_coordinator.shared_documents import FIELDS
from test_hosted_deployment import inputs
from test_ingest_markdown import schema_model
from test_knowledge import native_environment, topic_config
from test_provision_connections import CONFIG, service_error


class ConfigureProjectTests(unittest.TestCase):
    def setUp(self):
        self.env, self.deployment, self.agent = inputs(False)
        self.memory = json.loads(DEFAULT_DEFINITION.read_text())
        self.events = []
        async def missing_store(name):
            self.events.append("check-store")
            raise service_error(404)
        async def missing_index(name):
            self.events.append("check-index")
            raise service_error(404)
        self.context = Model(
            deadline=time.monotonic() + 30, sdk=Model(
                SearchIndex=Mock(side_effect=lambda **kw: Model(**kw)),
                SearchField=Mock(side_effect=lambda **kw: Model(**kw))),
            project=Model(beta=Model(memory_stores=Model(get=AsyncMock(side_effect=missing_store)))),
            search=Model(get_index=AsyncMock(side_effect=missing_index), create_index=AsyncMock()))

    def run_setup(self):
        @asynccontextmanager
        async def lifecycle(env, **kwargs):
            self.assertEqual(kwargs["project_endpoint"], env["FOUNDRY_PROJECT_ENDPOINT"])
            self.assertEqual(kwargs["search_endpoint"], env["AZURE_AI_SEARCH_ENDPOINT"])
            self.assertEqual(kwargs["search_api_version"], "2025-09-01")
            self.events.append("open")
            yield self.context
            self.events.append("close")
        async def connections(*args):
            self.events.append("connections")
            return {"applied": True}
        async def memory(*args):
            self.events.append("create-store")
            return {"applied": True}
        async def create_index(schema):
            self.events.append("create-index")
            self.assertEqual([f.name for f in schema.fields], list(FIELDS))
            return schema
        # preflight both schemas, then each creation checks missing and reads back.
        from scripts.project_config import compose
        schemas = compose(self.env, self.agent, self.deployment["runtime_sources"])["shared_indexes"]
        responses = iter([
            service_error(404), service_error(404),
            service_error(404), schema_model(schemas[0]),
            service_error(404), schema_model(schemas[1])])
        async def get_index(name):
            self.events.append("check-index")
            value = next(responses)
            if isinstance(value, Exception):
                raise value
            return value
        self.context.search.get_index.side_effect = get_index
        self.context.search.create_index.side_effect = create_index
        with patch("scripts.configure_project.session", lifecycle), \
                patch("scripts.configure_project.apply_connections", connections), \
                patch("scripts.configure_project.apply_store", memory):
            return configure(self.env, CONFIG, self.memory, apply=True, agent=self.agent,
                             runtime_sources=self.deployment["runtime_sources"])

    def test_preflights_every_existing_store_and_shared_index_then_creates_exact_shared_schema(self):
        result = self.run_setup()
        self.assertEqual(self.events, [
            "open", "check-store", "check-index", "check-index", "connections", "create-store",
            "check-index", "create-index", "check-index", "check-index", "create-index",
            "check-index", "close"])
        self.assertEqual(self.context.search.get_index.await_count, 6)
        self.assertEqual(len(result["shared_indexes"]), 2)
        self.assertEqual({row["status"] for row in result["shared_indexes"]}, {"created"})
        self.assertNotIn(self.env["AUTOPILOT_STATE_INDEX"],
                         {row["index"] for row in result["shared_indexes"]})
        self.assertEqual(result["readiness"], "source_configured_not_live_verified")

    def test_incompatible_existing_schema_or_store_stops_all_mutations(self):
        for kind in ("store", "index"):
            @asynccontextmanager
            async def lifecycle(*args, **kwargs):
                yield self.context
            self.context.project.beta.memory_stores.get.side_effect = (
                None if kind == "store" else service_error(404))
            self.context.project.beta.memory_stores.get.return_value = Model(object="wrong")
            self.context.search.get_index.side_effect = None
            self.context.search.get_index.return_value = Model(name="wrong", fields=[])
            with patch("scripts.configure_project.session", lifecycle), \
                    patch("scripts.configure_project.apply_connections") as connections, \
                    patch("scripts.configure_project.apply_store") as store, \
                    self.assertRaises(ProvisioningError):
                configure(self.env, CONFIG, self.memory, apply=True, agent=self.agent,
                          runtime_sources=self.deployment["runtime_sources"])
            connections.assert_not_called()
            store.assert_not_called()
            self.context.search.create_index.assert_not_called()

    def test_invalid_scope_and_blocked_graph_apply_precede_any_auth(self):
        bad = deepcopy(self.deployment["runtime_sources"])
        bad["instances"]["atlas-primary"]["shared_owner"] = "foreign"
        for env, sources, knowledge in (
                (self.env, bad, None),
                ({**self.env, **native_environment()}, self.deployment["runtime_sources"], topic_config())):
            with patch("scripts.configure_project.session", side_effect=AssertionError("auth")), \
                    self.assertRaises(ProvisioningError):
                configure(env, CONFIG, self.memory, apply=True, agent=self.agent,
                          runtime_sources=sources, knowledge=knowledge)


if __name__ == "__main__":
    unittest.main()
