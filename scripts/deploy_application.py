"""Source-grounded hosted Activity deployment. Offline plan; explicit stage/apply.

No deployment REST, subprocess recipes, retries of writes, or consent grants.
Source support is not admitted SDK compatibility or live deployment evidence.
"""

import argparse
import asyncio
from contextlib import asynccontextmanager
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import tarfile
from types import SimpleNamespace
from urllib.parse import urlsplit

from scripts.deployment_auth import ProvisioningError
from scripts.deployment_sdk import call, session, require_admission, _finish_cleanup
from scripts.package_application import image_contract, source_payload, dockerfile
from scripts.package_policy import PolicyError
from scripts.project_config import compose
from scripts.provision_connections import (
    connection_plan, _resource_id, PROJECT, SCOPE, _confirm, connection_model,
)
from src.program_coordinator.activity_host import BOT_SCOPE, HostSettings
from src.program_coordinator.agent import AgentSettings, WORK_IQ_SCOPE
from src.program_coordinator.foundry import AgentError

ROOT = Path(__file__).resolve().parents[1]
GUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
ROLES = {
    "foundry": "53ca6127-db72-4b80-b1b0-d745d6d5456d",
    "schema": "acdd72a7-3385-48ef-bd42-f606fba81ae7",
    "state": "8ebe5a00-799e-43f5-93ac-243d3dce84a7",
    "telemetry": "3913510d-42f4-4e42-8a64-420c390055eb",
    "secret": "4633458b-17de-408a-b874-0445c86b69e6",
}


def require(value, reason):
    if not value:
        raise ProvisioningError(reason)


def guid(value):
    require(isinstance(value, str) and GUID.fullmatch(value), "hosted_identity_invalid")
    return value


def text(value, pattern, reason):
    require(isinstance(value, str) and re.fullmatch(pattern, value), reason)
    return value


def plan(env, config, agent, knowledge=None):
    """Validate the whole intent before any SDK imports, credentials or writes."""
    require(isinstance(config, dict), "hosted_config_invalid")
    config = dict(config)
    example = config.pop("offline_example", False)
    sources = config.pop("runtime_sources", None)
    require(type(example) is bool, "hosted_example_mode_invalid")
    require(isinstance(config, dict) and set(config) == {
        "schema_version", "name", "images", "image_digest", "tenant_id", "cpu", "memory",
        "channels", "work_iq", "bindings", "auth_secret", "publish", "recovery",
        "work_iq_resource_app_id"}, "hosted_config_invalid")
    require(type(config["schema_version"]) is int and config["schema_version"] == 1,
            "hosted_config_invalid")
    text(config["name"], r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", "hosted_name_invalid")
    guid(config["tenant_id"])
    require(env.get("AZURE_TENANT_ID") == config["tenant_id"], "hosted_tenant_mismatch")
    connections = connection_plan(env, {"api_version": "2025-06-01", "tools": []})
    images = config["images"]
    require(isinstance(images, dict) and set(images) == {
        "registry", "runtime_image", "output_image"}, "hosted_image_invalid")
    image_contract(**images)
    require(images["registry"] == env["AZURE_CONTAINER_REGISTRY_ENDPOINT"],
            "hosted_registry_mismatch")
    digest = text(config["image_digest"], r"(?:sha256:[0-9a-f]{64})?",
                  "hosted_digest_invalid")
    require(config["cpu"] in ("1", "2") and config["memory"] in ("2Gi", "4Gi"),
            "hosted_compute_invalid")
    require(type(config["work_iq"]) is bool and isinstance(config["channels"], list)
            and set(config["channels"]) <= {"msteams", "agents:email"}
            and len(set(config["channels"])) == len(config["channels"]),
            "hosted_channels_invalid")
    if config["work_iq"]:
        require(bool(config["channels"]), "hosted_work_iq_channels_required")
        guid(config["work_iq_resource_app_id"])
    else:
        require(config["work_iq_resource_app_id"] == "", "hosted_work_iq_disabled")
    selected = json.loads(json.dumps(agent))
    selected["collaboration"] = {
        "host": "m365_agents" if config["channels"] else "disabled", "outbound": False}
    selected["work_iq"], selected["web_iq"] = config["work_iq"], False
    composition = compose(env, selected, sources, knowledge)
    selected = composition["agent"]
    settings = AgentSettings(selected)
    require(isinstance(config["bindings"], list), "hosted_bindings_invalid")
    if config["channels"]:
        host = {"client_id": "00000000-0000-0000-0000-000000000001",
                "tenant_id": config["tenant_id"], "auth_handler": "AGENTIC",
                "bindings": config["bindings"]}
        HostSettings(host, settings)
        require(all(set(b["channels"]) <= set(config["channels"])
                    for b in config["bindings"]), "hosted_binding_channel_not_enabled")
        host["client_id"] = "platform_blueprint"
    else:
        require(not config["bindings"], "hosted_disabled_bindings")
        host = None
    secret = config["auth_secret"]
    require(isinstance(secret, dict) and set(secret) == {
        "vault_resource_id", "vault_url", "name", "version"}, "hosted_secret_invalid")
    vault = _resource_id(secret["vault_resource_id"],
                         SCOPE + r"Microsoft.KeyVault/vaults/(?P<name>[a-zA-Z0-9-]{3,24})")
    project = _resource_id(env["foundryProjectId"], PROJECT)
    require(vault["subscription"] == project["subscription"]
            and vault["group"] == project["group"]
            and secret["vault_url"] == f"https://{vault['name']}.vault.azure.net",
            "hosted_secret_scope_mismatch")
    text(secret["name"], r"[a-zA-Z0-9-]{1,127}", "hosted_secret_invalid")
    text(secret["version"], r"[0-9a-f]{32}", "hosted_secret_invalid")
    recovery = config["recovery"]
    require(isinstance(recovery, dict) and set(recovery) == {"version", "session_id"},
            "hosted_recovery_invalid")
    text(recovery["version"], r"[A-Za-z0-9_.-]{0,128}", "hosted_version_invalid")
    text(recovery["session_id"], r"[A-Za-z0-9_-]{0,128}", "hosted_session_invalid")
    publish = config["publish"]
    require(isinstance(publish, dict) and set(publish) == {
        "scope", "display_name", "app_version", "short_description", "full_description",
        "developer_name", "developer_website_url", "privacy_url", "terms_of_use_url"},
        "hosted_publish_invalid")
    require(publish["scope"] in ("Personal", "Shared", "Tenant"), "hosted_publish_scope_invalid")
    for key, value in publish.items():
        require(isinstance(value, str) and 0 < len(value) <= 512
                and not any(ord(c) < 32 for c in value), "hosted_publish_invalid")
        if key.endswith("_url"):
            text(value, r"https://[a-zA-Z0-9.-]+(?:/[a-zA-Z0-9_./-]*)?",
                 "hosted_publish_url_invalid")
    text(publish["app_version"], r"[0-9]+\.[0-9]+\.[0-9]+", "hosted_publish_invalid")
    _resource_id(env.get("applicationInsightsResourceId"),
                 SCOPE + r"Microsoft.Insights/components/[A-Za-z0-9_.-]{1,260}")
    text(env.get("AUTOPILOT_STATE_INDEX"), r"[a-z0-9][a-z0-9-]{1,127}",
         "hosted_state_index_invalid")
    text(env.get("MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME"),
         r"[A-Za-z0-9_.-]{1,128}", "hosted_model_invalid")
    text(env.get("FOUNDRY_MEMORY_STORE_NAME"), r"[A-Za-z0-9_-]{1,128}",
         "hosted_memory_invalid")
    prefix = "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__"
    handler = "AGENTAPPLICATION__USERAUTHORIZATION__HANDLERS__AGENTIC__"
    runtime = {
        "HOST": "0.0.0.0", "PORT": "8088", "AUTH_HANDLER_NAME": "AGENTIC",
        prefix + "AUTHTYPE": "IdentityProxyManager",
        prefix + "TENANTID": config["tenant_id"],
        prefix + "AUTHORITY": f"https://login.microsoftonline.com/{config['tenant_id']}",
        prefix + "SCOPES__0": BOT_SCOPE,
        "CONNECTIONSMAP__0__SERVICEURL": "*",
        "CONNECTIONSMAP__0__CONNECTION": "SERVICE_CONNECTION",
        handler + "TYPE": "AgenticUserAuthorization",
        handler + "SETTINGS__SCOPES": BOT_SCOPE,
        "AGENTAPPLICATION__STARTTYPINGTIMER": "false",
        "AGENTAPPLICATION__USERAUTHORIZATION__AUTOSIGNIN": "false",
        "AGENTAPPLICATION__REMOVERECIPIENTMENTION": "false",
        "AGENTAPPLICATION__NORMALIZEMENTIONS": "false",
        "AUTOPILOT_AUTH_SECRET_VAULT_URL": secret["vault_url"],
        "AUTOPILOT_AUTH_SECRET_NAME": secret["name"],
        "AUTOPILOT_AUTH_SECRET_VERSION": secret["version"],
        "FOUNDRY_PROJECT_ENDPOINT": env["FOUNDRY_PROJECT_ENDPOINT"],
        "FOUNDRY_MEMORY_STORE_NAME": env["FOUNDRY_MEMORY_STORE_NAME"],
        "AZURE_AI_SEARCH_ENDPOINT": env["AZURE_AI_SEARCH_ENDPOINT"],
        "AUTOPILOT_STATE_INDEX": env["AUTOPILOT_STATE_INDEX"],
        "ModelDeployment": env["MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME"],
        "AZURE_AI_PROJECTS_CONSOLE_LOGGING": "false",
        "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "false",
        "AUTOPILOT_AGENT_CONFIG_JSON": json.dumps(selected, sort_keys=True),
    }
    runtime.update(composition["runtime"])
    if host:
        runtime["AUTOPILOT_HOST_CONFIG_JSON"] = json.dumps(host, sort_keys=True)
    fingerprint = sha256(json.dumps({
        "name": config["name"], "image_digest": digest, "images": images,
        "runtime": runtime, "cpu": config["cpu"], "memory": config["memory"],
    }, sort_keys=True).encode()).hexdigest()
    return {"status": "planned", "config": config, "runtime": runtime, "connections": connections,
            "configuration": {"mode": "offline_example" if example else "operator",
                              "channels": config["channels"], "work_iq": config["work_iq"],
                              "outbound": False, "runtime_configuration": "hosted_environment_json"},
            "implementation_gaps": ["runtime_image_artifact_admission"],
            "source_readiness": composition["readiness"],
            "unavailable_sources": composition["unavailable_sources"],
            "required_read_access": composition["required_read_access"],
            "deployment_parameters": composition["deployment_parameters"],
            "azd_environment": composition["azd_environment"],
            "fingerprint": fingerprint, "vault_name": vault["name"],
            "stages": ["azd_provision", "configure_project", "provision_search", "build",
                       "create", "identity", "azd_hosted_rbac", "configure",
                       "verify-consent", "publish", "tenant_hire", "start"],
            "blockers": ["sdk_acquisition_unverified", "runtime_image_admission_not_implemented",
                         "external_versioned_blueprint_secret_required",
                         "actual_hosted_identity_rbac_required",
                         "delegated_consent_and_tenant_hiring_not_verified"]}


def report(value):
    """Never print runtime JSON, secret references, user bindings, tokens or errors."""
    return {k: value[k] for k in ("status", "fingerprint", "stages", "blockers",
                                "configuration", "implementation_gaps", "source_readiness",
                                "unavailable_sources")}


def require_image_admission():
    # No receipt/boolean/digest constitutes admission of the runtime's artifacts.
    # There is deliberately no CLI bypass. Package and image admission are
    # independent. This is an explicit CODE GAP, not solely missing external
    # evidence: no verifier currently binds OCI contents to authentic complete
    # package/core-metadata/feed-hop/publication/build provenance. The call sites
    # below are source-backed but NOT an executable end-to-end image pipeline.
    # Do not replace this refusal with a supplied receipt, boolean or digest.
    require_admission()
    raise ProvisioningError("runtime_image_admission_not_implemented")


def load_hosted_sdk():
    require_admission()
    try:
        from azure.ai.projects.models import (
            HostedAgentDefinition, ContainerConfiguration, ProtocolVersionRecord,
            AgentEndpointConfig, ProtocolConfiguration, ActivityProtocolConfiguration,
            BotServiceRbacAuthorizationScheme, VersionRefIndicator,
            Microsoft365PermissionScopes,
        )
        from azure.mgmt.applicationinsights.aio import ApplicationInsightsManagementClient
        from azure.mgmt.authorization.aio import AuthorizationManagementClient
        from msgraph import GraphServiceClient
        from msgraph.graph_request_adapter import GraphRequestAdapter
        from kiota_authentication_azure.azure_identity_authentication_provider import (
            AzureIdentityAuthenticationProvider,
        )
        from httpx import AsyncClient
        from msgraph.generated.service_principals.service_principals_request_builder import (
            ServicePrincipalsRequestBuilder,
        )
        from msgraph.generated.oauth2_permission_grants.oauth2_permission_grants_request_builder import (
            Oauth2PermissionGrantsRequestBuilder,
        )
        from kiota_abstractions.base_request_configuration import RequestConfiguration
    except ImportError:
        raise ProvisioningError("hosted_sdk_missing") from None
    return SimpleNamespace(**locals())


@asynccontextmanager
async def context(env):
    # Gate before all new SDK imports as well as the shared session.
    sdk = load_hosted_sdk()
    resources = []
    async with session(env, project_endpoint=env["FOUNDRY_PROJECT_ENDPOINT"],
                       management=True, timeout_seconds=120) as state:
        state.hosted_sdk = sdk
        options = {"retry_total": 0, "connection_timeout": 10, "read_timeout": 10,
                   "logging_enable": False}
        try:
            state.monitor = sdk.ApplicationInsightsManagementClient(
                state.credential, env["AZURE_SUBSCRIPTION_ID"], **options)
            resources.append(state.monitor)
            state.rbac = sdk.AuthorizationManagementClient(
                state.credential, env["AZURE_SUBSCRIPTION_ID"], **options)
            resources.append(state.rbac)
            yield state
        finally:
            await _finish_cleanup(resources)


async def version_readback(value, state, *, require_active=True):
    recovery = value["config"]["recovery"]["version"]
    require(bool(recovery), "hosted_recovery_version_required")
    version = await call(lambda: state.project.agents.get_version(
        value["config"]["name"], recovery), state.deadline)
    require(version.name == value["config"]["name"] and version.version == recovery
            and version.metadata.get("autopilot_plan") == value["fingerprint"],
            "hosted_version_readback_mismatch")
    confirm_definition(value, version)
    if require_active:
        require(version.status == "active", "hosted_version_not_active")
    else:
        require(version.status in ("creating", "active", "failed"), "hosted_version_unavailable")
    return version


def confirm_definition(value, version):
    config = value["config"]
    definition = version.definition
    image = config["images"]["output_image"].split(":")[0] + "@" + config["image_digest"]
    require(definition.kind == "hosted" and definition.cpu == config["cpu"]
            and definition.memory == config["memory"]
            and definition.container_configuration.image == image
            and definition.container_configuration.registry_connection_id == "acr-connection"
            and len(definition.protocol_versions) == 1
            and definition.protocol_versions[0].protocol == "activity"
            and definition.protocol_versions[0].version == "2.0.0"
            and all(definition.environment_variables.get(k) == v
                    for k, v in value["runtime"].items()),
            "hosted_definition_readback_mismatch")


def identity_mapping(version):
    """Use service principal_id explicitly; client IDs are never RBAC assignees."""
    try:
        instance, blueprint = version.instance_identity, version.blueprint
        require(instance.status == "active" and blueprint.status == "active",
                "hosted_identity_not_active")
        return {"runtime_principal_id": guid(instance.principal_id),
                "runtime_client_id": guid(instance.client_id),
                "blueprint_principal_id": guid(blueprint.principal_id),
                "blueprint_client_id": guid(blueprint.client_id)}
    except AttributeError:
        raise ProvisioningError("hosted_identity_mapping_missing") from None


async def wait_version(operations, name, version, deadline):
    for _ in range(24):
        resource = await call(lambda: operations.get_version(name, version), deadline)
        if resource.status == "active":
            return resource
        require(resource.status == "creating", "hosted_version_failed")
        await call(lambda: asyncio.sleep(2), deadline, empty=True)
    raise ProvisioningError("hosted_version_pending")


async def create(value, state):
    config, sdk = value["config"], state.hosted_sdk
    require(bool(config["channels"]), "hosted_channels_opt_in_required")
    require(bool(config["image_digest"]), "hosted_immutable_image_required")
    name = config["name"]
    # Never blindly create another version after a timeout/restart.
    existing = await call(lambda: state.project.agents.get(name), state.deadline, missing=True)
    if existing is not None:
        recovery = config["recovery"]["version"]
        require(bool(recovery), "hosted_existing_agent_select_recovery_version")
        # The selected existing version must be the current latest version.
        # Changed intent produces a new immutable version only after explicit
        # selection of that predecessor; unknown outcomes require read/recovery.
        latest = existing.versions.latest
        require(latest.version == recovery, "hosted_latest_version_changed")
        if latest.metadata.get("autopilot_plan") == value["fingerprint"]:
            return {"status": "version_exists", "version": recovery, "ready": False,
                    "next_stage": "identity"}
    image = config["images"]["output_image"].split(":")[0] + "@" + config["image_digest"]
    definition = sdk.HostedAgentDefinition(
        cpu=config["cpu"], memory=config["memory"], environment_variables=value["runtime"],
        container_configuration=sdk.ContainerConfiguration(
            image=image, registry_connection_id="acr-connection"),
        protocol_versions=[sdk.ProtocolVersionRecord(protocol="activity", version="2.0.0")])
    written = await call(lambda: state.project.agents.create_version(
        name, definition=definition, digital_worker_type="m365",
        metadata={"autopilot_plan": value["fingerprint"]},
        headers={"Foundry-Features": "DigitalWorker=V1Preview"}), state.deadline, mutation=True)
    checked = await call(lambda: state.project.agents.get_version(name, written.version),
                         state.deadline)
    require(checked.metadata.get("autopilot_plan") == value["fingerprint"]
            and checked.version == written.version,
            "hosted_version_readback_mismatch")
    confirm_definition(value, checked)
    # Do not wait for the workload probe before granting its newly-created
    # identity Search/telemetry/vault access: that creates a bootstrap deadlock.
    return {"status": "version_created", "version": checked.version, "ready": False,
            "next_stage": "identity"}


def required_roles(env, value, mapping):
    principal = mapping["runtime_principal_id"]
    scopes = {
        "foundry": env["foundryProjectId"], "schema": env["searchServiceId"],
        "state": env["searchServiceId"] + "/indexes/" + env["AUTOPILOT_STATE_INDEX"],
        "telemetry": env["applicationInsightsResourceId"],
        "secret": value["config"]["auth_secret"]["vault_resource_id"],
    }
    return ([(scope, principal, ROLES[role]) for role, scope in scopes.items()] +
            [(access["scope"], principal, access["role_definition_id"])
             for access in value["required_read_access"]])


async def verify_rbac(env, value, mapping, state):
    require(env.get("HOSTED_RUNTIME_PRINCIPAL_ID") == mapping["runtime_principal_id"]
            and env.get("HOSTED_AUTH_VAULT_NAME") == value["vault_name"],
            "hosted_rbac_deployment_binding_mismatch")
    try:
        indexes = json.loads(env.get("AUTOPILOT_READ_INDEX_NAMES_JSON", "null"))
    except (TypeError, ValueError):
        indexes = None
    expected = json.loads(value["azd_environment"]["AUTOPILOT_READ_INDEX_NAMES_JSON"])
    require(isinstance(indexes, list) and indexes == expected,
            "hosted_rbac_deployment_binding_mismatch")
    for scope, principal, role in required_roles(env, value, mapping):
        async def collect():
            records = []
            async for assignment in state.rbac.role_assignments.list_for_scope(
                    scope, filter="atScope()"):
                records.append(assignment)
                require(len(records) <= 200, "hosted_rbac_query_limit")
            return records
        assignments = await call(collect, state.deadline)
        require(any(a.principal_id == principal and a.scope.lower() == scope.lower()
                    and a.role_definition_id.lower().endswith("/" + role)
                    for a in assignments), "hosted_runtime_rbac_missing")


async def configure(env, value, state):
    version = await version_readback(value, state)
    mapping = identity_mapping(version)
    await verify_rbac(env, value, mapping, state)
    project = _resource_id(env["foundryProjectId"], PROJECT)
    resource = env["applicationInsightsResourceId"]
    component_name = resource.rsplit("/", 1)[1]
    insights = await call(lambda: state.monitor.components.get(
        project["group"], component_name), state.deadline)
    require(insights.id.lower() == resource.lower() and insights.disable_local_auth is True,
            "hosted_telemetry_resource_invalid")
    connection_string = insights.connection_string
    require(isinstance(connection_string, str) and connection_string.startswith(
        "InstrumentationKey="), "hosted_telemetry_connection_invalid")
    require(version.definition.environment_variables.get(
        "APPLICATIONINSIGHTS_CONNECTION_STRING") == connection_string,
        "hosted_telemetry_environment_mismatch")
    # Monitoring connection metadata is control-plane configuration, not an
    # authentication key. Ingestion still requires the emitting runtime's RBAC.
    item = {"name": "autopilot-monitoring",
            "id": env["foundryProjectId"] + "/connections/autopilot-monitoring",
            "properties": {"category": "AppInsights", "authType": "AAD", "target": resource,
                           "isSharedToAll": False, "useWorkspaceManagedIdentity": True,
                           "metadata": {"ApiType": "Azure", "ResourceId": resource,
                                        "ApplicationInsightsConnectionString": connection_string}}}
    args = (project["group"], project["account"], project["project"], item["name"])
    operations = state.management.project_connections
    current = await call(lambda: operations.get(*args), state.deadline, missing=True)
    if current is not None:
        # Do not overwrite a conflicting monitoring connection.
        _confirm(current, item)
    else:
        _confirm(await call(lambda: operations.create(
            *args, connection=connection_model(state.sdk, item)),
            state.deadline, mutation=True), item)
        _confirm(await call(lambda: operations.get(*args), state.deadline), item)
    # Agent versions are immutable. Inject monitoring before CREATE by resolving
    # this resource in that stage; configuring an existing version cannot pretend
    # a metadata patch updates the container environment.
    sdk = state.hosted_sdk
    endpoint = sdk.AgentEndpointConfig(
        protocol_configuration=sdk.ProtocolConfiguration(
            activity=sdk.ActivityProtocolConfiguration(enable_m365_public_endpoint=True)),
        authorization_schemes=[sdk.BotServiceRbacAuthorizationScheme()])
    current = await call(lambda: state.project.agents.get(value["config"]["name"]), state.deadline)
    if not endpoint_matches(current):
        await call(lambda: state.project.agents.update_details(
            value["config"]["name"], agent_endpoint=endpoint,
            headers={"Foundry-Features": "DigitalWorker=V1Preview"}),
            state.deadline, mutation=True)
    checked = await call(lambda: state.project.agents.get(value["config"]["name"]), state.deadline)
    require(endpoint_matches(checked), "hosted_endpoint_readback_mismatch")
    return {"status": "endpoint_and_monitoring_confirmed", "ready": False}


def endpoint_matches(resource):
    try:
        endpoint = resource.agent_endpoint
        return (endpoint.protocol_configuration.activity.enable_m365_public_endpoint is True
                and len(endpoint.authorization_schemes) == 1
                and endpoint.authorization_schemes[0].type == "BotServiceRbac")
    except (AttributeError, TypeError):
        return False


async def consent(value, mapping, state):
    if not value["config"]["work_iq"]:
        return {"status": "not_requested", "ready": False}
    sdk = state.hosted_sdk
    # Explicit no-retry HTTP client, owned and closed here. This is the official
    # Graph SDK adapter, not a handwritten deployment REST transport.
    http = sdk.AsyncClient(timeout=10, trust_env=False)
    try:
        provider = sdk.AzureIdentityAuthenticationProvider(
            state.credential, scopes=["https://graph.microsoft.com/.default"])
        graph = sdk.GraphServiceClient(request_adapter=sdk.GraphRequestAdapter(provider, client=http))
        return await _consent(value, mapping, state, graph)
    finally:
        await _finish_cleanup([SimpleNamespace(close=http.aclose)])


async def _consent(value, mapping, state, graph):
    """Read delegated Graph grants; permission requests/publish aren't consent."""
    sdk = state.hosted_sdk
    config = value["config"]
    if not config["work_iq"]:
        return {"status": "not_requested", "ready": False}
    # Read-only query uses a separate audience; no grant/create operation exists.
    await call(lambda: state.credential.get_token("https://graph.microsoft.com/.default"),
               state.deadline)
    query = sdk.ServicePrincipalsRequestBuilder.ServicePrincipalsRequestBuilderGetQueryParameters(
        filter=f"appId eq '{config['work_iq_resource_app_id']}'", top=2,
        select=["id", "appId", "servicePrincipalNames", "oauth2PermissionScopes"])
    response = await call(lambda: graph.service_principals.get(
        request_configuration=sdk.RequestConfiguration(query_parameters=query)), state.deadline)
    require(not response.odata_next_link and response.value and len(response.value) == 1,
            "hosted_work_iq_resource_unresolved")
    resource = response.value[0]
    require(resource.app_id == config["work_iq_resource_app_id"]
            and "api://workiq.svc.cloud.microsoft" in resource.service_principal_names
            and any(s.value == "WorkIQAgent.Ask" and s.is_enabled is True
                    for s in resource.oauth2_permission_scopes),
            "hosted_work_iq_scope_unverified")
    query = sdk.Oauth2PermissionGrantsRequestBuilder.Oauth2PermissionGrantsRequestBuilderGetQueryParameters(
        filter=f"clientId eq '{mapping['blueprint_principal_id']}'", top=100)
    grants = await call(lambda: graph.oauth2_permission_grants.get(
        request_configuration=sdk.RequestConfiguration(query_parameters=query)), state.deadline)
    require(not grants.odata_next_link, "hosted_consent_query_limit")
    for binding in config["bindings"]:
        require(any(g.client_id == mapping["blueprint_principal_id"]
                    and g.resource_id == resource.id
                    and "WorkIQAgent.Ask" in (g.scope or "").split()
                    and (g.consent_type == "AllPrincipals" or
                         (g.consent_type == "Principal" and g.principal_id == binding["object_id"]))
                    for g in grants.value or []), "hosted_delegated_consent_missing")
    return {"status": "delegated_grants_confirmed", "scope": WORK_IQ_SCOPE, "ready": False}


async def publish(value, state):
    version = await version_readback(value, state)
    mapping = identity_mapping(version)
    require(endpoint_matches(await call(lambda: state.project.agents.get(
        value["config"]["name"]), state.deadline)), "hosted_endpoint_not_configured")
    await consent(value, mapping, state)
    config = value["config"]
    metadata = config["publish"]
    operations = state.project.agents
    previous = await call(lambda: operations.get_microsoft365_publish_defaults(config["name"]),
                          state.deadline)
    if previous.app_version == metadata["app_version"] and previous.title_id:
        require(publication_matches(previous, config, mapping),
                "hosted_existing_publication_conflict")
        return {"status": "publication_metadata_existing", "ready": False,
                "blockers": ["published_manifest_permissions_external_verification",
                             "tenant_catalog_approval_and_hiring_external"]}
    # Scope is precisely selected. No legacy six MCP scopes; no implicit tenant grant.
    scopes = ([state.hosted_sdk.Microsoft365PermissionScopes(
        resource_app_id=config["work_iq_resource_app_id"], scopes=["WorkIQAgent.Ask"])]
        if config["work_iq"] else [])
    result = await call(lambda: state.project.agents.publish_to_microsoft365(
        config["name"], publish_scope=metadata["scope"],
        agent_display_name=metadata["display_name"], publish_as_autopilot=True,
        can_respond_without_mention=False, optional_permission_scopes=scopes,
        **{k: v for k, v in metadata.items() if k not in ("scope", "display_name")}),
        state.deadline, mutation=True)
    require(bool(result.title_id) and bool(result.teams_app_id),
            "hosted_publish_response_invalid")
    checked = await call(lambda: operations.get_microsoft365_publish_defaults(config["name"]),
                         state.deadline)
    require(publication_matches(checked, config, mapping)
            and checked.title_id == result.title_id and checked.teams_app_id == result.teams_app_id,
            "hosted_publish_readback_mismatch")
    require(endpoint_matches(await call(lambda: state.project.agents.get(
        config["name"]), state.deadline)), "hosted_endpoint_readback_mismatch")
    return {"status": "publication_metadata_confirmed", "ready": False,
            "blockers": ["tenant_catalog_approval_and_hiring_external",
                         "publish_readback_does_not_prove_consent_or_delivery"]}


def publication_matches(resource, config, mapping):
    expected = config["publish"]
    return (resource.app_registration_client_id == mapping["blueprint_client_id"]
            and resource.app_publish_scope == expected["scope"]
            and resource.agent_display_name == expected["display_name"]
            and resource.app_version == expected["app_version"]
            and bool(resource.title_id) and bool(resource.teams_app_id)
            and all(getattr(resource, key, None) == value for key, value in expected.items()
                    if key not in ("scope", "display_name", "app_version")))


async def session_stage(env, value, state, *, stop=False):
    config = value["config"]
    version = await version_readback(value, state)
    mapping = identity_mapping(version)
    session_id = config["recovery"]["session_id"]
    require(bool(session_id), "hosted_stable_session_id_required")
    operations = state.project.agents
    existing = await call(lambda: operations.get_session(config["name"], session_id),
                          state.deadline, missing=True)
    if stop:
        if existing is None or existing.status in ("idle", "deleted", "expired"):
            return {"status": "session_stopped", "ready": False}
        await call(lambda: operations.stop_session(config["name"], session_id),
                   state.deadline, mutation=True, empty=True)
        expected = {"idle", "deleted", "expired"}
    else:
        await verify_rbac(env, value, mapping, state)
        await consent(value, mapping, state)
        require(endpoint_matches(await call(lambda: operations.get(config["name"]), state.deadline)),
                "hosted_endpoint_not_configured")
        if existing is None:
            existing = await call(lambda: operations.create_session(
                config["name"], agent_session_id=session_id,
                version_indicator=state.hosted_sdk.VersionRefIndicator(agent_version=version.version)),
                state.deadline, mutation=True)
        require(existing.version_indicator.agent_version == version.version,
                "hosted_session_version_mismatch")
        expected = {"active"}
    for _ in range(24):
        checked = await call(lambda: operations.get_session(config["name"], session_id), state.deadline)
        if checked.status in expected:
            return {"status": "session_stopped" if stop else "compute_active",
                    "session_id": session_id, "ready": False,
                    "delivery_verified": False}
        require(checked.status in {"creating", "updating", "active", "deleting"},
                "hosted_session_failed")
        await call(lambda: asyncio.sleep(2), state.deadline, empty=True)
    raise ProvisioningError("hosted_session_pending")


async def execute(env, value, stage):
    require(value["configuration"]["mode"] != "offline_example",
            "hosted_offline_example_apply_denied")
    config = value["config"]
    if stage in ("create", "configure", "publish", "start"):
        require(bool(config["channels"]), "hosted_channels_opt_in_required")
        require(bool(config["image_digest"]), "hosted_immutable_image_required")
    if stage in ("identity", "configure", "verify-consent", "publish", "start", "stop"):
        require(bool(config["recovery"]["version"]), "hosted_recovery_version_required")
    if stage in ("start", "stop"):
        require(bool(config["recovery"]["session_id"]), "hosted_stable_session_id_required")
    if stage == "publish":
        require(not any("example.invalid" in text or "REPLACE" in text
                        for text in config["publish"].values()),
                "hosted_publisher_metadata_required")
    if stage in ("build", "create"):
        require_image_admission()
    if stage == "build":
        return await build_image(env, value)
    async with context(env) as state:
        if stage == "create":
            # Connection string is fetched via the genuine monitor SDK and passed
            # only to hosted environment, never printed or packaged.
            resource = env["applicationInsightsResourceId"]
            project = _resource_id(env["foundryProjectId"], PROJECT)
            insights = await call(lambda: state.monitor.components.get(
                project["group"], resource.rsplit("/", 1)[1]), state.deadline)
            require(insights.disable_local_auth is True and insights.id.lower() == resource.lower(),
                    "hosted_telemetry_resource_invalid")
            require(isinstance(insights.connection_string, str)
                    and insights.connection_string.startswith("InstrumentationKey="),
                    "hosted_telemetry_connection_invalid")
            value["runtime"]["APPLICATIONINSIGHTS_CONNECTION_STRING"] = insights.connection_string
            return await create(value, state)
        if stage == "configure":
            return await configure(env, value, state)
        if stage == "publish":
            mapping = identity_mapping(await version_readback(value, state))
            await verify_rbac(env, value, mapping, state)
            return await publish(value, state)
        if stage in ("start", "stop"):
            return await session_stage(env, value, state, stop=stage == "stop")
        if stage == "identity":
            for _ in range(24):
                version = await version_readback(value, state, require_active=False)
                try:
                    mapping = identity_mapping(version)
                    break
                except ProvisioningError as error:
                    if str(error) not in ("hosted_identity_mapping_missing", "hosted_identity_not_active"):
                        raise
                await call(lambda: asyncio.sleep(2), state.deadline, empty=True)
            else:
                raise ProvisioningError("hosted_identity_pending")
        else:
            mapping = identity_mapping(await version_readback(value, state))
        if stage == "verify-consent":
            return await consent(value, mapping, state)
        return {"status": "identity_confirmed", "identity": mapping,
                "deployment_parameters": {
                    **value["deployment_parameters"],
                    "hostedRuntimePrincipalId": {"value": mapping["runtime_principal_id"]},
                    "hostedAuthVaultName": {"value": value["vault_name"]}},
                "azd_environment": {
                    **value["azd_environment"],
                    "HOSTED_RUNTIME_PRINCIPAL_ID": mapping["runtime_principal_id"],
                    "HOSTED_AUTH_VAULT_NAME": value["vault_name"]},
                "required_rbac": [{"scope": s, "principal_id": p, "role_definition_id": r}
                                  for s, p, r in required_roles(env, value, mapping)],
                "ready": False}


def build_context(value):
    """Only the package allowlist and generated members enter the remote build."""
    files, declarations = source_payload(ROOT)
    files["SOURCE_MANIFEST.json"] = json.dumps({
        "schema_version": 1, "kind": "application_source",
        "files": {name: sha256(content).hexdigest() for name, content in files.items()},
        "required_dependencies": declarations,
    }, sort_keys=True).encode()
    files["Dockerfile"] = dockerfile(value["config"]["images"]["runtime_image"]).encode()
    files[".dockerignore"] = (
        "**\n!src/\n!src/program_coordinator/\n!scripts/\n"
        + "".join(f"!{name}\n" for name in files) + "!.dockerignore\n").encode()
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w", format=tarfile.USTAR_FORMAT) as stream:
        for name, content in sorted(files.items()):
            member = tarfile.TarInfo(name)
            member.size, member.mode, member.mtime = len(content), 0o644, 0
            stream.addfile(member, io.BytesIO(content))
    return archive.getvalue()


async def build_image(env, value):
    """ACR-managed Docker quick build/push, SDK source adopted, admission gated.

    ACR's temporary build-source upload is platform-only, NOT an application
    store or an entity graph Blob-source exception. No secret SAS is returned.
    """
    require_image_admission()
    try:
        from azure.mgmt.containerregistry.aio import ContainerRegistryManagementClient
        from azure.mgmt.containerregistry.v2019_06_01_preview.models import (
            DockerBuildRequest, PlatformProperties,
        )
        from azure.storage.blob.aio import BlobClient
        from azure.containerregistry.aio import ContainerRegistryClient
    except ImportError:
        raise ProvisioningError("image_sdk_missing") from None
    payload = build_context(value)
    project = _resource_id(env["foundryProjectId"], PROJECT)
    images = value["config"]["images"]
    # Content-addressed source intent + selected output tag enable read/recovery;
    # existing tags are never blindly overwritten or accepted as provenance.
    async with session(env, timeout_seconds=120) as state:
        resources = []
        try:
            management = ContainerRegistryManagementClient(
                state.credential, env["AZURE_SUBSCRIPTION_ID"],
                api_version="2019-06-01-preview", retry_total=0,
                connection_timeout=10, read_timeout=10, logging_enable=False)
            resources.append(management)
            registry = ContainerRegistryClient(
                endpoint="https://" + images["registry"], credential=state.credential,
                retry_total=0, connection_timeout=10, read_timeout=10, logging_enable=False)
            resources.append(registry)
            repository, tag = images["output_image"].split("/", 1)[1].rsplit(":", 1)
            existing = await call(lambda: registry.get_manifest_properties(repository, tag),
                                  state.deadline, missing=True)
            require(existing is None, "image_tag_exists_select_new_content_tag")
            source = await call(lambda: management.registries.get_build_source_upload_url(
                project["group"], env["AZURE_CONTAINER_REGISTRY_NAME"]), state.deadline,
                mutation=True)
            parsed = urlsplit(source.upload_url)
            require(parsed.scheme == "https" and parsed.hostname
                    and parsed.hostname.endswith(".blob.core.windows.net")
                    and not parsed.username and not parsed.password and not parsed.fragment
                    and isinstance(source.relative_path, str)
                    and not source.relative_path.startswith(("/", "http"))
                    and ".." not in source.relative_path,
                    "image_upload_response_invalid")
            blob = BlobClient.from_blob_url(source.upload_url, retry_total=0,
                                            connection_timeout=10, read_timeout=10,
                                            logging_enable=False)
            resources.append(blob)
            await call(lambda: blob.upload_blob(payload, overwrite=False),
                       state.deadline, mutation=True)
            request = DockerBuildRequest(
                docker_file_path="Dockerfile", platform=PlatformProperties(os="Linux", architecture="amd64"),
                source_location=source.relative_path, image_names=[repository + ":" + tag],
                is_push_enabled=True, no_cache=True, timeout=300, is_archive_enabled=False)
            poller = await call(lambda: management.registries.begin_schedule_run(
                project["group"], env["AZURE_CONTAINER_REGISTRY_NAME"], request,
                polling_interval=2), state.deadline, mutation=True)
            run = await call(lambda: poller.result(), state.deadline, mutation=True)
            require(run.status == "Succeeded", "image_build_not_succeeded")
            result = await call(lambda: registry.get_manifest_properties(repository, tag),
                                state.deadline)
            digest = text(result.digest, r"sha256:[0-9a-f]{64}", "image_digest_unconfirmed")
            confirmed = await call(lambda: registry.get_manifest_properties(repository, digest),
                                   state.deadline)
            require(confirmed.digest == digest, "image_digest_unconfirmed")
            return {"status": "image_built_and_pushed", "image": images["registry"] + "/"
                    + repository + "@" + digest, "image_digest": digest,
                    "run_id": run.run_id, "ready": False}
        finally:
            await _finish_cleanup(resources)


def example_environment(config):
    """A synthetic, isolated offline example; never used for --apply.

    Explicit mode is in the shipped JSON. No ambient tenant/subscription,
    credentials or azd setup is needed, and it cannot create cloud resources.
    """
    vault = _resource_id(config["auth_secret"]["vault_resource_id"],
                         SCOPE + r"Microsoft.KeyVault/vaults/(?P<name>[a-zA-Z0-9-]{3,24})")
    base = (f"/subscriptions/{vault['subscription']}/resourceGroups/{vault['group']}/providers/")
    project = base + "Microsoft.CognitiveServices/accounts/demo-foundry/projects/program-coordinator"
    registry = config["images"]["registry"]
    registry_name = registry.split(".", 1)[0]
    return {
        "AZURE_SUBSCRIPTION_ID": vault["subscription"], "AZURE_TENANT_ID": config["tenant_id"],
        "foundryAccountId": project.rsplit("/projects/", 1)[0], "foundryProjectId": project,
        "FOUNDRY_PROJECT_ENDPOINT":
            "https://demo-foundry.services.ai.azure.com/api/projects/program-coordinator",
        "searchServiceId": base + "Microsoft.Search/searchServices/demo-search",
        "AZURE_AI_SEARCH_ENDPOINT": "https://demo-search.search.windows.net",
        "AZURE_AI_SEARCH_CONNECTION_NAME": "shared-knowledge-search",
        "AZURE_AI_SEARCH_CONNECTION_ID": project + "/connections/shared-knowledge-search",
        "AZURE_CONTAINER_REGISTRY_RESOURCE_ID": base + "Microsoft.ContainerRegistry/registries/" + registry_name,
        "AZURE_CONTAINER_REGISTRY_NAME": registry_name, "AZURE_CONTAINER_REGISTRY_ENDPOINT": registry,
        "AZURE_CONTAINER_REGISTRY_CONNECTION_NAME": "acr-connection",
        "AZURE_CONTAINER_REGISTRY_CONNECTION_ID": project + "/connections/acr-connection",
        "FOUNDRY_MEMORY_STORE_NAME": "program-coordinator-private",
        "MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME": "memory-chat",
        "MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME": "memory-embedding",
        "AUTOPILOT_STATE_INDEX": "autopilot-continuations",
        "applicationInsightsResourceId": base + "Microsoft.Insights/components/demo-appi",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--agent-config", type=Path, default=ROOT / "config/agent.json")
    parser.add_argument("--knowledge-config", type=Path, default=ROOT / "config/knowledge.json")
    parser.add_argument("--stage", choices=["plan", "build", "create", "identity", "configure",
                                         "verify-consent", "publish", "start", "stop"], default="plan")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        config = json.loads(args.config.read_text())
        require(isinstance(config, dict), "hosted_config_invalid")
        if config.get("offline_example") is True:
            require(not args.apply, "hosted_offline_example_apply_denied")
            env = example_environment(config)
        else:
            env = os.environ
        value = plan(env, config, json.loads(args.agent_config.read_text()),
                     json.loads(args.knowledge_config.read_text()))
        if not args.apply:
            result = report(value)
            result["requested_stage"] = args.stage
        else:
            require(args.stage != "plan", "hosted_stage_required")
            result = asyncio.run(execute(env, value, args.stage))
    except (ProvisioningError, AgentError, PolicyError) as error:
        result = {"status": "blocked", "reason": str(error), "ready": False}
    except (ValueError, OSError, TypeError, AttributeError, KeyError):
        result = {"status": "blocked", "reason": "hosted_input_invalid", "ready": False}
    print(json.dumps(result, sort_keys=True))
    return int(result["status"] == "blocked")


if __name__ == "__main__":
    raise SystemExit(main())
