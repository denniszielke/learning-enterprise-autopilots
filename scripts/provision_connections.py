"""Python-owned keyless Foundry project connections; dry-run unless --apply."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import re
from scripts.deployment_auth import ProvisioningError
from scripts.deployment_sdk import call, session


DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config/connections.json"
API_VERSION = "2025-06-01"
CONNECTION_TYPE = "Microsoft.CognitiveServices/accounts/projects/connections"
UUID = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
SCOPE = (rf"/subscriptions/(?P<subscription>{UUID})/resourceGroups/"
         r"(?P<group>[A-Za-z0-9_().-]{1,90})/providers/")
PROJECT = SCOPE + (r"Microsoft.CognitiveServices/accounts/"
                   r"(?P<account>[a-z0-9][a-z0-9-]{1,63})/projects/"
                   r"(?P<project>[A-Za-z0-9_-]{2,64})")


def validate_config(config):
    if (not isinstance(config, dict) or set(config) != {"api_version", "tools"}
            or config["api_version"] != API_VERSION
            or not isinstance(config["tools"], list) or len(config["tools"]) > 1):
        raise ProvisioningError("connection_configuration_invalid")
    for tool in config["tools"]:
        # Search is the only already-supported external knowledge tool connection.
        # Work IQ delegated registration must not be replaced with app-only AAD.
        if (not isinstance(tool, dict)
                or set(tool) != {"adapter", "type", "connection_name"}
                or tool["adapter"] != "enterprise_memory"
                or tool["type"] != "azure_ai_search"
                or tool["connection_name"] != "shared-knowledge-search"):
            raise ProvisioningError("tool_connection_unsupported")
    return config


def _resource_id(value, pattern):
    match = re.fullmatch(pattern, value) if isinstance(value, str) else None
    if match is None:
        raise ProvisioningError("connection_resource_id_invalid")
    return match


def connection_plan(env, config):
    validate_config(config)
    project_id = env.get("foundryProjectId")
    project = _resource_id(project_id, PROJECT)
    endpoint = env.get("FOUNDRY_PROJECT_ENDPOINT")
    expected_endpoint = (f"https://{project['account']}.services.ai.azure.com"
                         f"/api/projects/{project['project']}")
    if endpoint != expected_endpoint:
        raise ProvisioningError("connection_project_endpoint_invalid")
    if (env.get("foundryAccountId") != project_id.rsplit("/projects/", 1)[0]
            or env.get("AZURE_SUBSCRIPTION_ID") != project["subscription"]):
        raise ProvisioningError("connection_scope_mismatch")
    search_id = env.get("searchServiceId")
    search = _resource_id(search_id, SCOPE + r"Microsoft.Search/searchServices/"
                          r"(?P<name>[a-z0-9][a-z0-9-]{1,59})")
    registry_id = env.get("AZURE_CONTAINER_REGISTRY_RESOURCE_ID")
    registry = _resource_id(registry_id, SCOPE + r"Microsoft.ContainerRegistry/registries/"
                            r"(?P<name>[A-Za-z0-9]{5,50})")
    for resource in (search, registry):
        if (resource["subscription"].lower() != project["subscription"].lower()
                or resource["group"].lower() != project["group"].lower()):
            raise ProvisioningError("connection_scope_mismatch")
    search_endpoint = env.get("AZURE_AI_SEARCH_ENDPOINT")
    registry_endpoint = env.get("AZURE_CONTAINER_REGISTRY_ENDPOINT")
    if search_endpoint != f"https://{search['name']}.search.windows.net":
        raise ProvisioningError("connection_search_endpoint_invalid")
    if (not isinstance(registry_endpoint, str)
            or not re.fullmatch(r"[a-z0-9-]+\.azurecr\.io", registry_endpoint)
            or env.get("AZURE_CONTAINER_REGISTRY_NAME") != registry["name"]):
        raise ProvisioningError("connection_registry_endpoint_invalid")
    result = []
    for name, prefix, category, auth, target, resource_id, metadata in (
            ("acr-connection", "AZURE_CONTAINER_REGISTRY", "ContainerRegistry",
             "ManagedIdentity", registry_endpoint, registry_id, {}),
            ("shared-knowledge-search", "AZURE_AI_SEARCH", "CognitiveSearch",
             "AAD", search_endpoint, search_id, {"ApiType": "Azure"})):
        connection_id = project_id + "/connections/" + name
        if (env.get(prefix + "_CONNECTION_NAME") != name
                or env.get(prefix + "_CONNECTION_ID") != connection_id):
            raise ProvisioningError("connection_output_mismatch")
        result.append({
            "name": name, "id": connection_id, "resource_id": resource_id,
            "properties": {
                "category": category, "authType": auth, "target": target,
                "isSharedToAll": False, "useWorkspaceManagedIdentity": True,
                "metadata": {**metadata, "ResourceId": resource_id},
            },
        })
    return result


def _confirm(result, item, *, compare=True):
    try:
        if (not isinstance(result.id, str) or result.id.lower() != item["id"].lower()
                or result.name != item["name"] or not isinstance(result.type, str)
                or result.type.lower() != CONNECTION_TYPE.lower()):
            raise ProvisioningError("connection_response_invalid")
        actual = result.properties
        if actual.error:
            raise ProvisioningError("connection_service_configuration_failed")
        if not compare:
            return
        expected = item["properties"]
        for attribute, key in (
                ("category", "category"), ("auth_type", "authType"), ("target", "target"),
                ("is_shared_to_all", "isSharedToAll"),
                ("use_workspace_managed_identity", "useWorkspaceManagedIdentity")):
            value = getattr(actual, attribute)
            if (not isinstance(value, type(expected[key]))
                    or (type(expected[key]) is bool and type(value) is not bool)
                    or value != expected[key]):
                raise ProvisioningError("connection_readback_mismatch")
        if (not isinstance(actual.metadata, dict)
                or any(actual.metadata.get(k) != v for k, v in expected["metadata"].items())
                or actual.shared_user_list or getattr(actual, "credentials", None)):
            raise ProvisioningError("connection_readback_mismatch")
    except (AttributeError, TypeError):
        raise ProvisioningError("connection_response_invalid") from None


def connection_model(sdk, item):
    properties = item["properties"]
    model = (sdk.ManagedIdentityAuthTypeConnectionProperties
             if properties["authType"] == "ManagedIdentity"
             else sdk.AADAuthTypeConnectionProperties)
    return sdk.ConnectionPropertiesV2BasicResource(properties=model(
        category=properties["category"], target=properties["target"],
        is_shared_to_all=False, use_workspace_managed_identity=True,
        metadata=properties["metadata"], shared_user_list=[]))


async def apply_connections(env, config, context):
    plan = connection_plan(env, config)
    project = _resource_id(env["foundryProjectId"], PROJECT)
    args = (project["group"], project["account"], project["project"])
    result = await call(lambda: context.management.projects.get(*args), context.deadline)
    if not isinstance(result.id, str) or result.id.lower() != env["foundryProjectId"].lower():
        raise ProvisioningError("connection_project_response_invalid")
    operations = context.management.project_connections
    results = []
    for item in plan:
        existing = await call(lambda: operations.get(*args, item["name"]),
                              context.deadline, missing=True)
        if existing is not None:
            _confirm(existing, item, compare=False)
            try:
                _confirm(existing, item)
            except ProvisioningError:
                state = "updated"
            else:
                results.append({"name": item["name"], "id": item["id"], "status": "existing"})
                continue
        else:
            state = "created"
        written = await call(
            lambda: operations.create(*args, item["name"],
                                      connection=connection_model(context.sdk, item)),
            context.deadline, mutation=True)
        _confirm(written, item)
        _confirm(await call(lambda: operations.get(*args, item["name"]),
                            context.deadline), item)
        results.append({"name": item["name"], "id": item["id"], "status": state})
    return {"status": "confirmed", "applied": True, "connections": results,
            "tool_connections_applied": len(config["tools"]),
            "tool_connection_mode": "reuse_confirmed_search",
            "toolbox_created": False, "agent_tools_registered": False}


def provision_connections(env, config, *, apply=False, timeout_seconds=30):
    plan = connection_plan(env, config)
    if not apply:
        return {"status": "planned", "applied": False,
                "connections": [{"name": item["name"], "id": item["id"]} for item in plan],
                "tool_connections_applied": 0, "tool_connections_selected": len(config["tools"])}

    async def execute():
        async with session(env, management=True, timeout_seconds=timeout_seconds) as context:
            return await apply_connections(env, config, context)

    return asyncio.run(execute())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--validate-config", action="store_true",
                        help="Offline schema validation only; not a deployment plan.")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        config = validate_config(json.loads(args.config.read_text(encoding="utf-8")))
        if args.validate_config:
            if args.apply:
                raise ProvisioningError("connection_flags_conflict")
            result = {"status": "config_validated", "applied": False}
        else:
            connection_plan(os.environ, config)
            result = provision_connections(os.environ, config, apply=args.apply)
    except (OSError, ValueError):
        print(json.dumps({"status": "failed", "reason": "connection_config_unreadable"}))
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
