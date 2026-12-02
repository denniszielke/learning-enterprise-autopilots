"""Source-contract tests, not installed SDK/service compatibility evidence."""

import asyncio
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import os
from types import SimpleNamespace
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch

from scripts.configure_project import configure
from scripts.deployment_auth import ProvisioningError
from scripts.provision_connections import (
    CONNECTION_TYPE, apply_connections, connection_model, connection_plan,
    main, provision_connections, validate_config,
)
from scripts.provision_memory import DEFAULT_DEFINITION


SUBSCRIPTION = "00000000-1111-2222-3333-444444444444"
BASE = f"/subscriptions/{SUBSCRIPTION}/resourceGroups/demo/providers/"
PROJECT = BASE + "Microsoft.CognitiveServices/accounts/demo-foundry/projects/program-coordinator"
CONFIG = {"api_version": "2025-06-01", "tools": []}


def environment():
    return {
        "AZURE_SUBSCRIPTION_ID": SUBSCRIPTION,
        "foundryAccountId": PROJECT.rsplit("/projects/", 1)[0],
        "foundryProjectId": PROJECT,
        "FOUNDRY_PROJECT_ENDPOINT":
            "https://demo-foundry.services.ai.azure.com/api/projects/program-coordinator",
        "searchServiceId": BASE + "Microsoft.Search/searchServices/demo-search",
        "AZURE_AI_SEARCH_ENDPOINT": "https://demo-search.search.windows.net",
        "AZURE_AI_SEARCH_CONNECTION_NAME": "shared-knowledge-search",
        "AZURE_AI_SEARCH_CONNECTION_ID": PROJECT + "/connections/shared-knowledge-search",
        "AZURE_CONTAINER_REGISTRY_RESOURCE_ID":
            BASE + "Microsoft.ContainerRegistry/registries/demoacr",
        "AZURE_CONTAINER_REGISTRY_NAME": "demoacr",
        "AZURE_CONTAINER_REGISTRY_ENDPOINT": "demoacr.azurecr.io",
        "AZURE_CONTAINER_REGISTRY_CONNECTION_NAME": "acr-connection",
        "AZURE_CONTAINER_REGISTRY_CONNECTION_ID": PROJECT + "/connections/acr-connection",
        "FOUNDRY_MEMORY_STORE_NAME": "program-coordinator-private",
        "MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME": "memory-chat",
        "MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME": "memory-embedding",
    }


class HTTPFixture:
    """Compatibility sentinel used by knowledge tests; no production transport."""

    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def __call__(self, *args):
        self.calls.append(args)
        raise AssertionError("legacy HTTP must not be called")


def service_error(status):
    error = Exception("private service content")
    error.status_code = status
    return error


def response(item):
    properties = item["properties"]
    return SimpleNamespace(id=item["id"], name=item["name"], type=CONNECTION_TYPE,
                           properties=SimpleNamespace(
                               category=properties["category"], auth_type=properties["authType"],
                               target=properties["target"], is_shared_to_all=False,
                               use_workspace_managed_identity=True,
                               metadata=deepcopy(properties["metadata"]), error=None,
                               shared_user_list=[], credentials=None))


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        self.env = environment()
        self.plan = connection_plan(self.env, CONFIG)
        self.operations = SimpleNamespace(get=AsyncMock(), create=AsyncMock())
        self.context = SimpleNamespace(
            management=SimpleNamespace(projects=SimpleNamespace(
                get=AsyncMock(return_value=SimpleNamespace(id=PROJECT))),
                project_connections=self.operations),
            sdk=object(), deadline=time.monotonic() + 30)

    def execute(self, config=CONFIG):
        with patch("scripts.provision_connections.connection_model", return_value="typed-model"):
            return asyncio.run(apply_connections(self.env, config, self.context))

    def test_dry_run_and_cli_validation_never_load_sdk(self):
        with patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("SDK import")):
            self.assertFalse(provision_connections(self.env, CONFIG)["applied"])
            self.assertFalse(configure(self.env, CONFIG,
                                      json.loads(DEFAULT_DEFINITION.read_text()))["applied"])
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(["--validate-config"]), 0)
            self.assertEqual(json.loads(output.getvalue())["status"], "config_validated")

    def test_create_and_drift_replacement_use_scoped_sdk_put_and_confirm_readback(self):
        self.operations.get.side_effect = [
            service_error(404), response(self.plan[0]),
            service_error(404), response(self.plan[1])]
        self.operations.create.side_effect = [response(item) for item in self.plan]
        result = self.execute()
        self.assertEqual([r["status"] for r in result["connections"]], ["created", "created"])
        self.assertEqual(self.operations.get.await_count, 4)
        self.operations.create.assert_any_await(
            "demo", "demo-foundry", "program-coordinator", "acr-connection",
            connection="typed-model")
        drift = response(self.plan[0])
        drift.properties.target = "old.azurecr.io"
        self.operations.get.reset_mock()
        self.operations.get.side_effect = [drift, response(self.plan[0]), response(self.plan[1])]
        self.operations.create.reset_mock()
        self.operations.create.side_effect = None
        self.operations.create.return_value = response(self.plan[0])
        self.assertEqual(self.execute()["connections"][0]["status"], "updated")
        self.assertEqual(self.operations.create.await_count, 1)

    def test_existing_connections_reuse_without_tool_registration(self):
        self.operations.get.side_effect = [response(item) for item in self.plan]
        config = {**CONFIG, "tools": [{"adapter": "enterprise_memory", "type": "azure_ai_search",
                                     "connection_name": "shared-knowledge-search"}]}
        result = self.execute(config)
        self.operations.create.assert_not_awaited()
        self.assertEqual(result["tool_connections_applied"], 1)
        self.assertFalse(result["agent_tools_registered"])
        self.assertFalse(result["toolbox_created"])

    def test_keyless_typed_models_do_not_supply_credentials(self):
        sdk = SimpleNamespace(ManagedIdentityAuthTypeConnectionProperties=Mock(),
                              AADAuthTypeConnectionProperties=Mock(),
                              ConnectionPropertiesV2BasicResource=Mock())
        for item in self.plan:
            connection_model(sdk, item)
        for constructor in (sdk.ManagedIdentityAuthTypeConnectionProperties,
                            sdk.AADAuthTypeConnectionProperties):
            kwargs = constructor.call_args.kwargs
            self.assertNotIn("credentials", kwargs)
            self.assertIs(kwargs["is_shared_to_all"], False)
            self.assertIs(kwargs["use_workspace_managed_identity"], True)
            self.assertEqual(kwargs["shared_user_list"], [])
            self.assertIn("ResourceId", kwargs["metadata"])

    def test_failed_or_invalid_reads_never_become_create_and_errors_are_sanitized(self):
        for value in (service_error(401), service_error(403), service_error(429),
                      service_error(503), SimpleNamespace(id="wrong"), None):
            self.operations.get.side_effect = [value]
            with self.subTest(value=value), self.assertRaises(ProvisioningError) as raised:
                self.execute()
            self.assertNotIn("private", str(raised.exception))
            self.operations.create.assert_not_awaited()

    def test_readback_identity_sharing_and_auth_drift_fail(self):
        for mutate in (lambda r: setattr(r, "name", "wrong"),
                       lambda r: setattr(r.properties, "shared_user_list", ["other"]),
                       lambda r: setattr(r.properties, "credentials", {"secret": "private"}),
                       lambda r: setattr(r.properties, "auth_type", "ApiKey")):
            bad = response(self.plan[0])
            mutate(bad)
            self.operations.get.side_effect = [service_error(404), bad]
            self.operations.create.return_value = response(self.plan[0])
            with self.assertRaises(ProvisioningError):
                self.execute()

    def test_prevalidation_and_real_admission_block_all_apply_paths(self):
        memory = json.loads(DEFAULT_DEFINITION.read_text())
        with patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("SDK import")):
            with self.assertRaisesRegex(ProvisioningError, "output_mismatch"):
                configure({**self.env, "FOUNDRY_MEMORY_STORE_NAME": "different"},
                          CONFIG, memory, apply=True)
            with self.assertRaisesRegex(ProvisioningError, "unsupported"):
                validate_config({**CONFIG, "tools": [{"adapter": "work_iq"}]})
        for operation in (
                lambda: provision_connections(self.env, CONFIG, apply=True),
                lambda: configure(self.env, CONFIG, memory, apply=True)):
            with self.assertRaisesRegex(ProvisioningError, "sdk_acquisition_unverified"):
                operation()
        with self.assertRaisesRegex(ProvisioningError, "legacy_transport_unsupported"):
            configure(self.env, CONFIG, memory, apply=True, token_provider=lambda: "bypass")


if __name__ == "__main__":
    unittest.main()
