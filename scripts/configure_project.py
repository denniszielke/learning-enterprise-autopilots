"""Explicit postprovision: connections, private Memory and guarded knowledge planning."""

import argparse
import asyncio
import json
import os
from pathlib import Path

from scripts.deployment_auth import ProvisioningError, acquire_token
from scripts.deployment_sdk import session
from scripts.deployment_sdk import call
from scripts.ingest_markdown import ensure_index, confirm_schema
from scripts.project_config import compose, memory_definition
from src.program_coordinator.foundry import AgentError
from scripts.provision_connections import (
    DEFAULT_CONFIG, apply_connections, connection_plan, provision_connections, validate_config,
)
from scripts.provision_memory import (
    DEFAULT_DEFINITION, apply_store, provision_store, validate_definition,
    _confirm_store,
)
from scripts.provision_knowledge import (
    DEFAULT_CONFIG as DEFAULT_KNOWLEDGE_CONFIG, knowledge_plan, refuse_unadmitted_apply,
)


def configure(env, config, memory, *, apply=False, knowledge=None, agent=None,
              runtime_sources=None, **legacy):
    connection_plan(env, config)
    validate_definition(memory)
    if any(env.get(key) != expected for key, expected in (
            ("FOUNDRY_MEMORY_STORE_NAME", memory["name"]),
            ("MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME", memory["definition"]["chat_model"]),
            ("MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME",
             memory["definition"]["embedding_model"]))):
        raise ProvisioningError("memory_deployment_output_mismatch")
    plan = knowledge_plan({"mode": "disabled"} if knowledge is None else knowledge, env)
    project = compose(env, agent, runtime_sources, knowledge) if agent is not None else None
    # Refuse blocked phases before authentication or any connection/Memory mutation.
    refuse_unadmitted_apply(plan, apply=apply)
    if legacy:
        raise ProvisioningError("deployment_legacy_transport_unsupported")
    if apply:
        async def execute():
            async with session(env, project_endpoint=env["FOUNDRY_PROJECT_ENDPOINT"],
                               search_endpoint=env["AZURE_AI_SEARCH_ENDPOINT"] if project else None,
                               search_api_version="2025-09-01",
                               management=True) as context:
                # Reject incompatible existing resources before any phase can mutate.
                existing = await call(lambda: context.project.beta.memory_stores.get(memory["name"]),
                                      context.deadline, missing=True)
                if existing is not None:
                    _confirm_store(existing, memory)
                for schema in project["shared_indexes"] if project else []:
                    index = await call(lambda: context.search.get_index(schema["name"]),
                                       context.deadline, missing=True)
                    if index is not None:
                        confirm_schema(index, schema)
                connections = await apply_connections(env, config, context)
                store = await apply_store(memory, context)
                indexes = []
                for schema in project["shared_indexes"] if project else []:
                    indexes.append({"index": schema["name"], "status": await ensure_index(
                        schema, context, create_index=True)})
                return connections, store, indexes
        connections, store, indexes = asyncio.run(execute())
    else:
        connections = provision_connections(env, config)
        store = provision_store(memory)
        indexes = [{"index": schema["name"], "status": "planned",
                    "definition": schema} for schema in project["shared_indexes"]] if project else []
    return {"status": "confirmed" if apply else "planned", "applied": apply,
            "connections": connections, "memory": store, "knowledge": plan,
            "shared_indexes": indexes,
            **({"runtime": project["runtime"], "readiness": project["readiness"],
                "deployment_parameters": project["deployment_parameters"],
                "azd_environment": project["azd_environment"],
                "required_read_access": project["required_read_access"],
                "unavailable_sources": project["unavailable_sources"]} if project else {})}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--memory-definition", type=Path, default=DEFAULT_DEFINITION)
    parser.add_argument("--knowledge-config", type=Path, default=DEFAULT_KNOWLEDGE_CONFIG)
    parser.add_argument("--deployment-config", type=Path,
                        default=DEFAULT_CONFIG.parent / "deployment.example.json")
    parser.add_argument("--agent-config", type=Path, default=DEFAULT_CONFIG.parent / "agent.json")
    parser.add_argument("--emit-runtime-env", action="store_true",
                        help="Emit trusted environment JSON (contains scope bindings); no secrets.")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        config = validate_config(json.loads(args.config.read_text(encoding="utf-8")))
        memory = json.loads(args.memory_definition.read_text(encoding="utf-8"))
        knowledge = json.loads(args.knowledge_config.read_text(encoding="utf-8"))
        deployment = json.loads(args.deployment_config.read_text(encoding="utf-8"))
        if deployment.get("offline_example") is True:
            if args.apply:
                raise ProvisioningError("project_offline_example_apply_denied")
            from scripts.deploy_application import example_environment
            env = example_environment(deployment)
        else:
            env = os.environ
        if deployment.get("tenant_id") != env.get("AZURE_TENANT_ID"):
            raise ProvisioningError("project_source_tenant_mismatch")
        result = configure(env, config, memory_definition(memory, env), apply=args.apply,
                           knowledge=knowledge,
                           agent=json.loads(args.agent_config.read_text(encoding="utf-8")),
                           runtime_sources=deployment["runtime_sources"])
        if args.emit_runtime_env:
            result = result["runtime"]
        else:
            result.pop("runtime", None)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print(json.dumps({"status": "failed", "reason": "deployment_definition_unreadable"}))
        return 1
    except (ProvisioningError, AgentError) as error:
        print(json.dumps({"status": "failed", "reason": str(error), "http_status": error.status,
                          **({"cleanup_failed": True} if getattr(error, "cleanup_failed", False)
                             else {})}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
