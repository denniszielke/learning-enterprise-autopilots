"""Private preferences over the current Foundry Memory Preview REST contract."""

from dataclasses import dataclass
from hashlib import sha256
import json
import math
import os
import re
import socket
import time
from types import MappingProxyType
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


TOKEN_SCOPE = "https://ai.azure.com/.default"
PREFERENCE_VALUES = MappingProxyType({"briefing_format": frozenset({"compact", "detailed"})})


class MemoryError(Exception):
    """Fixed, content-free reason; optional HTTP status, never service messages."""

    def __init__(self, reason, status=None):
        super().__init__(reason)
        self.status = status


@dataclass(frozen=True)
class MemorySettings:
    endpoint_env: str
    store_env: str
    token_env: str
    namespace: str
    api_version: str
    timeout_seconds: float

    @classmethod
    def parse(cls, value):
        fields = {"endpoint_env", "store_env", "token_env", "namespace",
                  "api_version", "timeout_seconds"}
        if not isinstance(value, dict) or set(value) != fields:
            raise MemoryError("memory_configuration_invalid")
        for field in ("endpoint_env", "store_env", "token_env"):
            if not isinstance(value[field], str) or not re.fullmatch(
                    r"[A-Z][A-Z0-9_]{0,63}", value[field]):
                raise MemoryError("memory_configuration_invalid")
        timeout = value["timeout_seconds"]
        if (not isinstance(value["namespace"], str)
                or not re.fullmatch(r"[a-z0-9_-]{1,64}", value["namespace"])
                or value["api_version"] != "v1"
                or type(timeout) not in (int, float)
                or not math.isfinite(timeout) or not 0 < timeout <= 120):
            raise MemoryError("memory_configuration_invalid")
        return cls(**value)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HTTPTransport:
    """TLS verification enabled; no redirects or ambient proxy forwarding."""

    def __init__(self):
        self._opener = build_opener(ProxyHandler({}), _NoRedirect())

    def __call__(self, method, url, headers, body, timeout):
        request = Request(url, data=body, headers=headers, method=method)
        try:
            with self._opener.open(request, timeout=timeout) as response:
                data = response.read(1_048_577)
                if len(data) > 1_048_576:
                    raise MemoryError("memory_response_invalid")
                return response.status, data
        except HTTPError as error:
            status = error.code
            error.close()
            return status, b""
        except (TimeoutError, socket.timeout):
            raise MemoryError("memory_timeout") from None
        except URLError as error:
            reason = ("memory_timeout" if isinstance(error.reason, TimeoutError)
                      else "memory_service_unavailable")
            raise MemoryError(reason) from None
        except OSError:
            raise MemoryError("memory_service_unavailable") from None


class FoundryMemory:
    """No local persistence or fallback. Transport injection is for contract tests.

    A hosted caller can supply a refreshing token provider accepting TOKEN_SCOPE.
    Scope partitions data, but project credentials can access other scopes.
    """

    def __init__(self, settings, endpoint, store, token_provider, *, transport=None):
        try:
            parsed = urlsplit(endpoint) if isinstance(endpoint, str) else None
        except ValueError:
            raise MemoryError("memory_endpoint_invalid") from None
        if (parsed is None or parsed.scheme != "https"
                or not parsed.hostname
                or not re.fullmatch(r"[a-z0-9-]+\.services\.ai\.azure\.com",
                                    parsed.hostname)
                or parsed.netloc != parsed.hostname
                or not re.fullmatch(r"/api/projects/[A-Za-z0-9_-]+", parsed.path)
                or parsed.query or parsed.fragment):
            raise MemoryError("memory_endpoint_invalid")
        if not isinstance(store, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", store):
            raise MemoryError("memory_store_missing")
        self.settings = settings
        self._base = endpoint + "/memory_stores/" + quote(store, safe="")
        self._token_provider = token_provider
        self._transport = transport if transport is not None else HTTPTransport()

    @classmethod
    def from_settings(cls, settings):
        endpoint = os.environ.get(settings.endpoint_env)
        store = os.environ.get(settings.store_env)
        if not endpoint or not store:
            raise MemoryError("memory_configuration_missing")
        return cls(settings, endpoint, store,
                   lambda scope: os.environ.get(settings.token_env))

    def _scope(self, owner, instance):
        identity = json.dumps([self.settings.namespace, owner, instance],
                              separators=(",", ":")).encode()
        return "private-v1-" + sha256(identity).hexdigest()

    def _request(self, method, suffix, payload, deadline, **query):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise MemoryError("memory_timeout")
        token = self._token_provider(TOKEN_SCOPE)
        if (not isinstance(token, str) or not token
                or any(c.isspace() or ord(c) < 33 or ord(c) > 126 for c in token)):
            raise MemoryError("memory_authentication_missing")
        headers = {"Authorization": "Bearer " + token, "Accept": "application/json",
                   "Foundry-Features": "MemoryStores=V1Preview"}
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload, separators=(",", ":")).encode()
        url = self._base + suffix + "?" + urlencode(
            {"api-version": self.settings.api_version, **query})
        try:
            status, raw = self._transport(method, url, headers, body, remaining)
        except TimeoutError:
            raise MemoryError("memory_timeout") from None
        if time.monotonic() >= deadline:
            raise MemoryError("memory_timeout")
        if status != 200:
            reason = ("memory_authentication_failed" if status == 401 else
                      "memory_authorization_failed" if status == 403 else
                      "memory_rate_limited" if status == 429 else
                      "memory_service_error")
            raise MemoryError(reason, status)
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError, TypeError):
            raise MemoryError("memory_response_invalid") from None
        if not isinstance(result, dict) or "error" in result:
            raise MemoryError("memory_response_invalid")
        return result

    @staticmethod
    def _item(item, scope):
        if (not isinstance(item, dict)
                or not isinstance(item.get("memory_id"), str) or not item["memory_id"]
                or len(item["memory_id"]) > 512
                or item["memory_id"] in {".", ".."}
                or any(ord(c) < 32 for c in item["memory_id"])
                or not isinstance(item.get("content"), str)
                or not isinstance(item.get("kind"), str)
                or item.get("kind") not in {"user_profile", "chat_summary", "procedural"}
                or type(item.get("updated_at")) not in (int, float)
                or not math.isfinite(item["updated_at"])):
            raise MemoryError("memory_response_invalid")
        if item.get("scope") != scope:
            raise MemoryError("memory_scope_mismatch")
        return item

    def _items(self, scope, deadline):
        result, seen, cursors = [], set(), set()
        after = None
        for _ in range(100):
            query = {"limit": 100, "order": "asc"}
            if after is not None:
                query["after"] = after
            page = self._request("POST", "/items:list", {"scope": scope}, deadline, **query)
            if not isinstance(page.get("data"), list) or type(page.get("has_more")) is not bool:
                raise MemoryError("memory_response_invalid")
            for raw in page["data"]:
                item = self._item(raw, scope)
                if item["memory_id"] in seen:
                    raise MemoryError("memory_response_invalid")
                seen.add(item["memory_id"])
                result.append(item)
            if not page["has_more"]:
                return result
            after = page.get("last_id")
            if (not page["data"] or after != page["data"][-1]["memory_id"]
                    or after in cursors):
                raise MemoryError("memory_response_invalid")
            cursors.add(after)
        raise MemoryError("memory_pagination_limit")

    @staticmethod
    def _preferences(items, key):
        selected = []
        for item in items:
            try:
                content = json.loads(item["content"])
            except ValueError:
                continue
            if not isinstance(content, dict) or content.get("preference") != key:
                continue
            if (set(content) != {"preference", "value"} or item["kind"] != "user_profile"
                    or not isinstance(content["value"], str)
                    or content["value"] not in PREFERENCE_VALUES[key]):
                raise MemoryError("invalid_stored_preference")
            selected.append((item, content["value"]))
        return selected

    def execute(self, operation, owner, instance, key, value=None):
        if (not isinstance(key, str) or key not in PREFERENCE_VALUES
                or not isinstance(operation, str)
                or operation not in {"recall", "remember", "forget"}
                or (operation == "remember" and
                    (not isinstance(value, str) or value not in PREFERENCE_VALUES[key]))
                or (operation != "remember" and value is not None)):
            raise MemoryError("invalid_preference")
        deadline = time.monotonic() + self.settings.timeout_seconds
        scope = self._scope(owner, instance)
        matches = self._preferences(self._items(scope, deadline), key)
        if operation == "forget":
            for item, _ in matches:
                memory_id = item["memory_id"]
                deleted = self._request("DELETE", "/items/" + quote(memory_id, safe=""),
                                        None, deadline)
                if (deleted.get("object") != "memory_store.item.deleted"
                        or deleted.get("memory_id") != memory_id
                        or deleted.get("deleted") is not True):
                    raise MemoryError("memory_deletion_unconfirmed")
            if self._preferences(self._items(scope, deadline), key):
                raise MemoryError("memory_deletion_unconfirmed")
            return {"forgotten": bool(matches)}
        if len(matches) > 1:
            raise MemoryError("memory_preference_conflict")
        if operation == "recall":
            return matches[0][1] if matches else None
        content = json.dumps({"preference": key, "value": value}, separators=(",", ":"))
        if matches:
            memory_id = matches[0][0]["memory_id"]
            item = self._request("POST", "/items/" + quote(memory_id, safe=""),
                                 {"content": content}, deadline)
            if item.get("memory_id") != memory_id:
                raise MemoryError("memory_response_invalid")
        else:
            item = self._request("POST", "/items",
                                 {"scope": scope, "kind": "user_profile", "content": content},
                                 deadline)
        self._item(item, scope)
        if item["content"] != content or item["kind"] != "user_profile":
            raise MemoryError("memory_write_unconfirmed")
        confirmed = self._preferences(self._items(scope, deadline), key)
        if len(confirmed) != 1 or confirmed[0][1] != value:
            raise MemoryError("memory_write_unconfirmed")
        return {"remembered": True}
