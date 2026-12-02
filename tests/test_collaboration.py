"""Offline dispatch/permission tests. No SDK imports or live delivery validation."""

from copy import deepcopy
from dataclasses import replace
import contextlib
import io
import json
import unittest
from unittest.mock import patch

from src.program_coordinator.agent import AgentSettings, MemoryCommand
from src.program_coordinator.app import main
from src.program_coordinator.collaboration import CollaborationCommand
from src.program_coordinator.foundry import AgentError
import test_agent as fixtures


def draft(channel="email", operation="draft"):
    if channel == "email":
        return CollaborationCommand(channel, operation, "mailbox", "review@example.com",
                                    subject="Rollout review", body="Confirm the next wave.")
    return CollaborationCommand(channel, operation, "chat", "19:fixture@thread.v2",
                                body="Confirm the next wave.")


def function(command, call="fc_collaboration", arguments=None):
    return {"id": call, "call_id": "call_" + call, "type": "function_call",
            "name": "collaboration_message",
            "arguments": json.dumps(command.arguments() if arguments is None else arguments)}


class CollaborationTests(unittest.IsolatedAsyncioTestCase):
    setUp = fixtures.AgentWorkflowTests.setUp
    build = fixtures.AgentWorkflowTests.build

    async def test_email_and_teams_drafts_reach_dispatch_with_exact_scoped_output(self):
        self.config["work_iq"] = True
        commands = (draft("teams"), draft("email"),
                    replace(draft("teams"), destination_type="channel",
                            destination="19:fixture@thread.tacv2",
                            team_id="00000000-0000-0000-0000-000000000001"))
        for command in commands:
            agent = await self.build([
                fixtures.tool_response([function(command)]), fixtures.answer()])
            before = len(self.search.requests)
            agent.delegated_token = lambda *args: self.fail("Draft acquired delegated credentials")
            result = await agent.process_user_message(replace(self.turn, collaboration=command))
            self.assertEqual(result.draft, {
                "status": "draft_only", "delivered": False, "requester": self.turn.owner,
                "owner": self.turn.owner, "instance": self.turn.instance,
                "identity_mode": "operator_assertion", "content_type": "text",
                **command.arguments()})
            first, second = [r[3] for r in self.responses_http.requests]
            self.assertEqual(first["tools"], [command.function()])
            self.assertEqual(second["tools"], [])
            self.assertEqual(second["input"][-1]["type"], "function_call_output")
            self.assertEqual(json.loads(second["input"][-1]["output"]), result.draft)
            for payload in (first, second):
                self.assertIs(payload["store"], False)
                self.assertIs(payload["background"], False)
                self.assertNotIn("previous_response_id", payload)
            self.assertEqual(len(self.search.requests), before)
            self.assertNotIn(command.body, json.dumps(agent.traces))
            self.assertNotIn(command.destination, json.dumps(agent.traces))
            self.assertEqual(result.continuation, "isolated_tool_turn")

    async def test_each_read_and_draft_grant_dimension_is_required_before_requests(self):
        self.config["work_iq"] = True
        for channel in ("teams", "email"):
            for command in (draft(channel), CollaborationCommand(channel, "read")):
                for dimension, principal in (
                        ("user_grants", "owner-atlas"), ("agent_grants", "agent-atlas"),
                        ("scenario_grants", None)):
                    config = deepcopy(self.config)
                    (config[dimension] if principal is None else config[dimension][principal]
                     ).remove(command.grant)
                    agent = await self.build([], config)
                    before = len(self.search.requests)
                    with self.assertRaisesRegex(AgentError, "^collaboration_policy_denied$"):
                        await agent.process_user_message(replace(self.turn, collaboration=command))
                    self.assertEqual(self.responses_http.requests, [])
                    self.assertEqual(len(self.search.requests), before)

    async def test_sends_and_replies_stay_disabled_even_with_all_send_grants(self):
        for channel in ("teams", "email"):
            for operation in ("reply", "proactive_send", "delegated_send"):
                command = draft(channel, operation)
                config = deepcopy(self.config)
                for key in ("user_grants", "agent_grants"):
                    for grants in config[key].values():
                        grants.append(command.grant)
                config["scenario_grants"].append(command.grant)
                agent = await self.build([], config)
                before = len(self.search.requests)
                agent.delegated_token = lambda *args: self.fail("Send acquired token")
                with patch("builtins.__import__", side_effect=AssertionError("SDK import")):
                    with self.assertRaisesRegex(
                            AgentError, "^collaboration_trusted_approval_unavailable$"):
                        await agent.process_user_message(replace(self.turn, collaboration=command))
                self.assertEqual(self.responses_http.requests, [])
                self.assertEqual(len(self.search.requests), before)

    async def test_identity_mismatch_and_untrusted_approval_cannot_grant_delivery(self):
        command = draft(operation="delegated_send")
        with self.assertRaisesRegex(AgentError, "^collaboration_policy_denied$"):
            command.execute(command.arguments(), requester="other", owner="owner-atlas",
                            instance="atlas-primary", grants=frozenset({"email_send"}))
        args = {**command.arguments(), "approved": True}
        with self.assertRaisesRegex(AgentError, "^collaboration_command_mismatch$"):
            command.execute(args, requester="owner-atlas", owner="owner-atlas",
                            instance="atlas-primary", grants=frozenset({"email_send"}))
        agent = await self.build([])
        with self.assertRaisesRegex(AgentError, "^owner_mismatch$"):
            await agent.process_user_message(replace(
                self.turn, owner="owner-boreal", collaboration=draft()))
        self.assertEqual(self.responses_http.requests, [])

    async def test_model_cannot_change_recipient_content_identity_or_operation(self):
        command = draft()
        for key, value in (("destination", "other@example.com"), ("body", "Changed"),
                           ("subject", "Changed"), ("operation", "delegated_send"),
                           ("owner", "owner-boreal"), ("approved", True)):
            agent = await self.build([fixtures.tool_response([
                function(command, arguments={**command.arguments(), key: value})])])
            with self.assertRaisesRegex(AgentError, "^collaboration_command_mismatch$"):
                await agent.process_user_message(replace(self.turn, collaboration=command))
            self.assertEqual(len(self.responses_http.requests), 1)
            self.assertEqual(self.search.items, {})

    async def test_draft_replay_and_unsolicited_function_fail_closed(self):
        command = draft()
        agent = await self.build([fixtures.tool_response([
            function(command), function(command, call="fc_second")])])
        with self.assertRaisesRegex(AgentError, "^collaboration_command_replayed$"):
            await agent.process_user_message(replace(self.turn, collaboration=command))
        self.assertEqual(len(self.responses_http.requests), 1)
        agent = await self.build([fixtures.tool_response([function(command)])])
        with self.assertRaisesRegex(AgentError, "^collaboration_policy_denied$"):
            await agent.process_user_message(self.turn)
        self.assertEqual(self.search.items, {})

    async def test_documented_work_iq_email_and_teams_scope_reaches_existing_mcp(self):
        self.config["work_iq"] = True
        for channel, capability in (("email", "Email"), ("teams", "TeamsMessages")):
            args = {"query": self.turn.text, "strategy": "grounding",
                    "capabilities": [{"name": capability}]}
            approval = {**fixtures.approval(), "arguments": json.dumps(args)}
            call = {**fixtures.work_call(), "arguments": json.dumps(args)}
            agent = await self.build([fixtures.tool_response([approval]),
                                      {**fixtures.answer(), "output": [
                                          call, *fixtures.answer()["output"]]}])
            reply = await agent.process_user_message(replace(
                self.turn, collaboration=CollaborationCommand(channel, "read")))
            first, second = [r[3] for r in self.responses_http.requests]
            self.assertEqual(first["tools"][0]["allowed_tools"], ["retrieve"])
            self.assertEqual(first["tools"][0]["require_approval"], "always")
            self.assertEqual(second["input"][-1], {
                "type": "mcp_approval_response", "approval_request_id": approval["id"],
                "approve": True})
            self.assertFalse(first["store"])
            self.assertFalse(second["store"])
            self.assertNotIn("previous_response_id", second)
            self.assertEqual(reply.citations[0].source, "work_iq")
            self.assertEqual(self.search.items, {})

    async def test_read_scope_query_mailbox_and_tool_escalations_never_approved(self):
        self.config["work_iq"] = True
        args = {"query": self.turn.text, "strategy": "grounding",
                "capabilities": [{"name": "Email"}]}
        for changes in (
                {"capabilities": []}, {"capabilities": [{"name": "TeamsMessages"}]},
                {"capabilities": [{"name": "Email", "shared_mailbox": "other@example.com"}]},
                {"query": "Changed"}, {"strategy": "copilot"}, {"approved": True}):
            approval = {**fixtures.approval(), "arguments": json.dumps({**args, **changes})}
            agent = await self.build([fixtures.tool_response([approval])])
            with self.assertRaises(AgentError):
                await agent.process_user_message(replace(
                    self.turn, collaboration=CollaborationCommand("email", "read")))
            self.assertEqual(len(self.responses_http.requests), 1)
            self.assertEqual(self.search.items, {})

    async def test_missing_execution_and_stateless_contract_failure_are_not_success(self):
        self.config["work_iq"] = True
        for command in (draft(), CollaborationCommand("email", "read")):
            agent = await self.build([fixtures.answer()])
            with self.assertRaisesRegex(AgentError, "^collaboration_execution_unconfirmed$"):
                await agent.process_user_message(replace(self.turn, collaboration=command))
        agent = await self.build([{"id": "resp_pending", "status": "queued", "output": []}])
        with self.assertRaisesRegex(AgentError, "^collaboration_stateless_response_required$"):
            await agent.process_user_message(replace(self.turn, collaboration=draft()))
        self.assertEqual(len(self.responses_http.requests), 1)
        self.assertEqual(self.search.items, {})

    async def test_invalid_destinations_and_mixed_context_are_rejected_before_network(self):
        for command in (replace(draft(), destination="x@example.com\nBcc: hidden@example.com"),
                        replace(draft(), destination="x@bad..com"),
                        replace(draft(), subject="Header\nInjected"),
                        replace(draft(), body=""),
                        replace(draft("teams"), destination="https://example.com"),
                        replace(draft("teams"), destination_type="channel"),
                        replace(draft(), destination_type=[])):
            agent = await self.build([])
            with self.assertRaises(AgentError):
                await agent.process_user_message(replace(self.turn, collaboration=command))
            self.assertEqual(self.responses_http.requests, [])
        for turn in (replace(self.turn, collaboration=draft(), memory=MemoryCommand("recall")),
                     replace(self.turn, collaboration=draft(), notification="email")):
            agent = await self.build([])
            with self.assertRaisesRegex(AgentError, "^collaboration_context_denied$"):
                await agent.process_user_message(turn)
        self.config["web_iq"] = True
        agent = await self.build([])
        with self.assertRaisesRegex(AgentError, "^public_research_context_denied$"):
            await agent.process_user_message(replace(
                self.turn, collaboration=draft(), public_research=True))

    async def test_sdk_configuration_and_missing_configuration_fail_before_imports(self):
        for value, reason in (({"host": "disabled", "outbound": True},
                               "collaboration_trusted_approval_unavailable"),
                              ({"host": [], "outbound": False},
                               "collaboration_configuration_invalid")):
            config = {**self.config, "collaboration": value}
            with patch("builtins.__import__", side_effect=AssertionError("SDK import")):
                with self.assertRaisesRegex(AgentError, "^" + reason + "$"):
                    AgentSettings(config)
        config = deepcopy(self.config)
        del config["collaboration"]
        with self.assertRaisesRegex(AgentError, "^agent_configuration_invalid$"):
            AgentSettings(config)

    def test_cli_command_wiring_and_send_denial_before_runtime_construction(self):
        async def run(settings, turn):
            self.assertEqual(turn.collaboration, draft())
            return {"status": "fixture_only", "delivery": "caller_only"}
        args = ["--run", "--message", self.turn.text, "--collaboration-channel", "email",
                "--collaboration-operation", "draft", "--destination-type", "mailbox",
                "--destination", draft().destination, "--subject", draft().subject,
                "--body", draft().body]
        with patch("src.program_coordinator.app.run", side_effect=run) as mocked:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(args), 0)
            self.assertEqual(mocked.call_count, 1)
        args[args.index("draft")] = "delegated_send"
        with patch("src.program_coordinator.app.run") as mocked:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(args), 1)
            self.assertEqual(json.loads(output.getvalue())["reason"], "collaboration_policy_denied")
            mocked.assert_not_called()
