"""Trusted project-output composition shared by local setup and hosted deployment."""

from copy import deepcopy
from hashlib import sha256
import json
import re

from scripts.deployment_auth import ProvisioningError
from scripts.provision_connections import connection_plan
from scripts.provision_knowledge import knowledge_plan
from scripts.provision_memory import validate_definition
from src.program_coordinator.agent import AgentSettings
from src.program_coordinator.foundry import AgentError, identifier
from src.program_coordinator.shared_documents import definition


def require(condition, reason):
    if not condition:
        raise ProvisioningError(reason)


def memory_definition(template, env):
    payload = deepcopy(template)
    payload["name"] = env.get("FOUNDRY_MEMORY_STORE_NAME")
    payload["definition"]["chat_model"] = env.get("MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME")
    payload["definition"]["embedding_model"] = env.get("MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME")
    return validate_definition(payload)


def shared_index(tenant, owner, program):
    boundary = json.dumps([tenant, owner, program], separators=(",", ":")).encode()
    return "shared-documents-" + sha256(boundary).hexdigest()[:32]


def validate_read_indexes(value):
    require(isinstance(value, list) and len(value) <= 100 and
            all(isinstance(name, str) and re.fullmatch(
                r"[a-z0-9][a-z0-9-]{0,126}[a-z0-9]", name) and "--" not in name
                for name in value) and len(set(value)) == len(value),
            "project_read_index_names_invalid")
    return value


def validate_rbac_environment(env):
    try:
        validate_read_indexes(json.loads(env.get("AUTOPILOT_READ_INDEX_NAMES_JSON", "[]")))
    except (ValueError, TypeError):
        raise ProvisioningError("project_read_index_names_invalid") from None
    for key in ("HOSTED_RUNTIME_PRINCIPAL_ID", "LOCAL_RUNTIME_PRINCIPAL_ID"):
        value = env.get(key, "")
        require(isinstance(value, str) and (not value or re.fullmatch(
            r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", value)),
            "project_rbac_principal_invalid")
    require(env.get("LOCAL_RUNTIME_PRINCIPAL_TYPE", "User") in
            {"User", "Group", "ServicePrincipal"}, "project_rbac_principal_invalid")


def compose(env, agent, sources=None, knowledge=None):
    """Configuration is not service readiness; never guess tenant/model/graph resources."""
    connection_plan(env, {"api_version": "2025-06-01", "tools": []})
    selected = deepcopy(agent)
    selected.setdefault("private_memory_read_default", True)
    require(selected["private_memory"]["endpoint_env"] == "FOUNDRY_PROJECT_ENDPOINT"
            and selected["private_memory"]["store_env"] == "FOUNDRY_MEMORY_STORE_NAME",
            "project_memory_environment_mismatch")
    require(isinstance(env.get("AUTOPILOT_STATE_INDEX"), str) and re.fullmatch(
        r"[a-z0-9][a-z0-9-]{0,126}[a-z0-9]", env["AUTOPILOT_STATE_INDEX"])
        and "--" not in env["AUTOPILOT_STATE_INDEX"], "project_state_index_invalid")
    for field in ("FOUNDRY_MEMORY_STORE_NAME", "MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME"):
        require(isinstance(env.get(field), str) and re.fullmatch(
            r"[A-Za-z0-9_-]{1,128}", env[field]), "project_memory_output_invalid")
    knowledge = {"mode": "disabled"} if knowledge is None else knowledge
    graph = knowledge_plan(knowledge, env)
    unavailable = []
    if sources is not None:
        require(isinstance(sources, dict) and set(sources) == {"ontology", "instances"}
                and type(sources["ontology"]) is bool
                and isinstance(sources["instances"], dict)
                and set(sources["instances"]) == set(selected["instances"]),
                "project_source_configuration_invalid")
        tenant = env.get("AZURE_TENANT_ID")
        require(isinstance(tenant, str) and re.fullmatch(
            r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", tenant),
            "project_source_tenant_required")
        bindings = {}
        for instance, scope in sources["instances"].items():
            require(isinstance(scope, dict) and
                    {"program", "shared_owner", "corpora"} <= set(scope) <=
                    {"program", "shared_owner", "corpora", "topic_fields"},
                    "project_source_configuration_invalid")
            try:
                identifier(scope["program"])
                identifier(scope["shared_owner"])
            except AgentError:
                raise ProvisioningError("project_source_scope_invalid") from None
            require(scope["shared_owner"] == selected["instances"][instance]["owner"],
                    "project_shared_owner_mismatch")
            binding = {
                "tenant": tenant, "program": scope["program"],
                "shared": {"index": shared_index(tenant, scope["shared_owner"], scope["program"]),
                           "owner": scope["shared_owner"], "corpora": scope["corpora"]},
                "topic": None, "entity": None}
            if graph["mode"] == "topic" and "index_definitions" in knowledge and "topic_fields" in scope:
                fields = scope["topic_fields"]
                require(isinstance(fields, dict) and set(fields) == {
                    "id", "title", "description", "parent", "level", "size"},
                    "project_topic_fields_invalid")
                exported = {field["name"]: field for field in
                            knowledge["index_definitions"]["topic"]["fields"]}
                for key, name in fields.items():
                    expected = "Edm.Int32" if key in {"level", "size"} else "Edm.String"
                    require(isinstance(name, str) and exported.get(name, {}).get("type") == expected
                            and exported[name].get("retrievable") is True,
                            "project_topic_fields_invalid")
                binding["topic"] = {
                    "index": knowledge["topic_index"], "knowledge_source": knowledge["knowledge_source"],
                    "knowledge_base": knowledge["knowledge_base"], "fields": fields,
                    **{key: knowledge[key] for key in
                       ("content_index", "vector_field", "content_field")}}
            else:
                unavailable.append({"instance": instance, "source": "topic",
                                    "reason": "knowledge_disabled" if graph["mode"] == "disabled"
                                    else "topic_definition_and_field_mapping_required"})
            unavailable.append({"instance": instance, "source": "entity",
                                "reason": "knowledge_disabled" if graph["mode"] == "disabled"
                                else "entity_source_and_created_graph_definition_unavailable"})
            bindings[instance] = binding
        configured = {"ontology": sources["ontology"], "instances": bindings}
        previous = selected.get("read_sources", {})
        require(not previous.get("instances") or previous == configured,
                "project_source_definition_mismatch")
        selected["read_sources"] = configured
    settings = AgentSettings(selected)
    schemas = {}
    for scope in settings.read_sources["instances"].values():
        if scope["shared"]:
            name = scope["shared"]["index"]
            require(name != env["AUTOPILOT_STATE_INDEX"],
                    "shared_document_state_index_denied")
            schemas[name] = definition(name, ProvisioningError)
    for instance, scope in settings.read_sources["instances"].items():
        require(scope["tenant"] == env.get("AZURE_TENANT_ID"), "project_source_tenant_mismatch")
        tools = {"shared_knowledge_search"} if scope["shared"] else set()
        if settings.read_sources["ontology"]:
            tools.add("ontology_read")
        if scope["topic"]:
            tools.update({"topics_read", "knowledge_graph_query"})
        if scope["entity"]:
            tools.add("knowledge_graph_query")
        principal = settings.instances[instance]
        require(tools <= settings.user_grants[principal.owner] &
                settings.agent_grants[principal.agent] & settings.scenario_grants,
                "project_source_read_grants_missing")
        for kind in ("topic", "entity"):
            binding = scope[kind]
            if binding:
                require(not any(binding.get(key) == env["AUTOPILOT_STATE_INDEX"] or
                                binding.get(key) in schemas
                                for key in ("index", "content_index", "graph_index")),
                        "project_source_index_collision")
    runtime = {key: env[key] for key in (
        "FOUNDRY_PROJECT_ENDPOINT", "FOUNDRY_MEMORY_STORE_NAME",
        "AZURE_AI_SEARCH_ENDPOINT", "AUTOPILOT_STATE_INDEX")}
    runtime.update(ModelDeployment=env["MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME"],
                   AUTOPILOT_AGENT_CONFIG_JSON=json.dumps(selected, sort_keys=True))
    read_indexes = set(schemas)
    for scope in settings.read_sources["instances"].values():
        for kind in ("topic", "entity"):
            if scope[kind]:
                read_indexes.update(scope[kind][key] for key in
                                    ("index", "content_index", "graph_index") if key in scope[kind])
    validate_read_indexes(sorted(read_indexes))
    return {"agent": selected, "runtime": runtime, "shared_indexes": list(schemas.values()),
            "unavailable_sources": unavailable, "knowledge": graph,
            "required_read_access": [
                {"scope": env["searchServiceId"] + "/indexes/" + index,
                 "role": "Search Index Data Reader",
                 "role_definition_id": "1407120a-92aa-4202-b7e9-c0e197c71c8f"}
                for index in sorted(read_indexes)],
            "deployment_parameters": {
                "readIndexNamesJson": {"value": json.dumps(sorted(read_indexes), separators=(",", ":"))}},
            "azd_environment": {
                "AUTOPILOT_READ_INDEX_NAMES_JSON": json.dumps(sorted(read_indexes), separators=(",", ":"))},
            "readiness": "source_configured_not_live_verified"}
