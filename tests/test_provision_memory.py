"""Memory SDK call contracts, with no installed SDK impersonation."""

import asyncio
from contextlib import redirect_stdout
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import io
import json
import os
from types import SimpleNamespace
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch

from scripts.deployment_auth import ProvisioningError
from scripts.provision_memory import (
    DEFAULT_DEFINITION, apply_store, main, provision_store, store_model,
)
from tests.test_provision_connections import SUBSCRIPTION, service_error


ENDPOINT = "https://example.services.ai.azure.com/api/projects/program-coordinator"


def response(payload):
    options = deepcopy(payload["definition"]["options"])
    options["default_ttl_seconds"] = timedelta(seconds=options["default_ttl_seconds"])
    definition = {**payload["definition"], "options": SimpleNamespace(**options)}
    return SimpleNamespace(object="memory_store", id="store-id", name=payload["name"],
                           created_at=datetime.now(timezone.utc),
                           updated_at=datetime.now(timezone.utc),
                           definition=SimpleNamespace(**definition))


class MemoryProvisioningTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(DEFAULT_DEFINITION.read_text())
        self.operations = SimpleNamespace(get=AsyncMock(), create=AsyncMock())
        self.context = SimpleNamespace(
            project=SimpleNamespace(beta=SimpleNamespace(memory_stores=self.operations)),
            sdk=object(), deadline=time.monotonic() + 30)

    def execute(self):
        with patch("scripts.provision_memory.store_model", return_value="typed-definition"):
            return asyncio.run(apply_store(self.payload, self.context))

    def test_dry_run_is_stdlib_and_does_not_read_live_environment(self):
        get_env = os.environ.get
        def guarded_get(key, *args):
            if key.startswith("FOUNDRY_"):
                self.fail("live environment")
            return get_env(key, *args)
        with patch("scripts.provision_memory.os.environ.get",
                   side_effect=guarded_get), \
                patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("SDK")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([]), 0)
        self.assertEqual(json.loads(output.getvalue()), {"status": "validated", "applied": False})

    def test_create_with_typed_definition_and_readback_then_reuse(self):
        self.operations.get.side_effect = [service_error(404), response(self.payload)]
        self.operations.create.return_value = response(self.payload)
        self.assertEqual(self.execute(), {"status": "created", "applied": True})
        self.operations.create.assert_awaited_once_with(
            name=self.payload["name"], definition="typed-definition")
        self.assertEqual(self.operations.get.await_count, 2)
        self.operations.create.reset_mock()
        self.operations.get.side_effect = [response(self.payload)]
        self.assertEqual(self.execute()["status"], "existing")
        self.operations.create.assert_not_awaited()

    def test_ttl_constructor_uses_duration_not_legacy_integer(self):
        sdk = SimpleNamespace(MemoryStoreDefaultOptions=Mock(),
                              MemoryStoreDefaultDefinition=Mock())
        for ttl in (0, 86400, 2_147_483_647):
            self.payload["definition"]["options"]["default_ttl_seconds"] = ttl
            store_model(sdk, self.payload)
            kwargs = sdk.MemoryStoreDefaultOptions.call_args.kwargs
            self.assertEqual(kwargs["default_ttl_seconds"], timedelta(seconds=ttl))
            self.assertIs(kwargs["procedural_memory_enabled"], False)
            self.assertIs(kwargs["chat_summary_enabled"], False)

    def test_existing_ttl_or_model_conflicts_do_not_update_or_create(self):
        for mutate in (lambda r: setattr(r.definition, "chat_model", "different"),
                       lambda r: setattr(r.definition.options, "default_ttl_seconds", 0),
                       lambda r: setattr(r.definition.options, "chat_summary_enabled", True)):
            bad = response(self.payload)
            mutate(bad)
            self.operations.get.side_effect = [bad]
            with self.assertRaisesRegex(ProvisioningError, "configuration_conflict"):
                self.execute()
            self.operations.create.assert_not_awaited()

    def test_failed_read_or_create_conflict_does_not_retry(self):
        for status in (401, 403, 409, 429, 500):
            self.operations.get.side_effect = [service_error(status)]
            with self.assertRaises(ProvisioningError) as raised:
                self.execute()
            self.assertEqual(raised.exception.status, status)
            self.assertNotIn("private", str(raised.exception))
            self.operations.create.assert_not_awaited()
        self.operations.get.side_effect = [service_error(404)]
        self.operations.create.side_effect = service_error(409)
        with self.assertRaisesRegex(ProvisioningError, "configuration_conflict"):
            self.execute()
        self.assertEqual(self.operations.create.await_count, 1)

    def test_sdk_datetime_identity_and_write_readback_are_checked(self):
        for stage in ("create", "readback"):
            bad = response(self.payload)
            bad.created_at = 1
            self.operations.get.side_effect = [service_error(404),
                                               bad if stage == "readback" else response(self.payload)]
            self.operations.create.return_value = bad if stage == "create" else response(self.payload)
            with self.assertRaisesRegex(ProvisioningError, "response_invalid"):
                self.execute()
        self.operations.get.side_effect = [SimpleNamespace(name="wrong")]
        with self.assertRaisesRegex(ProvisioningError, "response_invalid"):
            self.execute()

    def test_invalid_definition_endpoint_and_admission_block_before_sdk(self):
        with patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("SDK")):
            for endpoint in ("http://example.com", ENDPOINT + "?secret=hidden"):
                with self.assertRaisesRegex(ProvisioningError, "endpoint_invalid"):
                    provision_store(self.payload, endpoint, apply=True)
            invalid = deepcopy(self.payload)
            invalid["definition"]["options"]["default_ttl_seconds"] = True
            with self.assertRaisesRegex(ProvisioningError, "definition_invalid"):
                provision_store(invalid, ENDPOINT, apply=True)
        with self.assertRaisesRegex(ProvisioningError, "sdk_acquisition_unverified"):
            provision_store(self.payload, ENDPOINT, apply=True,
                            env={"AZURE_SUBSCRIPTION_ID": SUBSCRIPTION})


if __name__ == "__main__":
    unittest.main()
