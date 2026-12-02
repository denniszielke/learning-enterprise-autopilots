"""Opt-in, admission-gated Foundry Memory SDK store provisioning."""

import argparse
import asyncio
from datetime import datetime, timedelta
import json
import math
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from scripts.deployment_auth import ProvisioningError
from scripts.deployment_sdk import call, session


DEFAULT_DEFINITION = Path(__file__).resolve().parents[1] / "infra/data-plane/memory-store.json"


def validate_definition(payload):
    if not isinstance(payload, dict) or set(payload) != {"name", "definition"}:
        raise ProvisioningError("memory_store_definition_invalid")
    if not isinstance(payload["name"], str) or not re.fullmatch(
            r"[A-Za-z0-9_-]{1,128}", payload["name"]):
        raise ProvisioningError("memory_store_definition_invalid")
    definition = payload["definition"]
    if (not isinstance(definition, dict)
            or set(definition) != {"kind", "chat_model", "embedding_model", "options"}
            or definition["kind"] != "default"):
        raise ProvisioningError("memory_store_definition_invalid")
    for field in ("chat_model", "embedding_model"):
        if not isinstance(definition[field], str) or not re.fullmatch(
                r"[A-Za-z0-9_-]{1,128}", definition[field]):
            raise ProvisioningError("memory_store_definition_invalid")
    options = definition["options"]
    if (not isinstance(options, dict)
            or set(options) != {"user_profile_enabled", "chat_summary_enabled",
                               "procedural_memory_enabled", "default_ttl_seconds"}
            or options["user_profile_enabled"] is not True
            or options["chat_summary_enabled"] is not False
            or options["procedural_memory_enabled"] is not False
            or type(options["default_ttl_seconds"]) is not int
            or not 0 <= options["default_ttl_seconds"] <= 2_147_483_647):
        raise ProvisioningError("memory_store_definition_invalid")
    return payload


def _validate_endpoint(endpoint):
    try:
        parsed = urlsplit(endpoint) if isinstance(endpoint, str) else None
    except ValueError:
        parsed = None
    if (parsed is None or parsed.scheme != "https" or not parsed.hostname
            or not re.fullmatch(r"[a-z0-9-]+\.services\.ai\.azure\.com", parsed.hostname)
            or parsed.netloc != parsed.hostname
            or not re.fullmatch(r"/api/projects/[A-Za-z0-9_-]+", parsed.path)
            or parsed.query or parsed.fragment):
        raise ProvisioningError("memory_project_endpoint_invalid")


def _confirm_store(result, payload):
    try:
        if (result.object != "memory_store" or not isinstance(result.id, str)
                or not result.id or result.name != payload["name"]):
            raise ProvisioningError("memory_store_response_invalid")
        for field in ("created_at", "updated_at"):
            value = getattr(result, field)
            if (not isinstance(value, datetime) or value.utcoffset() is None
                    or not math.isfinite(value.timestamp()) or value.timestamp() < 0):
                raise ProvisioningError("memory_store_response_invalid")
        actual = result.definition
        expected = payload["definition"]
        for field in ("kind", "chat_model", "embedding_model"):
            if getattr(actual, field) != expected[field]:
                raise ProvisioningError("memory_store_configuration_conflict")
        for field, value in expected["options"].items():
            observed = getattr(actual.options, field)
            if field == "default_ttl_seconds":
                if not isinstance(observed, timedelta) or observed != timedelta(seconds=value):
                    raise ProvisioningError("memory_store_configuration_conflict")
            elif type(observed) is not type(value) or observed != value:
                raise ProvisioningError("memory_store_configuration_conflict")
    except (AttributeError, TypeError, ValueError, OverflowError):
        raise ProvisioningError("memory_store_response_invalid")


def store_model(sdk, payload):
    definition = payload["definition"]
    options = {**definition["options"]}
    options["default_ttl_seconds"] = timedelta(seconds=options["default_ttl_seconds"])
    return sdk.MemoryStoreDefaultDefinition(
        chat_model=definition["chat_model"], embedding_model=definition["embedding_model"],
        options=sdk.MemoryStoreDefaultOptions(**options))


async def apply_store(payload, context):
    operations = context.project.beta.memory_stores
    existing = await call(lambda: operations.get(payload["name"]),
                          context.deadline, missing=True)
    if existing is not None:
        _confirm_store(existing, payload)
        return {"status": "existing", "applied": True}
    created = await call(lambda: operations.create(
        name=payload["name"], definition=store_model(context.sdk, payload)),
        context.deadline, mutation=True)
    _confirm_store(created, payload)
    _confirm_store(await call(lambda: operations.get(payload["name"]),
                              context.deadline), payload)
    return {"status": "created", "applied": True}


def provision_store(payload, endpoint=None, *, apply=False, env=None, timeout_seconds=30):
    """Read/check, create only on 404, then read back; never update/delete/retry."""
    validate_definition(payload)
    if not apply:
        return {"status": "validated", "applied": False}
    _validate_endpoint(endpoint)
    async def execute():
        async with session(env, project_endpoint=endpoint,
                           timeout_seconds=timeout_seconds) as context:
            return await apply_store(payload, context)

    return asyncio.run(execute())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--definition", type=Path, default=DEFAULT_DEFINITION)
    parser.add_argument("--apply", action="store_true",
                        help="Explicitly authorize remote GET and possibly POST store creation.")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(args.definition.read_text(encoding="utf-8"))
        result = provision_store(
            payload,
            os.environ.get("FOUNDRY_PROJECT_ENDPOINT") if args.apply else None,
            apply=args.apply,
        )
    except (OSError, ValueError):
        print(json.dumps({"status": "failed", "reason": "memory_store_definition_unreadable"}))
        return 1
    except ProvisioningError as error:
        print(json.dumps({"status": "failed", "reason": str(error),
                          "http_status": error.status,
                          **({"cleanup_failed": True} if getattr(error, "cleanup_failed", False)
                             else {})}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
