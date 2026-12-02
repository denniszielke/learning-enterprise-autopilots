"""Official SDK adapters for the existing turn engine; acquisition remains blocked.

Application prior art: hello_world_a365_agent/agent.py:170-174,248-259,659-699.
Versioned SDK contracts and admission limits are in sample-parity.md.
No HTTP reconstruction, SDK impersonation, installation or fallback occurs here.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import json
import os
import re
import time
from types import SimpleNamespace

from .foundry import AgentError, SearchContinuations, identifier, project_endpoint, response_id
from .memory import FoundryMemory, MemoryError, PREFERENCE_VALUES


def require_admission():
    # This checks the actual declaration/configuration, not an operator receipt.
    # A trustworthy complete acquisition verifier does not yet exist.
    from scripts.package_policy import check_repository

    result = check_repository()
    if not result["install_approved"]:
        raise AgentError("sdk_acquisition_unverified")


def load_sdk(*, graphs=False):
    require_admission()
    try:
        from azure.ai.projects.aio import AIProjectClient
        from azure.identity.aio import DefaultAzureCredential, ManagedIdentityCredential
        from azure.search.documents.aio import SearchClient
        from azure.search.documents.indexes.aio import SearchIndexClient
        if graphs:
            from azure.search.documents.knowledgebases.aio import KnowledgeBaseRetrievalClient
            from azure.search.documents.knowledgebases.models import (
                AgentRuntimeGraphHydrateDocumentsParams, AgentRuntimeGraphParams,
                AgentRuntimeGraphProvenanceParams, AzureBlobKnowledgeSourceParams,
                KnowledgeBaseMessage, KnowledgeBaseMessageTextContent,
                KnowledgeBaseRetrievalRequest, KnowledgeRetrievalMinimalReasoningEffort,
                KnowledgeRetrievalSemanticIntent, SearchIndexKnowledgeSourceParams,
            )
            from azure.search.documents.models import (
                BalancedVectorQueryTopicGraph, DiverseVectorQueryTopicGraph, NoneVectorQueryTopicGraph,
            )
    except ImportError:
        raise AgentError("runtime_sdk_missing") from None
    return SimpleNamespace(**locals())


async def bounded(call, deadline, reason="sdk_service_error", *, missing=False):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise AgentError("agent_deadline_exceeded")
    try:
        async with asyncio.timeout(remaining):
            return await call()
    except asyncio.CancelledError:
        raise
    except TimeoutError:
        raise AgentError("agent_deadline_exceeded") from None
    except (AgentError, MemoryError):
        raise
    except Exception as error:
        status = getattr(error, "status_code", None)
        if status == 404 and missing:
            return None
        code = {401: "agent_authentication_failed", 403: "agent_authorization_failed",
                429: "agent_rate_limited"}.get(status, reason)
        raise AgentError(code, status if type(status) is int else None) from None


class SDKResponses:
    def __init__(self, client):
        self.client = client

    async def _result(self, call, deadline):
        model = await bounded(call, deadline)
        try:
            result = model.model_dump(mode="json")
        except Exception:
            raise AgentError("agent_response_invalid") from None
        if not isinstance(result, dict):
            raise AgentError("agent_response_invalid")
        return result

    async def create(self, payload, deadline):
        return await self._result(
            lambda: self.client.responses.create(
                **payload, timeout=max(0.001, deadline - time.monotonic())), deadline)

    async def retrieve(self, rid, deadline):
        rid = response_id(rid)
        return await self._result(
            lambda: self.client.responses.retrieve(
                rid, timeout=max(0.001, deadline - time.monotonic())), deadline)

    async def cancel(self, rid, deadline):
        rid = response_id(rid)
        result = await self._result(
            lambda: self.client.responses.cancel(
                rid, timeout=max(0.001, deadline - time.monotonic())), deadline)
        if result.get("id") != rid or result.get("status") not in {
                "cancelled", "completed", "failed", "incomplete"}:
            raise AgentError("response_cancellation_unconfirmed")
        return result


class SDKContinuations:
    FIELDS = SearchContinuations.FIELDS

    def __init__(self, client, indexes, index):
        self.client, self.indexes, self.index = client, indexes, index
        self.ready = False

    async def initialize(self, deadline):
        model = await bounded(lambda: self.indexes.get_index(self.index), deadline,
                              "state_index_missing")
        try:
            if model.name != self.index:
                raise ValueError
            fields = {f.name: f for f in model.fields}
            if len(fields) != len(model.fields):
                raise ValueError
            for name in self.FIELDS:
                field = fields[name]
                if (field.type != "Edm.String" or field.hidden is True
                        or field.searchable is True or (name == "id" and field.key is not True)):
                    raise ValueError
        except (AttributeError, KeyError, TypeError, ValueError):
            raise AgentError("state_index_schema_invalid") from None
        self.ready = True

    def _scope(self, key):
        if not self.ready:
            raise AgentError("state_not_initialized")
        return key.scope()

    async def load(self, key, policy, deadline):
        scope = self._scope(key)
        result = await bounded(lambda: self.client.get_document(key=scope),
                               deadline, missing=True)
        if result is None:
            return None
        if not isinstance(result, dict) or result.get("id") != scope or result.get("scope") != scope:
            raise AgentError("state_scope_mismatch")
        if result.get("policy") != policy:
            raise AgentError("continuation_policy_changed")
        return response_id(result.get("response_id"))

    async def save(self, key, policy, rid, deadline):
        scope, rid = self._scope(key), response_id(rid)
        results = await bounded(lambda: self.client.merge_or_upload_documents(documents=[
            {"id": scope, "scope": scope, "policy": policy, "response_id": rid}]), deadline)
        try:
            if (len(results) != 1 or results[0].key != scope
                    or results[0].succeeded is not True
                    or type(results[0].status_code) is not int
                    or results[0].status_code not in {200, 201}):
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            raise AgentError("state_write_unconfirmed") from None
        if await self.load(key, policy, deadline) != rid:
            raise AgentError("state_write_unconfirmed")


class SDKMemory:
    """Exact scoped CRUD, not extraction/search or scope/store administration."""

    def __init__(self, settings, project, store):
        if not isinstance(store, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", store):
            raise MemoryError("memory_store_missing")
        try:
            self.operations = project.beta.memory_stores
        except AttributeError:
            raise MemoryError("memory_sdk_contract_unverified") from None
        self.settings, self.store = settings, store

    def _scope(self, owner, instance):
        return FoundryMemory._scope(self, identifier(owner), identifier(instance))

    @staticmethod
    def _item(model, scope):
        try:
            updated = model.updated_at
            if not isinstance(updated, datetime) or updated.tzinfo is None:
                raise ValueError
            item = {"memory_id": model.memory_id, "scope": model.scope,
                    "content": model.content, "kind": model.kind,
                    "updated_at": updated.timestamp()}
        except (AttributeError, TypeError, ValueError, OverflowError):
            raise MemoryError("memory_response_invalid") from None
        return FoundryMemory._item(item, scope)

    async def _items(self, scope, deadline):
        async def collect():
            items, seen = [], set()
            async for model in self.operations.list_memories(
                    name=self.store, scope=scope, limit=100, order="asc"):
                item = self._item(model, scope)
                if item["memory_id"] in seen:
                    raise MemoryError("memory_response_invalid")
                if len(items) >= 10000:
                    raise MemoryError("memory_pagination_limit")
                seen.add(item["memory_id"])
                items.append(item)
            return items
        return await bounded(collect, deadline, "memory_service_error")

    async def execute(self, operation, owner, instance, key, value=None):
        if (not isinstance(key, str) or key not in PREFERENCE_VALUES
                or not isinstance(operation, str) or operation not in {"remember", "recall", "forget"}
                or (operation == "remember" and
                    (not isinstance(value, str) or value not in PREFERENCE_VALUES[key]))
                or (operation != "remember" and value is not None)):
            raise MemoryError("invalid_preference")
        deadline = time.monotonic() + self.settings.timeout_seconds
        scope = self._scope(owner, instance)
        matches = FoundryMemory._preferences(await self._items(scope, deadline), key)
        if operation == "forget":
            for item, _ in matches:
                rid = item["memory_id"]
                result = await bounded(lambda: self.operations.delete_memory(
                    name=self.store, memory_id=rid), deadline, "memory_service_error")
                if (getattr(result, "memory_id", None) != rid or getattr(result, "deleted", None) is not True
                        or getattr(result, "object", None) != "memory_store.item.deleted"):
                    raise MemoryError("memory_deletion_unconfirmed")
            if FoundryMemory._preferences(await self._items(scope, deadline), key):
                raise MemoryError("memory_deletion_unconfirmed")
            return {"forgotten": bool(matches)}
        if len(matches) > 1:
            raise MemoryError("memory_preference_conflict")
        if operation == "recall":
            return matches[0][1] if matches else None
        content = json.dumps({"preference": key, "value": value}, separators=(",", ":"))
        if matches:
            rid = matches[0][0]["memory_id"]
            model = await bounded(lambda: self.operations.update_memory(
                name=self.store, memory_id=rid, content=content), deadline, "memory_service_error")
            if getattr(model, "memory_id", None) != rid:
                raise MemoryError("memory_write_unconfirmed")
        else:
            model = await bounded(lambda: self.operations.create_memory(
                name=self.store, scope=scope, content=content, kind="user_profile"),
                deadline, "memory_service_error")
        item = self._item(model, scope)
        if item["content"] != content or item["kind"] != "user_profile":
            raise MemoryError("memory_write_unconfirmed")
        # ID-only get is safe only for an ID returned from this authorized scope.
        checked = self._item(await bounded(lambda: self.operations.get_memory(
            name=self.store, memory_id=item["memory_id"]), deadline, "memory_service_error"), scope)
        if (checked["memory_id"] != item["memory_id"] or checked["content"] != content
                or checked["kind"] != "user_profile"):
            raise MemoryError("memory_write_unconfirmed")
        confirmed = FoundryMemory._preferences(await self._items(scope, deadline), key)
        if len(confirmed) != 1 or confirmed[0][1] != value:
            raise MemoryError("memory_write_unconfirmed")
        return {"remembered": True}


def build_runtime(sdk, settings, owner, environ):
    """Composition seam, not evidence of installed types or package eligibility."""
    from .agent import FoundryDigitalWorkerAgent, WORK_IQ_SCOPE
    from .foundry import token_value

    identifier(owner)
    if (environ.get("AZURE_AI_PROJECTS_CONSOLE_LOGGING", "false").lower() != "false"
            or environ.get("OPENAI_LOG", "")
            or environ.get("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "false").lower() != "false"):
        raise AgentError("sdk_content_logging_denied")
    endpoint = project_endpoint(environ.get("FOUNDRY_PROJECT_ENDPOINT")
                                or environ.get("AZURE_AI_PROJECT_ENDPOINT"))
    search_endpoint, index = environ.get("AZURE_AI_SEARCH_ENDPOINT"), environ.get("AUTOPILOT_STATE_INDEX")
    if not isinstance(search_endpoint, str) or not re.fullmatch(
            r"https://[a-z0-9-]+\.search\.windows\.net", search_endpoint):
        raise AgentError("state_endpoint_invalid")
    if not isinstance(index, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,127}", index):
        raise AgentError("state_index_invalid")
    for scope in settings.read_sources["instances"].values():
        for binding in (scope["shared"], scope["topic"], scope["entity"]):
            if binding and any(binding.get(key) == index
                               for key in ("index", "content_index", "graph_index")):
                raise AgentError("read_source_continuation_index_denied")
    model = environ.get(settings.model_env) or environ.get("AZURE_OPENAI_DEPLOYMENT")
    if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", model):
        raise AgentError("agent_model_missing")

    # Defer construction until initialize so failure paths always own and close
    # every acquired resource, including partial startup.
    class Resources:
        def __init__(self):
            self.owned = []
            self.responses = self.state = self.project = None
            self.reads = None

        async def initialize(self, deadline):
            client_id = environ.get("FOUNDRY_AGENT_DEFAULT_INSTANCE_CLIENT_ID")
            credential = (sdk.ManagedIdentityCredential(client_id=client_id) if client_id
                          else sdk.DefaultAzureCredential())
            self.owned.append(credential)
            self.project = sdk.AIProjectClient(endpoint=endpoint, credential=credential,
                                                api_version="v1", retry_total=0, logging_enable=False)
            self.owned.append(self.project)
            client = self.project.get_openai_client(max_retries=0, timeout=settings.timeout_seconds)
            self.owned.append(client)
            indexes = sdk.SearchIndexClient(endpoint=search_endpoint, credential=credential,
                                            api_version="2025-09-01", retry_total=0, logging_enable=False)
            self.owned.append(indexes)
            search = sdk.SearchClient(endpoint=search_endpoint, index_name=index, credential=credential,
                                      api_version="2025-09-01", retry_total=0, logging_enable=False)
            self.owned.append(search)
            self.responses = SDKResponses(client)
            self.state = SDKContinuations(search, indexes, index)
            await self.state.initialize(deadline)
            from .read_sources import SDKReadSources
            self.reads = SDKReadSources(settings.read_sources, sdk, search_endpoint,
                                       credential, self.owned.append)

        async def close(self):
            failed = cancelled = False
            for resource in reversed(self.owned):
                try:
                    async with asyncio.timeout(5):
                        await resource.close()
                except asyncio.CancelledError:
                    cancelled = True
                except Exception:
                    failed = True
            self.owned.clear()
            if cancelled:
                raise asyncio.CancelledError
            if failed:
                raise AgentError("agent_cleanup_failed")

        async def load(self, *args):
            return await self.state.load(*args)

        async def save(self, *args):
            return await self.state.save(*args)

        async def create(self, *args):
            return await self.responses.create(*args)

        async def retrieve(self, *args):
            return await self.responses.retrieve(*args)

        async def cancel(self, *args):
            return await self.responses.cancel(*args)

        async def execute(self, *args):
            if args[2].owner != owner:
                raise AgentError("read_source_owner_mismatch")
            return await self.reads.execute(*args)

    resources = Resources()

    def delegated(request_owner, scope):
        if request_owner != owner or scope != WORK_IQ_SCOPE:
            raise AgentError("delegation_owner_mismatch")
        return token_value(environ.get("WORK_IQ_ACCESS_TOKEN"))

    def memory_factory():
        memory_endpoint = project_endpoint(environ.get(settings.memory.endpoint_env))
        if memory_endpoint != endpoint:
            raise MemoryError("memory_project_mismatch")
        return SDKMemory(settings.memory, resources.project, environ.get(settings.memory.store_env))

    return FoundryDigitalWorkerAgent(settings, resources, resources, model,
                                    delegated_token=delegated, memory_factory=memory_factory,
                                    read_sources=resources)


def from_environment(settings, owner):
    graphs = any(scope["topic"] or scope["entity"]
                 for scope in settings.read_sources["instances"].values())
    return build_runtime(load_sdk(graphs=graphs), settings, owner, os.environ)
