"""Create-only Search SDK operation and fail-closed configuration tests."""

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

from scripts.deployment_auth import ProvisioningError
from scripts.provision_search import (
    DEFAULT_DEFINITION, apply_index, index_model, main, provision_index,
)
from tests.test_provision_connections import SUBSCRIPTION, service_error


ENDPOINT = "https://demo-search.search.windows.net"


def response(payload):
    return SimpleNamespace(name=payload["name"], fields=[
        SimpleNamespace(name=field["name"], type=field["type"],
                        key=field.get("key", False), searchable=False, hidden=False)
        for field in payload["fields"]])


class SearchProvisioningTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(DEFAULT_DEFINITION.read_text())
        self.operations = SimpleNamespace(get_index=AsyncMock(), create_index=AsyncMock())
        self.context = SimpleNamespace(search=self.operations, sdk=object(),
                                       deadline=time.monotonic() + 30)

    def execute(self):
        with patch("scripts.provision_search.index_model", return_value="typed-index"):
            return asyncio.run(apply_index(self.payload, self.context))

    def test_offline_cli_previews_sdk_create_only_post_without_execution(self):
        get_env = os.environ.get
        def guarded_get(key, *args):
            if key in {"AZURE_AI_SEARCH_ENDPOINT", "AZURE_SUBSCRIPTION_ID", "AUTOPILOT_STATE_INDEX"}:
                self.fail("live environment")
            return get_env(key, *args)
        with patch("scripts.provision_search.os.environ.get",
                   side_effect=guarded_get), \
                patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("SDK")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([]), 0)
        result = json.loads(output.getvalue())
        self.assertFalse(result["applied"])
        self.assertEqual(result["create_request"]["body"], self.payload)
        self.assertEqual(result["create_request"]["method"], "POST")
        self.assertEqual(result["create_request"]["path"], "/indexes?api-version=2025-09-01")

    def test_sdk_create_only_and_readback_then_existing_no_write(self):
        self.operations.get_index.side_effect = [service_error(404), response(self.payload)]
        self.operations.create_index.return_value = response(self.payload)
        self.assertEqual(self.execute()["status"], "created")
        self.operations.create_index.assert_awaited_once_with("typed-index")
        self.assertEqual(self.operations.get_index.await_count, 2)
        self.operations.create_index.reset_mock()
        self.operations.get_index.side_effect = [response(self.payload)]
        self.assertEqual(self.execute()["status"], "existing")
        self.operations.create_index.assert_not_awaited()

    def test_typed_fields_use_hidden_false_and_single_key(self):
        sdk = SimpleNamespace(SearchField=Mock(), SearchIndex=Mock())
        index_model(sdk, self.payload)
        fields = [call.kwargs for call in sdk.SearchField.call_args_list]
        self.assertEqual([f["name"] for f in fields], [f["name"] for f in self.payload["fields"]])
        self.assertEqual([f["name"] for f in fields if f["key"]], ["id"])
        self.assertTrue(all(f["hidden"] is False and f["searchable"] is False for f in fields))
        self.assertTrue(all("retrievable" not in f for f in fields))
        self.assertEqual(sdk.SearchIndex.call_args.kwargs["name"], self.payload["name"])

    def test_schema_conflict_at_lookup_write_and_readback_stops(self):
        for stage in ("lookup", "create", "readback"):
            bad = response(self.payload)
            bad.fields[1].hidden = True
            self.operations.get_index.side_effect = (
                [bad] if stage == "lookup" else
                [service_error(404), bad if stage == "readback" else response(self.payload)])
            self.operations.create_index.return_value = bad if stage == "create" else response(self.payload)
            with self.assertRaisesRegex(ProvisioningError, "schema_conflict"):
                self.execute()

    def test_create_race_is_not_upsert_or_retry(self):
        for status in (409, 412, 403, 429, 500):
            self.operations.get_index.reset_mock()
            self.operations.create_index.reset_mock()
            self.operations.get_index.side_effect = [service_error(404)]
            self.operations.create_index.side_effect = service_error(status)
            with self.assertRaises(ProvisioningError) as raised:
                self.execute()
            self.assertEqual(raised.exception.status, status)
            self.assertEqual(self.operations.get_index.await_count, 1)
            self.assertEqual(self.operations.create_index.await_count, 1)
            self.assertNotIn("private", str(raised.exception))

    def test_failed_lookup_never_creates(self):
        for value in (service_error(401), service_error(500), SimpleNamespace(name="wrong")):
            self.operations.get_index.side_effect = [value]
            with self.assertRaises(ProvisioningError):
                self.execute()
            self.operations.create_index.assert_not_awaited()

    def test_invalid_input_and_admission_gate_every_apply(self):
        with patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("SDK")):
            for mutate in (lambda p: p.update(name="bad/index"),
                           lambda p: p["fields"][0].update(key=False),
                           lambda p: p["fields"][1].update(retrievable=False),
                           lambda p: p["fields"].append(deepcopy(p["fields"][0]))):
                bad = deepcopy(self.payload)
                mutate(bad)
                with self.assertRaisesRegex(ProvisioningError, "definition_invalid"):
                    provision_index(bad, ENDPOINT, apply=True)
            with self.assertRaisesRegex(ProvisioningError, "endpoint_invalid"):
                provision_index(self.payload, ENDPOINT + "?private", apply=True)
        with self.assertRaisesRegex(ProvisioningError, "sdk_acquisition_unverified"):
            provision_index(self.payload, ENDPOINT, apply=True,
                            env={"AZURE_SUBSCRIPTION_ID": SUBSCRIPTION})


if __name__ == "__main__":
    unittest.main()
