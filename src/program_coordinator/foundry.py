"""Documented project Responses and Search REST APIs; no SDK or local state."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
import json
import re
import time
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from .memory import HTTPTransport, MemoryError, TOKEN_SCOPE


SEARCH_SCOPE = "https://search.azure.com/.default"


class AgentError(Exception):
    """Only fixed reasons/statuses may cross the operator error boundary."""

    def __init__(self, reason: str, status: int | None = None):
        super().__init__(reason)
        self.status = status


def identifier(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9_-]{1,64}", value):
        raise AgentError("agent_identifier_invalid")
    return value


def response_id(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"resp_[A-Za-z0-9_-]{1,240}", value):
        raise AgentError("response_id_invalid")
    return value


def project_endpoint(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(
            r"https://[a-z0-9-]+\.services\.ai\.azure\.com/api/projects/[A-Za-z0-9_-]+", value):
        raise AgentError("agent_project_endpoint_invalid")
    return value


def token_value(value: Any) -> str:
    if (not isinstance(value, str) or not value
            or any(not 33 <= ord(c) <= 126 for c in value)):
        raise AgentError("agent_authentication_missing")
    return value


class RESTClient:
    """Async facade over bounded TLS requests; cancelled threads cannot be killed."""

    def __init__(self, base: str, scope: str, token_provider: Callable[[str], str],
                 *, transport=None):
        self.base = base
        self.scope = scope
        self.token_provider = token_provider
        self.transport = transport if transport is not None else HTTPTransport()

    async def request(self, method: str, suffix: str, payload: dict | None,
                      deadline: float, *, missing_reason: str | None = None) -> dict | None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AgentError("agent_deadline_exceeded")
        try:
            token = token_value(self.token_provider(self.scope))
        except AgentError:
            raise
        except Exception:
            raise AgentError("agent_authentication_failed") from None
        headers = {"Authorization": "Bearer " + token, "Accept": "application/json",
                   "x-ms-client-request-id": str(uuid4())}
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload, separators=(",", ":"), allow_nan=False).encode()
        try:
            status, raw = await asyncio.wait_for(
                asyncio.to_thread(self.transport, method, self.base + suffix,
                                  headers, body, remaining), remaining)
        except (TimeoutError, asyncio.TimeoutError):
            raise AgentError("agent_deadline_exceeded") from None
        except (MemoryError, OSError):
            raise AgentError("agent_transport_failed") from None
        if time.monotonic() >= deadline:
            raise AgentError("agent_deadline_exceeded")
        if status == 404 and missing_reason == "document":
            return None
        if status != 200:
            reason = ("agent_authentication_failed" if status == 401 else
                      "agent_authorization_failed" if status == 403 else
                      "agent_rate_limited" if status == 429 else
                      "state_index_missing" if status == 404 and missing_reason == "index" else
                      "agent_service_error")
            raise AgentError(reason, status)
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError, TypeError):
            raise AgentError("agent_response_invalid") from None
        if not isinstance(result, dict):
            raise AgentError("agent_response_invalid")
        return result


class ResponsesClient:
    """Same project Responses API used by the supplied sample's AIProjectClient."""

    def __init__(self, endpoint: str, token_provider: Callable[[str], str], *, transport=None):
        self.rest = RESTClient(project_endpoint(endpoint) + "/openai/v1/responses",
                               TOKEN_SCOPE, token_provider, transport=transport)

    async def create(self, payload: dict, deadline: float) -> dict:
        return await self.rest.request("POST", "", payload, deadline)

    async def retrieve(self, rid: str, deadline: float) -> dict:
        return await self.rest.request("GET", "/" + response_id(rid), None, deadline)

    async def cancel(self, rid: str, deadline: float) -> dict:
        result = await self.rest.request("POST", "/" + response_id(rid) + "/cancel",
                                         {}, deadline)
        if result.get("id") != rid or result.get("status") not in {
                "cancelled", "completed", "failed", "incomplete"}:
            raise AgentError("response_cancellation_unconfirmed")
        return result


@dataclass(frozen=True)
class ConversationKey:
    namespace: str
    owner: str
    instance: str
    conversation: str

    def scope(self) -> str:
        parts = [identifier(v) for v in
                 (self.namespace, self.owner, self.instance, self.conversation)]
        return sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


class SearchContinuations:
    """Application continuation pointers only, never transcripts/preferences.

    The index must already exist. Hashes partition data, not service permissions.
    Search has no document CAS here: operators must serialize a conversation.
    """

    FIELDS = ("id", "scope", "response_id", "policy")

    def __init__(self, endpoint: str, index: str, token_provider: Callable[[str], str],
                 *, transport=None):
        if not isinstance(endpoint, str) or not re.fullmatch(
                r"https://[a-z0-9-]+\.search\.windows\.net", endpoint):
            raise AgentError("state_endpoint_invalid")
        if not isinstance(index, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,127}", index):
            raise AgentError("state_index_invalid")
        self.index = index
        self.rest = RESTClient(endpoint + f"/indexes('{index}')", SEARCH_SCOPE,
                               token_provider, transport=transport)
        self.ready = False

    async def initialize(self, deadline: float) -> None:
        result = await self.rest.request("GET", "?api-version=2025-09-01", None,
                                         deadline, missing_reason="index")
        if result.get("name") != self.index or not isinstance(result.get("fields"), list):
            raise AgentError("state_index_schema_invalid")
        fields = {}
        for field in result["fields"]:
            if (not isinstance(field, dict) or not isinstance(field.get("name"), str)
                    or field["name"] in fields):
                raise AgentError("state_index_schema_invalid")
            fields[field["name"]] = field
        for name in self.FIELDS:
            field = fields.get(name, {})
            if (field.get("type") != "Edm.String" or field.get("retrievable", True) is not True
                    or field.get("searchable", False) is not False
                    or (name == "id" and field.get("key") is not True)):
                raise AgentError("state_index_schema_invalid")
        self.ready = True

    def _suffix(self, key: ConversationKey) -> str:
        if not self.ready:
            raise AgentError("state_not_initialized")
        return f"/docs('{key.scope()}')?api-version=2025-09-01"

    async def load(self, key: ConversationKey, policy: str, deadline: float) -> str | None:
        result = await self.rest.request("GET", self._suffix(key), None, deadline,
                                         missing_reason="document")
        if result is None:
            return None
        scope = key.scope()
        if result.get("id") != scope or result.get("scope") != scope:
            raise AgentError("state_scope_mismatch")
        if result.get("policy") != policy:
            raise AgentError("continuation_policy_changed")
        return response_id(result.get("response_id"))

    async def save(self, key: ConversationKey, policy: str, rid: str, deadline: float) -> None:
        self._suffix(key)
        scope = key.scope()
        item = {"@search.action": "mergeOrUpload", "id": scope, "scope": scope,
                "policy": policy, "response_id": response_id(rid)}
        result = await self.rest.request(
            "POST", "/docs/search.index?api-version=2025-09-01",
            {"value": [item]}, deadline)
        outcomes = result.get("value")
        if (not isinstance(outcomes, list) or len(outcomes) != 1
                or not isinstance(outcomes[0], dict) or outcomes[0].get("key") != scope
                or outcomes[0].get("status") is not True
                or type(outcomes[0].get("statusCode")) is not int
                or outcomes[0].get("statusCode") not in {200, 201}):
            raise AgentError("state_write_unconfirmed")
        if await self.load(key, policy, deadline) != rid:
            raise AgentError("state_write_unconfirmed")


def safe_url(value: Any) -> bool:
    try:
        parsed = urlsplit(value) if isinstance(value, str) else None
        return bool(parsed and parsed.scheme in {"https", "http"} and parsed.hostname
                    and not parsed.username and not parsed.password
                    and not any(ord(c) < 33 for c in value))
    except ValueError:
        return False
