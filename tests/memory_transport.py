"""Offline HTTP-contract fixture. Never imported by production code."""

import copy
import json
from urllib.parse import parse_qs, unquote, urlsplit

from src.program_coordinator.memory import FoundryMemory, MemorySettings


class FakeMemoryTransport:
    def __init__(self):
        self.items = {}
        self.requests = []
        self.sequence = 0

    def __call__(self, method, url, headers, body, timeout):
        payload = json.loads(body) if body is not None else None
        self.requests.append((method, url, headers, payload, timeout))
        parsed = urlsplit(url)
        path = parsed.path
        query = parse_qs(parsed.query)
        if path.endswith("/items:list"):
            assert method == "POST"
            items = [item for item in self.items.values() if item["scope"] == payload["scope"]]
            ids = [item["memory_id"] for item in items]
            start = ids.index(query["after"][0]) + 1 if "after" in query else 0
            limit = int(query["limit"][0])
            page = items[start:start + limit]
            result = {"data": page, "has_more": start + limit < len(items)}
            if page:
                result.update(first_id=page[0]["memory_id"], last_id=page[-1]["memory_id"])
        elif path.endswith("/items"):
            assert method == "POST"
            self.sequence += 1
            memory_id = f"mem_{self.sequence}"
            result = {**payload, "memory_id": memory_id, "updated_at": 1795593600}
            self.items[memory_id] = result
        else:
            memory_id = unquote(path.rsplit("/", 1)[-1])
            if method == "POST":
                result = self.items[memory_id]
                result["content"] = payload["content"]
            elif method == "DELETE":
                del self.items[memory_id]
                result = {"object": "memory_store.item.deleted",
                          "memory_id": memory_id, "deleted": True}
            else:
                raise AssertionError("Undocumented request")
        return 200, json.dumps(copy.deepcopy(result)).encode()


def memory_adapter(config, transport):
    return FoundryMemory(MemorySettings.parse(config["private_memory"]),
                         "https://fixture.services.ai.azure.com/api/projects/test",
                         "preferences", lambda scope: "offline-test-token", transport=transport)
