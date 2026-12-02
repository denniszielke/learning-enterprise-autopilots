"""Exercise actual REST request/response workflows. Fixtures never enter production."""

import asyncio
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import urlsplit

from src.program_coordinator.agent import (
    AgentSettings, FoundryDigitalWorkerAgent, MemoryCommand, Turn,
    WORK_IQ_SCOPE, WORK_IQ_URL,
)
from src.program_coordinator.foundry import (
    AgentError, ConversationKey, ResponsesClient, SearchContinuations,
)
from src.program_coordinator.read_sources import READ_TOOLS
from memory_transport import FakeMemoryTransport, memory_adapter


ROOT = Path(__file__).resolve().parents[1]
ENDPOINT = "https://fixture.services.ai.azure.com/api/projects/test"
SEARCH = "https://fixture.search.windows.net"


def answer(rid="resp_answer", text="The rollout is awaiting owner confirmation.", citations=None):
    return {"id": rid, "status": "completed", "error": None, "output": [
        {"type": "message", "role": "assistant", "content": [
            {"type": "output_text", "text": text, "annotations": citations or []}]}]}


def tool_response(items, rid="resp_tools"):
    return {"id": rid, "status": "completed", "error": None, "output": items}


class ResponseHTTP:
    def __init__(self, values):
        self.values = list(values)
        self.requests = []

    def __call__(self, method, url, headers, body, timeout):
        self.requests.append((method, url, headers, json.loads(body) if body else None, timeout))
        value = self.values.pop(0)
        status, payload = value if isinstance(value, tuple) else (200, value)
        return status, payload if isinstance(payload, bytes) else json.dumps(payload).encode()


class SearchHTTP:
    def __init__(self):
        self.index = json.loads((ROOT / "config/continuation-index.json").read_text())
        self.items = {}
        self.requests = []
        self.override = None

    def __call__(self, method, url, headers, body, timeout):
        payload = json.loads(body) if body else None
        self.requests.append((method, url, headers, payload, timeout))
        if self.override is not None:
            return self.override
        if method == "POST":
            item = dict(payload["value"][0])
            item.pop("@search.action")
            self.items[item["id"]] = item
            result = {"value": [{"key": item["id"], "status": True, "statusCode": 201}]}
        elif "/docs(" in url:
            key = url.split("/docs('", 1)[1].split("')", 1)[0]
            if key not in self.items:
                return 404, b""
            result = self.items[key]
        else:
            result = self.index
        return 200, json.dumps(result).encode()


def approval():
    return {"id": "mcpr_1", "type": "mcp_approval_request", "server_label": "work_iq",
            "name": "retrieve", "arguments": '{"query":"rollout blockers","strategy":"grounding"}'}


def work_call():
    return {
        "id": "mcpc_1", "type": "mcp_call", "server_label": "work_iq",
        "name": "retrieve", "arguments": approval()["arguments"],
        "approval_request_id": "mcpr_1", "status": "completed", "error": None,
        "output": json.dumps({"isError": False, "content": [], "structuredContent": {
            "application/vnd.ms-workiq.retrieval": {
                "results": [{"id": "h1", "markdown": "Awaiting confirmation [^h1]",
                             "contentProtection": "allowed",
                             "webUrl": "https://example.sharepoint.com/sites/rollout"}],
                "resultCount": 1, "stoppedReason": "completed"}}}),
    }


def preference(command="recall", value=None):
    return {"id": "fc_1", "call_id": "call_1", "type": "function_call",
            "name": "owner_preference",
            "arguments": json.dumps({"operation": command, "key": "briefing_format",
                                     "value": value})}


class AgentWorkflowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.config = json.loads((ROOT / "config/agent.json").read_text())
        self.config.pop("private_memory_read_default")
        self.config.pop("read_sources")
        for category in ("user_grants", "agent_grants"):
            for grants in self.config[category].values():
                grants[:] = [grant for grant in grants if grant not in READ_TOOLS]
        self.config["scenario_grants"] = [
            grant for grant in self.config["scenario_grants"] if grant not in READ_TOOLS]
        self.config["poll_interval_seconds"] = 0.01
        self.search = SearchHTTP()
        self.memory_http = FakeMemoryTransport()
        self.turn = Turn("owner-atlas", "atlas-primary", "review", "What blocks the next wave?")

    async def build(self, values, config=None):
        self.responses_http = ResponseHTTP(values)
        settings = AgentSettings(config or self.config)
        self.state = SearchContinuations(SEARCH, "autopilot-continuations",
                                         lambda scope: "search-test-token", transport=self.search)
        agent = FoundryDigitalWorkerAgent(
            settings, ResponsesClient(ENDPOINT, lambda scope: "foundry-test-token",
                                       transport=self.responses_http),
            self.state, "memory-chat",
            delegated_token=lambda owner, scope: "delegated-test-token",
            memory=memory_adapter(config or self.config, self.memory_http))
        self.addAsyncCleanup(agent.cleanup)
        await agent.initialize()
        return agent

    async def test_real_request_poll_answer_and_search_persistence_reopen(self):
        agent = await self.build([
            {"id": "resp_answer", "status": "queued", "error": None, "output": []},
            answer(), answer("resp_next", "The owner still has not confirmed."),
        ])
        reply = await agent.process_user_message(self.turn)
        self.assertIn("awaiting owner confirmation", reply.text)
        first, poll = self.responses_http.requests[:2]
        self.assertEqual(first[0:2], ("POST", ENDPOINT + "/openai/v1/responses"))
        self.assertEqual(first[2]["Authorization"], "Bearer foundry-test-token")
        self.assertEqual(first[3]["model"], "memory-chat")
        self.assertTrue(first[3]["background"])
        self.assertTrue(first[3]["store"])
        self.assertEqual(first[3]["tools"], [])
        self.assertEqual(json.loads(first[3]["input"])["request"], self.turn.text)
        self.assertEqual(poll[:2], ("GET", ENDPOINT + "/openai/v1/responses/resp_answer"))
        state_item = next(iter(self.search.items.values()))
        self.assertEqual(set(state_item), {"id", "scope", "response_id", "policy"})
        self.assertEqual(state_item["response_id"], "resp_answer")
        self.assertNotIn(self.turn.text, json.dumps(state_item))
        await agent.cleanup()
        agent = await self.build([answer("resp_next", "The owner still has not confirmed.")])
        next_reply = await agent.process_user_message(self.turn)
        self.assertEqual(self.responses_http.requests[0][3]["previous_response_id"], "resp_answer")
        self.assertEqual(next_reply.response_id, "resp_next")
        self.assertEqual(next(iter(self.search.items.values()))["response_id"], "resp_next")
        self.assertEqual(agent.status, "ready")

    async def test_owner_and_instance_isolation_and_effective_grant_revocation(self):
        agent = await self.build([answer(), answer("resp_other"), answer("resp_sibling")])
        await agent.process_user_message(self.turn)
        await agent.process_user_message(replace(self.turn, owner="owner-boreal", instance="boreal-primary"))
        await agent.process_user_message(replace(self.turn, instance="atlas-secondary"))
        self.assertEqual(len(self.search.items), 3)
        self.assertTrue(all("previous_response_id" not in r[3]
                            for r in self.responses_http.requests))
        for dimension, principal in (("user_grants", "owner-atlas"),
                                      ("agent_grants", "agent-atlas"),
                                      ("scenario_grants", None)):
            config = deepcopy(self.config)
            values = config[dimension] if principal is None else config[dimension][principal]
            values.remove("work_iq")
            revoked = await self.build([], config)
            with self.assertRaisesRegex(AgentError, "^continuation_policy_changed$"):
                await revoked.process_user_message(self.turn)
            self.assertEqual(self.responses_http.requests, [])

    async def test_wrong_owner_invalid_turn_and_unknown_tool_never_call_services(self):
        agent = await self.build([])
        for turn in (replace(self.turn, owner="owner-boreal"),
                     replace(self.turn, instance="unknown"),
                     replace(self.turn, text=""),
                     replace(self.turn, channel=[]),
                     replace(self.turn, memory=MemoryCommand("send", "secret"))):
            with self.assertRaises(AgentError):
                await agent.process_user_message(turn)
        self.assertEqual(self.responses_http.requests, [])
        self.assertEqual(self.search.items, {})

    async def test_mcp_delegated_read_approval_result_and_citations(self):
        self.config["work_iq"] = True
        agent = await self.build([tool_response([approval()]),
                                  {**answer(), "output": [work_call(), *answer()["output"]]}])
        requests = []
        agent.delegated_token = lambda owner, scope: requests.append((owner, scope)) or "delegated-test-token"
        reply = await agent.process_user_message(self.turn)
        mcp = self.responses_http.requests[0][3]["tools"][0]
        self.assertEqual(mcp, {
            "type": "mcp", "server_label": "work_iq", "server_url": WORK_IQ_URL,
            "allowed_tools": ["retrieve"], "require_approval": "always",
            "headers": {"Authorization": "Bearer delegated-test-token"}})
        self.assertEqual(requests, [(self.turn.owner, WORK_IQ_SCOPE)])
        followup = self.responses_http.requests[1][3]
        self.assertEqual(followup["previous_response_id"], "resp_tools")
        self.assertEqual(followup["input"], [{"type": "mcp_approval_response",
                          "approval_request_id": "mcpr_1", "approve": True}])
        self.assertEqual(reply.tool_calls, 1)
        self.assertEqual(reply.citations[0].url, "https://example.sharepoint.com/sites/rollout")
        self.assertEqual(reply.citations[0].source, "work_iq")
        self.assertEqual(reply.continuation, "isolated_tool_turn")
        self.assertEqual(self.search.items, {})
        self.assertNotIn("delegated-test-token", json.dumps(agent.traces))

    async def test_work_read_requires_each_grant_dimension_and_never_uses_app_token(self):
        self.config["work_iq"] = True
        for dimension, principal in (("user_grants", "owner-atlas"),
                                      ("agent_grants", "agent-atlas"),
                                      ("scenario_grants", None)):
            config = deepcopy(self.config)
            (config[dimension] if principal is None else config[dimension][principal]).remove("work_iq")
            agent = await self.build([answer()], config)
            reply = await agent.process_user_message(self.turn)
            self.assertEqual(reply.tool_calls, 0)
            self.assertEqual(self.responses_http.requests[0][3]["tools"], [])
        self.search.items.clear()
        agent = await self.build([])
        agent.delegated_token = lambda *args: None
        with self.assertRaisesRegex(AgentError, "^agent_authentication_missing$"):
            await agent.process_user_message(self.turn)
        self.assertEqual(self.responses_http.requests, [])

    async def test_side_effect_tool_or_broad_scope_never_approved(self):
        self.config["work_iq"] = True
        for mutate in (
                lambda a: a.update(name="do_action"),
                lambda a: a.update(server_label="mcp_TeamsServer"),
                lambda a: a.update(arguments='{"query":"risk","strategy":"copilot"}'),
                lambda a: a.update(arguments='{"query":"risk","strategy":"grounding","agentId":"other"}')):
            item = approval()
            mutate(item)
            agent = await self.build([tool_response([item])])
            with self.assertRaisesRegex(AgentError, "^work_policy_denied$"):
                await agent.process_user_message(self.turn)
            self.assertEqual(len(self.responses_http.requests), 1)
            self.assertEqual(self.search.items, {})

    async def test_unapproved_changed_failed_or_unprotected_result_cannot_be_answer(self):
        self.config["work_iq"] = True
        for mutate in (
                lambda c: c.update(approval_request_id="unknown"),
                lambda c: c.update(arguments='{"query":"other","strategy":"grounding"}'),
                lambda c: c.update(error="private-service-canary"),
                lambda c: c.update(output=json.dumps({"isError": True})),
                lambda c: c.update(output=json.dumps({"structuredContent": {
                    "application/vnd.ms-workiq.retrieval": {
                        "results": [{"id": "h1", "markdown": "private"}],
                        "resultCount": 1, "stoppedReason": "completed"}}})),
                lambda c: c.update(output=json.dumps({"structuredContent": {
                    "application/vnd.ms-workiq.retrieval": None}}))):
            call = work_call()
            mutate(call)
            agent = await self.build([tool_response([approval()]),
                                      {**answer(), "output": [call, *answer()["output"]]}])
            with self.assertRaises(AgentError) as error:
                await agent.process_user_message(self.turn)
            self.assertNotIn("canary", str(error.exception))
            self.assertEqual(self.search.items, {})

    async def test_memory_function_obeys_exact_explicit_command_and_preserves_state(self):
        agent = await self.build([tool_response([preference("remember", "detailed")]), answer()])
        turn = replace(self.turn, memory=MemoryCommand("remember", "detailed"))
        await agent.process_user_message(turn)
        self.assertEqual(json.loads(next(iter(self.memory_http.items.values()))["content"]),
                         {"preference": "briefing_format", "value": "detailed"})
        function = self.responses_http.requests[0][3]["tools"][0]
        self.assertEqual(function["parameters"]["properties"]["operation"]["enum"], ["remember"])
        followup = self.responses_http.requests[1][3]
        self.assertEqual(followup["input"][-1], {"type": "function_call_output", "call_id": "call_1",
                                              "output": '{"remembered": true}'})
        self.assertFalse(followup["store"])
        self.assertFalse(followup["background"])
        self.assertNotIn("previous_response_id", followup)
        self.assertEqual(followup["tools"], [])
        self.assertEqual(len(self.memory_http.items), 1)
        self.assertNotIn("detailed", json.dumps(agent.traces))

    async def test_no_implicit_memory_write_and_no_replayed_explicit_write(self):
        for command in (None, MemoryCommand("recall")):
            agent = await self.build([tool_response([preference("remember", "compact")])])
            with self.assertRaisesRegex(AgentError, "^memory_policy_denied$"):
                await agent.process_user_message(replace(self.turn, memory=command))
            self.assertEqual(self.memory_http.requests, [])
        agent = await self.build([tool_response([preference("remember", "compact")]),
                                  tool_response([{**preference("remember", "compact"),
                                                  "id": "fc_2", "call_id": "call_2"}])])
        with self.assertRaisesRegex(AgentError, "^memory_command_replayed$"):
            await agent.process_user_message(
                replace(self.turn, memory=MemoryCommand("remember", "compact")))
        self.assertEqual(len(self.memory_http.items), 1)
        self.assertEqual(self.search.items, {})

    async def test_default_recall_without_command_is_scoped_read_only_and_stateless(self):
        self.config["private_memory_read_default"] = True
        agent = await self.build([tool_response([preference()]), answer()])
        agent.memory.execute("remember", self.turn.owner, self.turn.instance,
                             "briefing_format", "detailed")
        self.memory_http.requests.clear()
        reply = await agent.process_user_message(self.turn)
        first, followup = [request[3] for request in self.responses_http.requests]
        schema = first["tools"][0]["parameters"]["properties"]
        self.assertEqual(schema["operation"]["enum"], ["recall"])
        self.assertEqual(schema["value"]["enum"], [None])
        self.assertEqual(json.loads(followup["input"][-1]["output"]), "detailed")
        for payload in (first, followup):
            self.assertFalse(payload["store"])
            self.assertFalse(payload["background"])
            self.assertNotIn("previous_response_id", payload)
        self.assertEqual(reply.continuation, "isolated_tool_turn")
        self.assertEqual(self.search.items, {})
        self.assertTrue(all(request[0] == "POST" and "items:list" in request[1]
                            for request in self.memory_http.requests))

    async def test_default_recall_denies_writes_foreign_scope_missing_grants_and_shared_contexts(self):
        self.config["private_memory_read_default"] = True
        for operation, value in (("remember", "compact"), ("update", "detailed"), ("forget", None)):
            agent = await self.build([tool_response([preference(operation, value)])])
            with self.assertRaisesRegex(AgentError, "^memory_policy_denied$"):
                await agent.process_user_message(self.turn)
        for dimension, principal in (("user_grants", "owner-atlas"),
                                      ("agent_grants", "agent-atlas"), ("scenario_grants", None)):
            config = deepcopy(self.config)
            (config[dimension] if principal is None else config[dimension][principal]).remove("private_memory")
            agent = await self.build([tool_response([preference()])], config)
            with self.assertRaisesRegex(AgentError, "^memory_policy_denied$"):
                await agent.process_user_message(self.turn)
            self.assertEqual(self.responses_http.requests[0][3]["tools"], [])
        for turn in (replace(self.turn, channel="teams"), replace(self.turn, channel="email"),
                     replace(self.turn, channel="notification"), replace(self.turn, notification="word")):
            agent = await self.build([tool_response([preference()])])
            with self.assertRaisesRegex(AgentError, "^memory_policy_denied$"):
                await agent.process_user_message(turn)
            self.assertEqual(self.responses_http.requests[0][3]["tools"], [])
        agent = await self.build([])
        with self.assertRaisesRegex(AgentError, "^owner_mismatch$"):
            await agent.process_user_message(replace(self.turn, owner="owner-boreal"))
        self.assertEqual(self.responses_http.requests, [])
        self.assertEqual(self.memory_http.requests, [])

    async def test_default_recall_replay_is_denied_and_false_keeps_legacy_continuation(self):
        self.config["private_memory_read_default"] = True
        agent = await self.build([tool_response([preference()]),
                                 tool_response([{**preference(), "id": "fc_2", "call_id": "call_2"}])])
        with self.assertRaisesRegex(AgentError, "^memory_command_replayed$"):
            await agent.process_user_message(self.turn)
        self.config["private_memory_read_default"] = False
        agent = await self.build([answer()])
        reply = await agent.process_user_message(self.turn)
        self.assertEqual(reply.continuation, "durable_search_pointer")
        self.assertTrue(self.responses_http.requests[0][3]["store"])
        self.assertEqual(self.responses_http.requests[0][3]["tools"], [])

    async def test_default_read_flag_invalidates_legacy_pointer_even_when_grant_is_absent(self):
        self.config["scenario_grants"].remove("private_memory")
        agent = await self.build([answer()])
        await agent.process_user_message(self.turn)
        self.config["private_memory_read_default"] = True
        agent = await self.build([])
        with self.assertRaisesRegex(AgentError, "^continuation_policy_changed$"):
            await agent.process_user_message(self.turn)
        self.assertEqual(self.responses_http.requests, [])

    async def test_web_iq_only_in_explicit_public_conversation_with_real_annotations(self):
        self.config["web_iq"] = True
        self.config["work_iq"] = True
        annotation = {"type": "url_citation", "url": "https://example.com/research",
                      "title": "Public research"}
        response = answer(citations=[annotation])
        response["output"].insert(0, {"id": "web_1", "type": "web_search_call", "status": "completed"})
        agent = await self.build([response])
        reply = await agent.process_user_message(replace(self.turn, public_research=True))
        self.assertEqual(self.responses_http.requests[0][3]["tools"], [{"type": "web_search"}])
        self.assertEqual(reply.citations[0].source, "web_iq")
        agent.settings.work_iq = False
        with self.assertRaisesRegex(AgentError, "^continuation_policy_changed$"):
            await agent.process_user_message(self.turn)
        with self.assertRaisesRegex(AgentError, "^public_research_context_denied$"):
            await agent.process_user_message(replace(
                self.turn, public_research=True, memory=MemoryCommand("recall")))

    async def test_notifications_are_drafts_not_posting_or_email_send(self):
        agent = await self.build([answer("resp_email"), answer("resp_word")])
        for channel, notification in (("email", "email"), ("teams", "word")):
            turn = replace(self.turn, channel=channel, notification=notification)
            reply = await agent.handle_agent_notification_activity(turn)
            self.assertEqual(reply.channel, channel)
            request = self.responses_http.requests[-1][3]
            self.assertEqual(json.loads(request["input"][0]["content"])["notification"], notification)
            self.assertFalse(request["store"])
            self.assertFalse(request["background"])
            self.assertEqual(reply.continuation, "isolated_tool_turn")
            self.assertEqual(request["tools"], [])
        self.assertEqual(self.search.items, {})

    async def test_poll_limit_cancels_known_background_response_and_never_persists(self):
        self.config["max_polls"] = 1
        pending = {"id": "resp_pending", "status": "in_progress", "output": [], "error": None}
        agent = await self.build([pending, pending, {"id": "resp_pending", "status": "cancelled"}])
        with self.assertRaisesRegex(AgentError, "^response_poll_limit$"):
            await agent.process_user_message(self.turn)
        cancel = self.responses_http.requests[-1]
        self.assertEqual(cancel[:2], ("POST", ENDPOINT + "/openai/v1/responses/resp_pending/cancel"))
        self.assertIn({"event": "cancel", "outcome": "confirmed",
                       "correlation_id": agent.traces[0]["correlation_id"]}, agent.traces)
        self.assertEqual(self.search.items, {})

    async def test_external_cancellation_and_cleanup_wait_for_current_turn(self):
        self.config["poll_interval_seconds"] = 0.2
        agent = await self.build([
            {"id": "resp_pending", "status": "queued", "output": [], "error": None},
            {"id": "resp_pending", "status": "cancelled"},
        ])
        task = asyncio.create_task(agent.process_user_message(self.turn))
        while not self.responses_http.requests:
            await asyncio.sleep(0.001)
        await asyncio.sleep(0.01)
        await agent.cleanup()
        self.assertTrue(task.cancelled())
        self.assertEqual(agent.status, "closed")
        self.assertTrue(self.responses_http.requests[-1][1].endswith("/cancel"))
        self.assertEqual(self.search.items, {})
        with self.assertRaisesRegex(AgentError, "^agent_not_ready$"):
            await agent.process_user_message(self.turn)

    async def test_model_and_tool_budgets_and_failed_response_are_not_success(self):
        self.config["max_model_requests"] = 1
        agent = await self.build([tool_response([preference()])])
        with self.assertRaisesRegex(AgentError, "^model_request_budget_exhausted$"):
            await agent.process_user_message(replace(self.turn, memory=MemoryCommand("recall")))
        self.assertEqual(self.search.items, {})
        for status in ("failed", "incomplete", "cancelled"):
            agent = await self.build([{"id": "resp_error", "status": status,
                                      "error": {"message": "private-canary"}, "output": []}])
            with self.assertRaisesRegex(AgentError, "^response_" + status + "$"):
                await agent.process_user_message(self.turn)
        self.assertNotIn("private-canary", json.dumps(agent.traces))

    async def test_tool_budget_and_cancellation_failure_are_bounded(self):
        self.config["web_iq"] = True
        self.config["max_tool_calls"] = 1
        response = answer()
        response["output"][:0] = [
            {"id": "web_1", "type": "web_search_call", "status": "completed"},
            {"id": "web_2", "type": "web_search_call", "status": "completed"}]
        agent = await self.build([response])
        with self.assertRaisesRegex(AgentError, "^tool_budget_exhausted$"):
            await agent.process_user_message(replace(self.turn, public_research=True))
        self.assertEqual(self.search.items, {})
        self.config["max_polls"] = 1
        pending = {"id": "resp_pending", "status": "queued", "output": [], "error": None}
        agent = await self.build([pending, pending, (403, b"secret service error")])
        with self.assertRaisesRegex(AgentError, "^response_poll_limit$"):
            await agent.process_user_message(self.turn)
        self.assertEqual(len(self.responses_http.requests), 3)
        self.assertEqual(agent.traces[-2]["outcome"], "unconfirmed")

    async def test_source_context_and_forgotten_memory_never_resume_on_later_turns(self):
        self.config["work_iq"] = True
        agent = await self.build([tool_response([approval()]),
                                  {**answer(), "output": [work_call(), *answer()["output"]]},
                                  answer("resp_new")])
        await agent.process_user_message(self.turn)
        await agent.process_user_message(self.turn)
        self.assertNotIn("previous_response_id", self.responses_http.requests[2][3])
        self.assertEqual(self.search.items, {})
        self.config["work_iq"] = False
        agent = await self.build([tool_response([preference("remember", "compact")]),
                                  answer(), answer("resp_plain")])
        await agent.process_user_message(
            replace(self.turn, memory=MemoryCommand("remember", "compact")))
        plain = await agent.process_user_message(self.turn)
        self.assertNotIn("previous_response_id", self.responses_http.requests[2][3])
        self.assertEqual(plain.continuation, "durable_search_pointer")

    async def test_unsafe_citations_or_missing_web_execution_are_not_attributed(self):
        self.config["web_iq"] = True
        agent = await self.build([answer(citations=[
            {"type": "url_citation", "url": "https://example.com", "title": "Unverified"}])])
        with self.assertRaisesRegex(AgentError, "^web_execution_unconfirmed$"):
            await agent.process_user_message(replace(self.turn, public_research=True))
        agent = await self.build([answer(citations=[
            {"type": "url_citation", "url": "https://user:pass@example.com", "title": "Unsafe"}])])
        with self.assertRaisesRegex(AgentError, "^citation_invalid$"):
            await agent.process_user_message(self.turn)

    async def test_http_errors_malformed_output_and_service_denial_are_sanitized(self):
        for status in (401, 403, 429, 500, 302):
            agent = await self.build([(status, b'{"error":"secret-canary"}')])
            with self.assertRaises(AgentError) as caught:
                await agent.process_user_message(self.turn)
            self.assertEqual(caught.exception.status, status)
            self.assertNotIn("secret", str(caught.exception))
            self.assertEqual(self.search.items, {})
        for value in (b"not json", {"id": "../foreign", "status": "completed"},
                      {"id": "resp_invalid", "status": []},
                      tool_response([{"type": []}]),
                      tool_response([{"type": "shell_call"}]), answer(text="")):
            agent = await self.build([value])
            with self.assertRaises(AgentError):
                await agent.process_user_message(self.turn)

    async def test_search_auth_write_shape_and_scope_readback_contract(self):
        agent = await self.build([answer()])
        await agent.process_user_message(self.turn)
        write = next(r for r in self.search.requests if r[0] == "POST")
        self.assertEqual(write[1],
                         SEARCH + "/indexes('autopilot-continuations')/docs/search.index?api-version=2025-09-01")
        self.assertEqual(write[2]["Authorization"], "Bearer search-test-token")
        self.assertEqual(write[3]["value"][0]["@search.action"], "mergeOrUpload")
        key = ConversationKey("program-coordinator", "owner-atlas", "atlas-primary", "review")
        self.search.items[key.scope()]["scope"] = "foreign"
        with self.assertRaisesRegex(AgentError, "^state_scope_mismatch$"):
            await self.state.load(key, next(iter(self.search.items.values()))["policy"], 10**12)

    async def test_search_missing_index_or_bad_schema_never_becomes_empty_state(self):
        for override in ((404, b""), (403, b""), (200, b'{"name":"wrong","fields":[]}')):
            self.search.override = override
            with self.assertRaises(AgentError):
                await self.build([])
        self.search.override = None
        self.search.index["fields"][0]["key"] = False
        with self.assertRaisesRegex(AgentError, "^state_index_schema_invalid$"):
            await self.build([])

    async def test_search_write_failure_never_reports_a_durable_answer(self):
        agent = await self.build([answer()])
        original = self.search.__call__

        def transport(method, *args):
            if method == "POST":
                return 200, b'{"value":[{"key":"wrong","status":false,"statusCode":403}]}'
            return original(method, *args)

        self.state.rest.transport = transport
        with self.assertRaisesRegex(AgentError, "^state_write_unconfirmed$"):
            await agent.process_user_message(self.turn)
        self.assertEqual(self.search.items, {})

    async def test_configuration_endpoint_and_providers_fail_closed(self):
        for name, value in (("work_iq", "yes"), ("max_polls", True),
                            ("private_memory_read_default", 1),
                            ("private_memory_read_default", "true"),
                            ("private_memory_read_default", None),
                            ("timeout_seconds", float("nan")),
                            ("scenario_grants", ["send"]), ("model_env", "UNKNOWN")):
            config = deepcopy(self.config)
            config[name] = value
            with self.assertRaises(AgentError):
                AgentSettings(config)
        for endpoint in ("http://fixture.services.ai.azure.com/api/projects/test",
                         ENDPOINT + "?secret=canary", "https://evil.example/project"):
            with self.assertRaises(AgentError):
                ResponsesClient(endpoint, lambda scope: "token")
        client = ResponsesClient(ENDPOINT, lambda scope: (_ for _ in ()).throw(
            RuntimeError("private-canary")))
        with self.assertRaisesRegex(AgentError, "^agent_authentication_failed$"):
            await client.create({}, 10**12)


class CLIContractTests(unittest.TestCase):
    def cli(self, *argv):
        return subprocess.run([sys.executable, "-m", "src.program_coordinator.app", *argv],
                              cwd=ROOT, env={"PYTHONDONTWRITEBYTECODE": "1"},
                              text=True, capture_output=True, timeout=20)

    def test_offline_config_validation_and_explicit_run_missing_auth_contract(self):
        validated = self.cli("--validate-config")
        self.assertEqual(validated.returncode, 0, validated.stderr)
        self.assertEqual(json.loads(validated.stdout),
                         {"status": "config_validated", "cloud_contacted": False,
                          "collaboration": {
                              "draft": "caller_only", "read": "delegated_work_iq_opt_in",
                              "inbound_activity": "source_implemented_admission_gated",
                              "inbound_chat": "acknowledgement_typing_final_original_context",
                              "outbound": "blocked_trusted_approval_auth_and_sdk",
                              "sdk_compatibility": "unverified",
                              "live_messaging_verified": False}})
        missing = self.cli("--run", "--message", "What blocks the rollout?")
        self.assertEqual(missing.returncode, 1, missing.stderr)
        self.assertEqual(json.loads(missing.stdout)["reason"], "sdk_acquisition_unverified")
        invalid = self.cli("--run", "--message", "risk", "--owner", "owner-boreal")
        self.assertEqual(json.loads(invalid.stdout)["reason"], "owner_mismatch")

    def test_cli_env_configuration_and_explicit_file_precedence(self):
        from contextlib import redirect_stdout
        import io
        from src.program_coordinator import app
        config = json.loads((ROOT / "config/agent.json").read_text())
        config["private_memory_read_default"] = False
        with patch.dict(app.os.environ, {"AUTOPILOT_AGENT_CONFIG_JSON": json.dumps(config)}):
            with patch.object(app, "run", AsyncMock(return_value={"status": "fixture"})) as run:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(app.main(["--run", "--message", "Summarize blockers."]), 0)
                self.assertFalse(run.call_args.args[0].private_memory_read_default)
            with patch.object(app, "run", AsyncMock(return_value={"status": "fixture"})) as run:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(app.main(["--run", "--message", "Summarize blockers.",
                                               "--config", str(ROOT / "config/agent.json")]), 0)
                self.assertTrue(run.call_args.args[0].private_memory_read_default)
        config["private_memory_read_default"] = "true"
        with patch.dict(app.os.environ, {"AUTOPILOT_AGENT_CONFIG_JSON": json.dumps(config)}):
            output = io.StringIO()
            with redirect_stdout(output), patch.object(app, "run") as run:
                self.assertEqual(app.main(["--validate-config"]), 1)
            self.assertEqual(json.loads(output.getvalue())["reason"], "agent_configuration_invalid")
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
