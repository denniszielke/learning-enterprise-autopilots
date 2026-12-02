"""Application seams against sourced SDK interfaces, NOT installed SDK evidence."""

import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock, patch

from src.program_coordinator.agent import AgentSettings, FoundryDigitalWorkerAgent, MemoryCommand, Turn
from src.program_coordinator.foundry import AgentError, ConversationKey
from src.program_coordinator.memory import MemoryError
from src.program_coordinator import sdk_runtime as sdk
from src.program_coordinator.response_format import annotation_citations
from test_agent import answer


ROOT = Path(__file__).resolve().parents[1]


def model(value):
    return NS(model_dump=lambda *, mode: deepcopy(value))


class SDKAdapterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        config = json.loads((ROOT / "config/agent.json").read_text())
        config.pop("private_memory_read_default")
        config.pop("read_sources")
        from src.program_coordinator.read_sources import READ_TOOLS
        for category in ("user_grants", "agent_grants"):
            for grants in config[category].values():
                grants[:] = [grant for grant in grants if grant not in READ_TOOLS]
        config["scenario_grants"] = [grant for grant in config["scenario_grants"] if grant not in READ_TOOLS]
        self.settings = AgentSettings(config)
        self.key = ConversationKey("program-coordination", "owner-atlas", "atlas-primary", "review")
        self.turn = Turn("owner-atlas", "atlas-primary", "review", "What blocks rollout?")
        self.environ = {
            "FOUNDRY_PROJECT_ENDPOINT": "https://fixture.services.ai.azure.com/api/projects/fixture",
            "AZURE_AI_SEARCH_ENDPOINT": "https://fixture.search.windows.net",
            "AUTOPILOT_STATE_INDEX": "autopilot-continuations",
            "ModelDeployment": "memory-chat",
            "FOUNDRY_MEMORY_STORE_NAME": "private-preferences",
        }
        self.documents = {}
        self.operations = NS(create=AsyncMock(return_value=model(answer())),
                             retrieve=AsyncMock(), cancel=AsyncMock())
        self.openai = NS(responses=self.operations, close=AsyncMock())
        self.project = NS(get_openai_client=Mock(return_value=self.openai), close=AsyncMock())
        fields = [NS(name=name, type="Edm.String", hidden=False, searchable=False, key=name == "id")
                  for name in sdk.SDKContinuations.FIELDS]
        self.indexes = NS(get_index=AsyncMock(return_value=NS(
            name="autopilot-continuations", fields=fields)), close=AsyncMock())

        async def get(*, key):
            if key not in self.documents:
                error = RuntimeError("private-not-found")
                error.status_code = 404
                raise error
            return deepcopy(self.documents[key])

        async def put(*, documents):
            for document in documents:
                self.documents[document["id"]] = deepcopy(document)
            return [NS(key=documents[0]["id"], succeeded=True, status_code=200)]

        self.search = NS(get_document=AsyncMock(side_effect=get),
                         merge_or_upload_documents=AsyncMock(side_effect=put), close=AsyncMock())
        self.credential = NS(close=AsyncMock())
        self.interfaces = NS(
            AIProjectClient=Mock(return_value=self.project),
            SearchClient=Mock(return_value=self.search),
            SearchIndexClient=Mock(return_value=self.indexes),
            DefaultAzureCredential=Mock(return_value=self.credential),
            ManagedIdentityCredential=Mock(return_value=self.credential))

    async def test_existing_engine_uses_sdk_typed_responses_and_search_readback(self):
        agent = sdk.build_runtime(self.interfaces, self.settings, self.turn.owner, self.environ)
        self.addAsyncCleanup(agent.cleanup)
        await agent.initialize()
        reply = await agent.process_user_message(self.turn)
        self.assertEqual(reply.text, "The rollout is awaiting owner confirmation.")
        self.assertEqual(reply.continuation, "durable_search_pointer")
        self.project.get_openai_client.assert_called_once_with(max_retries=0, timeout=90)
        self.assertEqual(self.interfaces.SearchClient.call_args.kwargs["api_version"], "2025-09-01")
        self.assertEqual(self.interfaces.SearchClient.call_args.kwargs["retry_total"], 0)
        payload = self.operations.create.call_args.kwargs
        self.assertTrue(payload["background"])
        self.assertTrue(payload["store"])
        self.assertEqual(payload["model"], "memory-chat")
        self.assertGreater(payload["timeout"], 0)
        document = self.search.merge_or_upload_documents.call_args.kwargs["documents"][0]
        self.assertEqual(set(document), {"id", "scope", "response_id", "policy"})
        self.assertEqual(document["scope"], document["id"])
        self.assertEqual(document["response_id"], "resp_answer")
        self.assertNotIn("@search.action", document)
        await agent.process_user_message(self.turn)
        self.assertEqual(self.operations.create.call_args.kwargs["previous_response_id"], "resp_answer")
        await agent.cleanup()
        for resource in (self.credential, self.project, self.openai, self.indexes, self.search):
            resource.close.assert_awaited_once()

    async def test_partial_startup_closes_every_acquired_resource(self):
        self.interfaces.SearchClient.side_effect = RuntimeError("secret-startup-detail")
        agent = sdk.build_runtime(self.interfaces, self.settings, self.turn.owner, self.environ)
        with self.assertRaisesRegex(AgentError, "^agent_initialization_failed$"):
            await agent.initialize()
        await agent.cleanup()
        for resource in (self.credential, self.project, self.openai, self.indexes):
            resource.close.assert_awaited_once()
        self.assertEqual(agent.status, "closed")

    async def test_cleanup_failures_are_non_silent_sanitized_and_do_not_leak_resources(self):
        self.openai.close.side_effect = RuntimeError("secret-cleanup-detail")
        agent = sdk.build_runtime(self.interfaces, self.settings, self.turn.owner, self.environ)
        await agent.initialize()
        with self.assertRaisesRegex(AgentError, "^agent_cleanup_failed$"):
            await agent.cleanup()
        for resource in (self.credential, self.project, self.openai, self.indexes, self.search):
            resource.close.assert_awaited_once()
        self.assertEqual(agent.status, "closed")

    async def test_managed_identity_is_explicit_and_auth_failure_never_changes_credential(self):
        env = {**self.environ, "FOUNDRY_AGENT_DEFAULT_INSTANCE_CLIENT_ID": "instance-client"}
        self.interfaces.ManagedIdentityCredential.side_effect = RuntimeError("secret-auth-detail")
        agent = sdk.build_runtime(self.interfaces, self.settings, self.turn.owner, env)
        with self.assertRaisesRegex(AgentError, "agent_initialization_failed"):
            await agent.initialize()
        await agent.cleanup()
        self.interfaces.DefaultAzureCredential.assert_not_called()

    async def test_typed_response_failure_timeout_and_cancellation_confirmation(self):
        responses = sdk.SDKResponses(self.openai)
        error = RuntimeError("secret-api-detail")
        error.status_code = 403
        self.operations.create.side_effect = error
        with self.assertRaisesRegex(AgentError, "^agent_authorization_failed$") as caught:
            await responses.create({"model": "memory-chat"}, time.monotonic() + 1)
        self.assertEqual(caught.exception.status, 403)
        self.operations.create.side_effect = None
        self.operations.create.return_value = NS()
        with self.assertRaisesRegex(AgentError, "agent_response_invalid"):
            await responses.create({}, time.monotonic() + 1)
        self.operations.cancel.return_value = model({"id": "resp_wrong", "status": "cancelled"})
        with self.assertRaisesRegex(AgentError, "response_cancellation_unconfirmed"):
            await responses.cancel("resp_pending", time.monotonic() + 1)
        self.operations.cancel.return_value = model({"id": "resp_pending", "status": "cancelled"})
        await responses.cancel("resp_pending", time.monotonic() + 1)
        self.operations.cancel.assert_awaited_with("resp_pending", timeout=unittest.mock.ANY)

        async def blocked(**kwargs):
            await asyncio.Event().wait()
        self.operations.create.side_effect = blocked
        with self.assertRaisesRegex(AgentError, "agent_deadline_exceeded"):
            await responses.create({}, time.monotonic() + .01)

    async def test_engine_deadline_cancels_known_background_response_via_sdk(self):
        self.operations.create.return_value = model({"id": "resp_pending", "status": "queued"})
        self.operations.cancel.return_value = model({"id": "resp_pending", "status": "cancelled"})
        async def blocked(*args, **kwargs):
            await asyncio.Event().wait()
        self.operations.retrieve.side_effect = blocked
        self.settings.timeout_seconds = .05
        self.settings.poll_interval_seconds = .01
        agent = sdk.build_runtime(self.interfaces, self.settings, self.turn.owner, self.environ)
        self.addAsyncCleanup(agent.cleanup)
        await agent.initialize()
        with self.assertRaisesRegex(AgentError, "agent_deadline_exceeded"):
            await agent.process_user_message(self.turn)
        self.operations.cancel.assert_awaited_once()
        self.assertEqual(agent.traces[-2]["outcome"], "confirmed")
        self.assertEqual(self.documents, {})

    async def test_search_schema_scope_policy_and_unconfirmed_write_fail_closed(self):
        state = sdk.SDKContinuations(self.search, self.indexes, "autopilot-continuations")
        self.indexes.get_index.return_value.fields[1].hidden = True
        with self.assertRaisesRegex(AgentError, "state_index_schema_invalid"):
            await state.initialize(time.monotonic() + 1)
        self.indexes.get_index.return_value.fields[1].hidden = False
        await state.initialize(time.monotonic() + 1)
        self.documents[self.key.scope()] = {"id": self.key.scope(), "scope": "foreign"}
        with self.assertRaisesRegex(AgentError, "state_scope_mismatch"):
            await state.load(self.key, "policy", time.monotonic() + 1)
        self.documents[self.key.scope()]["scope"] = self.key.scope()
        with self.assertRaisesRegex(AgentError, "continuation_policy_changed"):
            await state.load(self.key, "policy", time.monotonic() + 1)
        self.search.merge_or_upload_documents.side_effect = None
        self.search.merge_or_upload_documents.return_value = [
            NS(key=self.key.scope(), succeeded=False, status_code=400)]
        with self.assertRaisesRegex(AgentError, "state_write_unconfirmed"):
            await state.save(self.key, "policy", "resp_saved", time.monotonic() + 1)

    def test_production_entrypoint_denies_sdk_acquisition_without_rest_or_import_fallback(self):
        with patch.object(sdk, "build_runtime", side_effect=AssertionError("SDK construction")):
            with self.assertRaisesRegex(AgentError, "^sdk_acquisition_unverified$"):
                FoundryDigitalWorkerAgent.from_environment(self.settings, self.turn.owner)

    def test_sdk_content_logging_is_refused_before_any_credential_construction(self):
        for name, value in (("AZURE_AI_PROJECTS_CONSOLE_LOGGING", "true"),
                            ("OPENAI_LOG", "debug"),
                            ("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "true")):
            with self.subTest(name=name), self.assertRaisesRegex(AgentError, "sdk_content_logging_denied"):
                sdk.build_runtime(self.interfaces, self.settings, self.turn.owner,
                                  {**self.environ, name: value})
        self.interfaces.DefaultAzureCredential.assert_not_called()

    def test_nested_service_citations_and_collision_safe_markdown(self):
        nested = [{"type": "reasoning", "output": json.dumps({
            "type": "url_citation", "url_citation": {"url": "https://example.com/a", "title": "First"}})},
                  {"type": "message", "role": "assistant", "content": [{"type": "output_text",
                    "text": "[Read](https://example.com/ab) and https://example.com/a",
                    "annotations": [{"type": "url_citation", "url": "https://example.com/ab",
                                     "title": 'Second "title"'}]}]}]
        text, citations = FoundryDigitalWorkerAgent._answer(nested, [], False)
        self.assertIn("Read[1] and [2]", text)
        self.assertIn('[1]: https://example.com/ab "Second \'title\'"', text)
        self.assertEqual(len(citations), 2)
        bad = {"type": "url_citation", "url": "https://name:secret@example.com"}
        with self.assertRaisesRegex(AgentError, "citation_invalid"):
            annotation_citations(bad)


class SDKMemoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings = AgentSettings(json.loads((ROOT / "config/agent.json").read_text())).memory
        self.items = {}
        self.ops = NS()

        def list_memories(*, name, scope, limit, order):
            async def values():
                for item in list(self.items.values()):
                    if item.scope == scope:
                        yield item
            return values()

        async def create(*, name, scope, content, kind):
            item = NS(memory_id="memory-one", scope=scope, content=content, kind=kind,
                      updated_at=datetime.now(timezone.utc))
            self.items[item.memory_id] = item
            return item

        async def update(*, name, memory_id, content):
            self.items[memory_id].content = content
            return self.items[memory_id]

        async def delete(*, name, memory_id):
            self.items.pop(memory_id)
            return NS(memory_id=memory_id, deleted=True, object="memory_store.item.deleted")

        self.ops.list_memories = Mock(side_effect=list_memories)
        self.ops.create_memory = AsyncMock(side_effect=create)
        self.ops.get_memory = AsyncMock(side_effect=lambda *, name, memory_id: self.items[memory_id])
        self.ops.update_memory = AsyncMock(side_effect=update)
        self.ops.delete_memory = AsyncMock(side_effect=delete)
        self.memory = sdk.SDKMemory(self.settings, NS(beta=NS(memory_stores=self.ops)), "private-store")

    async def execute(self, operation, value=None):
        return await self.memory.execute(operation, "owner-atlas", "atlas-primary", "briefing_format", value)

    async def test_exact_enum_create_get_update_recall_and_forget_through_real_method_names(self):
        self.assertIsNone(await self.execute("recall"))
        self.assertEqual(await self.execute("remember", "compact"), {"remembered": True})
        call = self.ops.create_memory.call_args.kwargs
        self.assertEqual(call["kind"], "user_profile")
        self.assertEqual(json.loads(call["content"]),
                         {"preference": "briefing_format", "value": "compact"})
        self.assertTrue(call["scope"].startswith("private-v1-"))
        self.assertEqual(await self.execute("remember", "detailed"), {"remembered": True})
        self.ops.update_memory.assert_awaited_once()
        self.assertEqual(await self.execute("recall"), "detailed")
        self.assertEqual(await self.execute("forget"), {"forgotten": True})
        self.assertEqual(self.items, {})
        self.ops.delete_memory.assert_awaited_once_with(name="private-store", memory_id="memory-one")

    async def test_existing_turn_engine_awaits_sdk_memory_function_dispatch(self):
        settings = AgentSettings(json.loads((ROOT / "config/agent.json").read_text()))
        command = {"id": "resp_command", "status": "completed", "output": [{
            "type": "function_call", "id": "function-one", "call_id": "call-one",
            "name": "owner_preference", "arguments": json.dumps({
                "operation": "remember", "key": "briefing_format", "value": "compact"})}]}
        create = AsyncMock(side_effect=[model(command), model(answer("resp_final"))])
        responses = sdk.SDKResponses(NS(responses=NS(create=create)))
        state = NS(initialize=AsyncMock(), load=AsyncMock(), save=AsyncMock())
        agent = FoundryDigitalWorkerAgent(settings, responses, state, "memory-chat", memory=self.memory)
        self.addAsyncCleanup(agent.cleanup)
        await agent.initialize()
        reply = await agent.process_user_message(Turn(
            "owner-atlas", "atlas-primary", "review", "Remember compact.",
            memory=MemoryCommand("remember", "compact")))
        self.assertEqual(reply.response_id, "resp_final")
        self.ops.create_memory.assert_awaited_once()
        output = create.call_args.kwargs["input"][-1]
        self.assertEqual(output["type"], "function_call_output")
        self.assertEqual(json.loads(output["output"]), {"remembered": True})
        state.save.assert_not_awaited()

    async def test_foreign_scope_readback_and_unconfirmed_delete_are_never_success(self):
        await self.execute("remember", "compact")
        foreign = deepcopy(self.items["memory-one"])
        foreign.scope = "foreign"
        self.ops.get_memory.side_effect = None
        self.ops.get_memory.return_value = foreign
        with self.assertRaisesRegex(MemoryError, "memory_scope_mismatch"):
            await self.execute("remember", "detailed")
        self.ops.delete_memory.side_effect = None
        self.ops.delete_memory.return_value = NS(memory_id="wrong", deleted=True,
                                                object="memory_store.item.deleted")
        with self.assertRaisesRegex(MemoryError, "memory_deletion_unconfirmed"):
            await self.execute("forget")

    async def test_duplicate_page_items_naive_timestamps_and_invalid_commands_are_rejected(self):
        await self.execute("remember", "compact")
        item = self.items["memory-one"]
        def duplicate(**kwargs):
            async def values():
                yield item
                yield item
            return values()
        self.ops.list_memories.side_effect = duplicate
        with self.assertRaisesRegex(MemoryError, "memory_response_invalid"):
            await self.execute("recall")
        item.updated_at = datetime.now()
        with self.assertRaisesRegex(MemoryError, "memory_response_invalid"):
            await self.execute("recall")
        before = self.ops.create_memory.await_count
        with self.assertRaisesRegex(MemoryError, "invalid_preference"):
            await self.execute("remember", "arbitrary-source-text")
        self.assertEqual(self.ops.create_memory.await_count, before)


if __name__ == "__main__":
    unittest.main()
