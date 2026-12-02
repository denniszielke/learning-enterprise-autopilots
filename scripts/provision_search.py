"""Opt-in Search continuation index setup; offline validation unless --apply."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import re
from scripts.deployment_auth import ProvisioningError
from scripts.deployment_sdk import call, session


DEFAULT_DEFINITION = Path(__file__).resolve().parents[1] / "config/continuation-index.json"
API_VERSION = "2025-09-01"
FIELDS = {"id", "scope", "response_id", "policy"}


def _fields(payload, reason):
    if (not isinstance(payload, dict) or "error" in payload
            or not isinstance(payload.get("fields"), list)
            or len(payload["fields"]) != len(FIELDS)):
        raise ProvisioningError(reason)
    seen = set()
    for field in payload["fields"]:
        if (not isinstance(field, dict) or not isinstance(field.get("name"), str)
                or field["name"] not in FIELDS or field["name"] in seen
                or field.get("type") != "Edm.String"
                or field.get("searchable") is not False
                or field.get("retrievable") is not True
                or field.get("key", False) is not (field["name"] == "id")):
            raise ProvisioningError(reason)
        seen.add(field["name"])


def validate_definition(payload):
    if (not isinstance(payload, dict) or set(payload) != {"name", "fields"}
            or not isinstance(payload["name"], str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,126}[a-z0-9]", payload["name"])
            or "--" in payload["name"]):
        raise ProvisioningError("search_index_definition_invalid")
    _fields(payload, "search_index_definition_invalid")
    for field in payload["fields"]:
        if set(field) - {"name", "type", "key", "searchable", "retrievable"}:
            raise ProvisioningError("search_index_definition_invalid")
    return payload


def _confirm(result, payload):
    try:
        if result.name != payload["name"]:
            raise ValueError
        normalized = {"fields": [
            {"name": field.name, "type": field.type, "key": field.key is True,
             "searchable": field.searchable, "retrievable": not field.hidden}
            for field in result.fields]}
        # None is an SDK default, not explicit proof of a safe schema.
        if any(field.hidden is not False for field in result.fields):
            raise ValueError
        _fields(normalized, "search_index_schema_conflict")
    except (AttributeError, TypeError, ValueError):
        raise ProvisioningError("search_index_schema_conflict") from None


def validate_endpoint(endpoint):
    if not isinstance(endpoint, str) or not re.fullmatch(
            r"https://[a-z0-9][a-z0-9-]{0,58}[a-z0-9]\.search\.windows\.net", endpoint):
        raise ProvisioningError("search_endpoint_invalid")
    if "--" in endpoint:
        raise ProvisioningError("search_endpoint_invalid")
    return endpoint


def index_model(sdk, payload):
    return sdk.SearchIndex(name=payload["name"], fields=[
        sdk.SearchField(name=field["name"], type=field["type"],
                        key=field.get("key", False), searchable=False, hidden=False)
        for field in payload["fields"]])


async def apply_index(payload, context):
    operations = context.search
    existing = await call(lambda: operations.get_index(payload["name"]),
                          context.deadline, missing=True)
    if existing is not None:
        _confirm(existing, payload)
        return {"status": "existing", "applied": True, "index": payload["name"]}
    # SDK create_index is create-only POST, not upsert/conditional PUT.
    created = await call(lambda: operations.create_index(index_model(context.sdk, payload)),
                         context.deadline, mutation=True)
    _confirm(created, payload)
    _confirm(await call(lambda: operations.get_index(payload["name"]),
                        context.deadline), payload)
    return {"status": "created", "applied": True, "index": payload["name"]}


def provision_index(payload, endpoint=None, *, apply=False, env=None, timeout_seconds=30):
    """Create only on 404; SDK create_index rejects duplicates; never overwrite/retry."""
    validate_definition(payload)
    suffix = f"/indexes?api-version={API_VERSION}"
    if not apply:
        return {"status": "validated", "applied": False, "index": payload["name"],
                "create_request": {"method": "POST", "path": suffix, "body": payload}}
    validate_endpoint(endpoint)
    async def execute():
        async with session(env, search_endpoint=endpoint,
                           timeout_seconds=timeout_seconds) as context:
            return await apply_index(payload, context)

    return asyncio.run(execute())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--definition", type=Path, default=DEFAULT_DEFINITION)
    parser.add_argument("--apply", action="store_true",
                        help="Authorize SDK read/create-only/readback, not RBAC changes.")
    args = parser.parse_args(argv)
    try:
        payload = validate_definition(json.loads(args.definition.read_text(encoding="utf-8")))
        endpoint = None
        if args.apply:
            endpoint = validate_endpoint(os.environ.get("AZURE_AI_SEARCH_ENDPOINT"))
            if os.environ.get("AUTOPILOT_STATE_INDEX", payload["name"]) != payload["name"]:
                raise ProvisioningError("search_index_output_mismatch")
            subscription = os.environ.get("AZURE_SUBSCRIPTION_ID")
            if not isinstance(subscription, str) or not re.fullmatch(
                    r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", subscription):
                raise ProvisioningError("deployment_subscription_invalid")
        result = provision_index(payload, endpoint, apply=args.apply)
    except (OSError, ValueError):
        print(json.dumps({"status": "failed", "reason": "search_definition_unreadable"}))
        return 1
    except ProvisioningError as error:
        print(json.dumps({"status": "failed", "reason": str(error), "http_status": error.status,
                          **({"cleanup_failed": True} if getattr(error, "cleanup_failed", False)
                             else {})}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
