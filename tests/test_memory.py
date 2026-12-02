"""Foundry REST contracts verified offline, not cloud integration verification."""

import copy
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from src.program_coordinator.memory import (
    FoundryMemory, HTTPTransport, MemoryError, MemorySettings, TOKEN_SCOPE,
)
from memory_transport import FakeMemoryTransport, memory_adapter


ROOT = Path(__file__).resolve().parents[1]


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((ROOT / "config/local-demo.json").read_text())
        self.transport = FakeMemoryTransport()
        self.memory = memory_adapter(self.config, self.transport)

    def execute(self, operation, value=None, owner="owner-atlas", instance="atlas-primary"):
        return self.memory.execute(operation, owner, instance, "briefing_format", value)

    def item(self, memory_id="mem_1", content=None, scope=None):
        return {"memory_id": memory_id, "kind": "user_profile", "updated_at": 1795593600,
                "scope": scope or self.memory._scope("owner-atlas", "atlas-primary"),
                "content": content or '{"preference":"briefing_format","value":"compact"}'}

    def response(self, result, status=200):
        self.memory._transport = lambda *args: (status, json.dumps(result).encode())

    def test_direct_create_update_and_scoped_list_contract(self):
        self.assertEqual(self.execute("remember", "compact"), {"remembered": True})
        self.assertEqual(self.execute("remember", "detailed"), {"remembered": True})
        self.assertEqual(self.execute("recall"), "detailed")
        self.assertEqual(len(self.transport.items), 1)
        writes = [call for call in self.transport.requests
                  if not urlsplit(call[1]).path.endswith("items:list")]
        self.assertEqual(len(writes), 2)
        create, update = writes
        self.assertEqual(create[0], "POST")
        self.assertTrue(create[1].endswith("/items?api-version=v1"))
        self.assertEqual(create[3], {
            "scope": self.memory._scope("owner-atlas", "atlas-primary"), "kind": "user_profile",
            "content": '{"preference":"briefing_format","value":"compact"}'})
        self.assertTrue(update[1].endswith("/items/mem_1?api-version=v1"))
        self.assertEqual(update[3], {"content": '{"preference":"briefing_format","value":"detailed"}'})
        for method, url, headers, body, timeout in self.transport.requests:
            self.assertEqual(headers["Foundry-Features"], "MemoryStores=V1Preview")
            self.assertEqual(headers["Authorization"], "Bearer offline-test-token")
            self.assertEqual(headers["Accept"], "application/json")
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, 30)
            if urlsplit(url).path.endswith("items:list"):
                self.assertEqual(method, "POST")
                self.assertEqual(body, {"scope": self.memory._scope("owner-atlas", "atlas-primary")})
                self.assertNotIn("scope=", url)

    def test_partition_scope_is_stable_nonidentifying_and_namespace_bound(self):
        self.execute("remember", "compact")
        self.assertIsNone(self.execute("recall", owner="owner-boreal"))
        self.assertIsNone(self.execute("recall", instance="atlas-secondary"))
        self.memory = memory_adapter(self.config, self.transport)
        self.assertEqual(self.execute("recall"), "compact")
        config = copy.deepcopy(self.config)
        config["private_memory"]["namespace"] = "another-application"
        self.memory = memory_adapter(config, self.transport)
        self.assertIsNone(self.execute("recall"))
        for call in self.transport.requests:
            self.assertNotIn("owner-atlas", call[1])
            self.assertNotIn("atlas-primary", json.dumps(call[3]))

    def test_paginated_exact_recall_and_update_find_later_page(self):
        for number in range(101):
            item = self.item(f"unrelated_{number}", content="An unrelated memory.")
            self.transport.items[item["memory_id"]] = item
        self.transport.items["mem_target"] = self.item("mem_target")
        self.assertEqual(self.execute("recall"), "compact")
        second = self.transport.requests[1]
        self.assertEqual(parse_qs(urlsplit(second[1]).query)["after"], ["unrelated_99"])
        self.execute("remember", "detailed")
        self.assertEqual(json.loads(self.transport.items["mem_target"]["content"])["value"],
                         "detailed")
        self.assertEqual(len(self.transport.items), 102)

    def test_forget_deletes_only_matching_items_and_confirms_absence(self):
        self.transport.items["mem_1"] = self.item()
        self.transport.items["mem_2"] = self.item("mem_2", content="Other memory")
        self.transport.items["mem_3"] = self.item("mem_3", scope="other-scope")
        self.assertEqual(self.execute("forget"), {"forgotten": True})
        self.assertEqual(set(self.transport.items), {"mem_2", "mem_3"})
        self.assertEqual(self.execute("forget"), {"forgotten": False})
        deletion = [call for call in self.transport.requests if call[0] == "DELETE"][0]
        self.assertIsNone(deletion[3])
        self.assertTrue(deletion[1].endswith("/items/mem_1?api-version=v1"))

    def test_duplicate_preferences_fail_recall_and_update_but_can_be_forgotten(self):
        self.transport.items["mem_1"] = self.item()
        self.transport.items["mem_2"] = self.item("mem_2")
        for operation, value in (("recall", None), ("remember", "detailed")):
            with self.assertRaisesRegex(MemoryError, "^memory_preference_conflict$"):
                self.execute(operation, value)
        self.assertEqual(self.execute("forget"), {"forgotten": True})
        self.assertEqual(self.transport.items, {})

    def test_cross_scope_service_response_never_recalled_updated_or_deleted(self):
        for operation, value in (("recall", None), ("remember", "compact"), ("forget", None)):
            calls = []
            def transport(*args):
                calls.append(args)
                return 200, json.dumps({"data": [self.item(scope="foreign")],
                                        "has_more": False}).encode()
            self.memory._transport = transport
            with self.assertRaisesRegex(MemoryError, "^memory_scope_mismatch$"):
                self.execute(operation, value)
            self.assertEqual(len(calls), 1)

    def test_invalid_stored_preference_does_not_default_or_mutate(self):
        for content in ('{"preference":"briefing_format","value":"secret-canary"}',
                        '{"preference":"briefing_format","value":[]}'):
            self.response({"data": [self.item(content=content)], "has_more": False})
            with self.assertRaisesRegex(MemoryError, "^invalid_stored_preference$"):
                self.execute("recall")

    def test_malformed_responses_and_pagination_fail_closed(self):
        cases = [
            {}, {"data": [], "has_more": 1},
            {"data": [], "has_more": True, "last_id": "cursor"},
            {"data": [self.item()], "has_more": True, "last_id": "wrong"},
            {"data": [self.item(), self.item()], "has_more": False},
            {"data": [{"memory_id": "mem_1"}], "has_more": False},
            {"data": [{**self.item(), "kind": []}], "has_more": False},
            {"data": [{**self.item(), "memory_id": ".."}], "has_more": False},
            {"memories": [], "has_more": False}, {"error": {"message": "private-canary"}},
        ]
        for result in cases:
            with self.subTest(result=result):
                self.response(result)
                with self.assertRaisesRegex(MemoryError, "^memory_response_invalid$"):
                    self.execute("recall")
        for raw in (b"not-json", b"\xff", b"[]"):
            self.memory._transport = lambda *args: (200, raw)
            with self.assertRaisesRegex(MemoryError, "^memory_response_invalid$"):
                self.execute("recall")

    def test_page_limit_fails_without_partial_result_or_mutation(self):
            count = 0
            def transport(*args):
                nonlocal count
                count += 1
                item = self.item(f"page_{count}", content="Unrelated memory")
                return 200, json.dumps({"data": [item], "has_more": True,
                                        "last_id": item["memory_id"]}).encode()
            self.memory._transport = transport
            with self.assertRaisesRegex(MemoryError, "^memory_pagination_limit$"):
                self.execute("remember", "compact")
            self.assertEqual(count, 100)

    def test_repeated_cursor_does_not_loop_or_return_partial_recall(self):
        self.response({"data": [self.item()], "has_more": True, "last_id": "mem_1"})
        with self.assertRaisesRegex(MemoryError, "^memory_response_invalid$"):
            self.execute("recall")

    def test_delete_response_requires_true_matching_id_and_object(self):
        for deletion in ({}, {"deleted": False},
                         {"object": "memory_store.item.deleted", "memory_id": "wrong",
                          "deleted": True},
                         {"object": "memory_store.item.deleted", "memory_id": "mem_1",
                          "deleted": 1}):
            def transport(method, *args):
                result = ({"data": [self.item()], "has_more": False}
                          if method == "POST" else deletion)
                return 200, json.dumps(result).encode()
            self.memory._transport = transport
            with self.assertRaisesRegex(MemoryError, "^memory_deletion_unconfirmed$"):
                self.execute("forget")

    def test_delete_acknowledgement_without_removal_is_not_success(self):
        def transport(method, *args):
            result = ({"data": [self.item()], "has_more": False} if method == "POST" else
                      {"object": "memory_store.item.deleted", "memory_id": "mem_1",
                       "deleted": True})
            return 200, json.dumps(result).encode()
        self.memory._transport = transport
        with self.assertRaisesRegex(MemoryError, "^memory_deletion_unconfirmed$"):
            self.execute("forget")

    def test_write_response_and_readback_must_confirm_value(self):
        for result in (self.item(scope="foreign"),
                       self.item(content='{"preference":"briefing_format","value":"detailed"}')):
            def transport(method, url, *args):
                response = ({"data": [], "has_more": False}
                            if urlsplit(url).path.endswith("items:list") else result)
                return 200, json.dumps(response).encode()
            self.memory._transport = transport
            with self.assertRaises(MemoryError):
                self.execute("remember", "compact")
        def transport(method, url, *args):
            result = ({"data": [], "has_more": False}
                      if urlsplit(url).path.endswith("items:list") else self.item())
            return 200, json.dumps(result).encode()
        self.memory._transport = transport
        with self.assertRaisesRegex(MemoryError, "^memory_write_unconfirmed$"):
            self.execute("remember", "compact")

    def test_http_errors_preserve_status_without_private_error_body(self):
        for status, reason in ((401, "memory_authentication_failed"),
                               (403, "memory_authorization_failed"),
                               (404, "memory_service_error"),
                               (429, "memory_rate_limited"), (503, "memory_service_error"),
                               (302, "memory_service_error")):
            self.response({"error": {"message": "secret-canary"}}, status)
            with self.assertRaisesRegex(MemoryError, "^" + reason + "$") as error:
                self.execute("recall")
            self.assertEqual(error.exception.status, status)
            self.assertNotIn("canary", str(error.exception))

    def test_missing_token_and_timeout_are_not_absent_preferences(self):
        for token in (None, "", "token\ncanary"):
            self.memory._token_provider = lambda scope: token
            with self.assertRaisesRegex(MemoryError, "^memory_authentication_missing$"):
                self.execute("recall")
        self.assertEqual(self.transport.requests, [])
        self.memory._token_provider = lambda scope: "offline-token"
        self.memory._transport = Mock(side_effect=TimeoutError("private-canary"))
        with self.assertRaisesRegex(MemoryError, "^memory_timeout$"):
            self.execute("recall")

    def test_token_provider_gets_documented_scope_on_every_request(self):
        provider = Mock(return_value="offline-token")
        self.memory._token_provider = provider
        self.execute("remember", "compact")
        self.assertEqual(provider.call_count, 3)
        self.assertTrue(all(call.args == (TOKEN_SCOPE,) for call in provider.call_args_list))

    def test_deadline_is_total_across_pages_not_reset_per_request(self):
        self.response({"data": [self.item()], "has_more": True, "last_id": "mem_1"})
        with patch("src.program_coordinator.memory.time.monotonic",
                   side_effect=[0, 0, 1, 31]):
            with self.assertRaisesRegex(MemoryError, "^memory_timeout$"):
                self.execute("recall")

    def test_configuration_rejects_legacy_version_and_untrusted_endpoints(self):
        for field, value in (("api_version", "2025-11-15-preview"),
                             ("timeout_seconds", True), ("timeout_seconds", float("nan")),
                             ("endpoint_env", "lowercase"), ("namespace", "")):
            config = copy.deepcopy(self.config["private_memory"])
            config[field] = value
            with self.assertRaisesRegex(MemoryError, "^memory_configuration_invalid$"):
                MemorySettings.parse(config)
        settings = self.memory.settings
        for endpoint in ("http://fixture.services.ai.azure.com/api/projects/test",
                         "https://foreign.example/api/projects/test",
                         "https://[invalid/api/projects/test",
                         "https://fixture.services.ai.azure.com/api/projects/test?secret=canary",
                         "https://user@fixture.services.ai.azure.com/api/projects/test"):
            with self.assertRaisesRegex(MemoryError, "^memory_endpoint_invalid$"):
                FoundryMemory(settings, endpoint, "store", lambda scope: "token")


class TransportTests(unittest.TestCase):
    def test_actual_transport_preserves_json_request_and_disables_redirects_and_proxy(self):
        transport = HTTPTransport()
        response = Mock(status=200)
        response.read.return_value = b'{"data":[],"has_more":false}'
        context = Mock()
        context.__enter__ = Mock(return_value=response)
        context.__exit__ = Mock(return_value=False)
        with patch.object(transport._opener, "open", return_value=context) as opened:
            status, raw = transport("POST", "https://fixture.services.ai.azure.com/items",
                                    {"Authorization": "Bearer test"}, b'{"scope":"test"}', 10)
        request = opened.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.data, b'{"scope":"test"}')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["data"], [])
        redirect = next(handler for handler in transport._opener.handlers
                        if hasattr(handler, "redirect_request"))
        self.assertIsNone(redirect.redirect_request(None, None, 302, None, None,
                                                   "https://foreign.example"))

    def test_actual_transport_network_timeout_and_http_error_are_sanitized(self):
        transport = HTTPTransport()
        cases = [(URLError("private-canary"), "memory_service_unavailable"),
                 (URLError(TimeoutError("private-canary")), "memory_timeout"),
                 (TimeoutError("private-canary"), "memory_timeout"),
                 (OSError("private-canary"), "memory_service_unavailable")]
        for error, reason in cases:
            with patch.object(transport._opener, "open", side_effect=error):
                with self.assertRaisesRegex(MemoryError, "^" + reason + "$"):
                    transport("POST", "https://fixture.example", {}, b"{}", 10)
        error = HTTPError("https://private.example", 403, "private-canary", {}, None)
        with patch.object(transport._opener, "open", side_effect=error):
            self.assertEqual(transport("POST", "https://fixture.example", {}, b"{}", 10),
                             (403, b""))


if __name__ == "__main__":
    unittest.main()
