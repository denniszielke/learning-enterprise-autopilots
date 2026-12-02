"""Offline source contracts, NOT admitted imports or service execution evidence."""

import asyncio
from contextlib import redirect_stdout
from contextlib import asynccontextmanager
from copy import deepcopy
import io
import json
import os
import subprocess
import sys
from pathlib import Path
import tarfile
import time
from types import SimpleNamespace as Model
import unittest
from unittest.mock import AsyncMock, Mock, patch

from scripts import deploy_application as deploy
from scripts.deployment_auth import ProvisioningError
from src.program_coordinator import activity_host
from src.program_coordinator.foundry import AgentError
from tests.test_provision_connections import environment, BASE, service_error

ROOT = Path(__file__).resolve().parents[1]
TENANT = "00000000-0000-0000-0000-000000000002"
RUNTIME_CLIENT = "00000000-0000-0000-0000-000000000010"
RUNTIME_OBJECT = "00000000-0000-0000-0000-000000000011"
BLUEPRINT_CLIENT = "00000000-0000-0000-0000-000000000012"
BLUEPRINT_OBJECT = "00000000-0000-0000-0000-000000000013"
RESOURCE_APP = "00000000-0000-0000-0000-000000000020"
RESOURCE_OBJECT = "00000000-0000-0000-0000-000000000021"


def inputs(enabled=True):
    env = environment()
    env.update(AZURE_TENANT_ID=TENANT, AUTOPILOT_STATE_INDEX="autopilot-continuations",
               applicationInsightsResourceId=BASE + "Microsoft.Insights/components/demo-appi")
    config = json.loads((ROOT / "config/deployment.example.json").read_text())
    config.pop("offline_example")
    agent = json.loads((ROOT / "config/agent.json").read_text())
    from scripts.project_config import shared_index
    env.update(
        HOSTED_RUNTIME_PRINCIPAL_ID=RUNTIME_OBJECT,
        HOSTED_AUTH_VAULT_NAME="demo-auth",
        AUTOPILOT_READ_INDEX_NAMES_JSON=json.dumps(sorted({
            shared_index(TENANT, scope["shared_owner"], scope["program"])
            for scope in config["runtime_sources"]["instances"].values()})))
    if enabled:
        config["channels"] = ["msteams", "agents:email"]
        config["bindings"] = [{
            "tenant": TENANT, "object_id": "00000000-0000-0000-0000-000000000003",
            "caller_app": "00000000-0000-0000-0000-000000000004",
            "owner": "owner-atlas", "instance": "atlas-primary", "recipient": "registered-bot",
            "channels": config["channels"], "service_urls": ["https://smba.trafficmanager.net/amer/"],
        }]
        config["image_digest"] = "sha256:" + "b" * 64
    return env, config, agent


def version(value, *, number="1", status="active"):
    config = value["config"]
    return Model(name=config["name"], version=number, status=status,
        metadata={"autopilot_plan": value["fingerprint"]},
        instance_identity=Model(client_id=RUNTIME_CLIENT, principal_id=RUNTIME_OBJECT, status="active"),
        blueprint=Model(client_id=BLUEPRINT_CLIENT, principal_id=BLUEPRINT_OBJECT, status="active"),
        definition=Model(kind="hosted", cpu=config["cpu"], memory=config["memory"],
            environment_variables=deepcopy(value["runtime"]),
            container_configuration=Model(
                image=config["images"]["output_image"].split(":")[0] + "@" + config["image_digest"],
                registry_connection_id="acr-connection"),
            protocol_versions=[Model(protocol="activity", version="2.0.0")]))


def state(value):
    operations = Model(get=AsyncMock(side_effect=service_error(404)),
                       create_version=AsyncMock(return_value=Model(version="1")),
                       get_version=AsyncMock(return_value=version(value, status="creating")),
                       update_details=AsyncMock(), create_session=AsyncMock(),
                       get_session=AsyncMock(side_effect=service_error(404)), stop_session=AsyncMock(return_value=None))
    sdk = Model(**{name: Mock(side_effect=lambda **kw: Model(**kw)) for name in (
        "HostedAgentDefinition", "ContainerConfiguration", "ProtocolVersionRecord",
        "VersionRefIndicator", "Microsoft365PermissionScopes", "AgentEndpointConfig",
        "ActivityProtocolConfiguration", "ProtocolConfiguration", "BotServiceRbacAuthorizationScheme")})
    return Model(project=Model(agents=operations), hosted_sdk=sdk,
                 deadline=time.monotonic() + 20, credential=Model(get_token=AsyncMock()),
                 rbac=Model(role_assignments=Model(list_for_scope=Mock())))


class PlanTests(unittest.TestCase):
    def test_generated_shared_read_roles_target_real_runtime_principal_and_exact_indexes(self):
        env, config, agent = inputs(False)
        value = deploy.plan(env, config, agent)
        roles = deploy.required_roles(env, value, {"runtime_principal_id": RUNTIME_OBJECT})
        selected = json.loads(value["runtime"]["AUTOPILOT_AGENT_CONFIG_JSON"])
        indexes = {scope["shared"]["index"] for scope in selected["read_sources"]["instances"].values()}
        self.assertEqual({scope for scope, principal, role in roles
                          if role == "1407120a-92aa-4202-b7e9-c0e197c71c8f"},
                         {env["searchServiceId"] + "/indexes/" + index for index in indexes})
        self.assertEqual({principal for _, principal, _ in roles}, {RUNTIME_OBJECT})

    def test_optional_coordinator_read_bindings_survive_hosted_composition(self):
        env, config, agent = inputs()
        config.pop("runtime_sources")
        binding = {"tenant": TENANT, "program": "atlas", "shared": {
            "index": "shared-documents-engineering", "owner": "owner-atlas",
            "corpora": ["engineering"]}, "topic": None, "entity": None}
        agent["read_sources"] = {"ontology": True, "instances": {"atlas-primary": binding}}
        value = deploy.plan(env, config, agent)
        selected = json.loads(value["runtime"]["AUTOPILOT_AGENT_CONFIG_JSON"])
        self.assertEqual(selected["read_sources"], agent["read_sources"])
        binding["tenant"] = "foreign"
        with self.assertRaisesRegex(ProvisioningError, "project_source_tenant_mismatch"):
            deploy.plan(env, config, agent)
    def test_real_shipped_example_command_without_azd_environment(self):
        command = (
            "PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH "
            "PYTHONDONTWRITEBYTECODE=1 python -m scripts.deploy_application "
            "--config config/deployment.example.json --stage plan")
        env = {"PATH": str(Path(sys.executable).parent) + ":" + os.environ.get("PATH", ""),
               # Prove the opt-in offline example cannot accidentally use a
               # developer's ambient real tenant/subscription.
               "AZURE_TENANT_ID": "unrelated-ambient-tenant",
               "AZURE_SUBSCRIPTION_ID": "unrelated-ambient-subscription"}
        process = subprocess.run(["/bin/sh", "-c", command], cwd=ROOT, env=env,
                                 capture_output=True, text=True, timeout=20)
        self.assertEqual(process.returncode, 0, process.stderr + process.stdout)
        self.assertEqual(process.stderr, "")
        result = json.loads(process.stdout)
        self.assertEqual(result["status"], "planned")
        self.assertEqual(result["requested_stage"], "plan")
        self.assertEqual(result["stages"], [
            "azd_provision", "configure_project", "provision_search", "build", "create",
            "identity", "azd_hosted_rbac", "configure", "verify-consent", "publish",
            "tenant_hire", "start"])
        self.assertEqual(result["configuration"], {
            "mode": "offline_example", "channels": [], "work_iq": False, "outbound": False,
            "runtime_configuration": "hosted_environment_json"})
        self.assertEqual(result["implementation_gaps"], ["runtime_image_artifact_admission"])
        # The same file must never become cloud-deployable with --apply.
        blocked = subprocess.run(["/bin/sh", "-c", command + " --apply"], cwd=ROOT, env=env,
                                 capture_output=True, text=True, timeout=20)
        self.assertEqual(blocked.returncode, 1)
        self.assertEqual(json.loads(blocked.stdout)["reason"], "hosted_offline_example_apply_denied")

    def test_cli_dry_run_whole_plan_has_no_sdk_credentials_or_writes(self):
        env, _, _ = inputs(False)
        output = io.StringIO()
        with patch.dict(os.environ, env, clear=True), redirect_stdout(output), \
                patch.object(deploy, "context", side_effect=AssertionError("credential")), \
                patch.object(deploy, "load_hosted_sdk", side_effect=AssertionError("SDK")), \
                patch.object(Path, "write_text", side_effect=AssertionError("write")):
            code = deploy.main(["--config", str(ROOT / "config/deployment.example.json"),
                                "--stage", "build"])
        self.assertEqual(code, 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result["status"], "planned")
        self.assertEqual(result["requested_stage"], "build")
        self.assertNotIn("bindings", output.getvalue())

    def test_complete_payload_has_source_grounded_proxy_scope_and_actual_external_json(self):
        env, config, agent = inputs()
        with patch.object(deploy, "load_hosted_sdk", side_effect=AssertionError("import")), \
                patch.object(deploy, "session", side_effect=AssertionError("credential")):
            value = deploy.plan(env, config, agent)
        runtime = value["runtime"]
        self.assertEqual(runtime["CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE"],
                         "IdentityProxyManager")
        self.assertEqual(runtime["CONNECTIONS__SERVICE_CONNECTION__SETTINGS__SCOPES__0"],
                         activity_host.BOT_SCOPE)
        handler = "AGENTAPPLICATION__USERAUTHORIZATION__HANDLERS__AGENTIC__"
        self.assertEqual(runtime[handler + "TYPE"], "AgenticUserAuthorization")
        self.assertEqual(runtime[handler + "SETTINGS__SCOPES"], activity_host.BOT_SCOPE)
        self.assertNotIn(handler + "SETTINGS__SCOPES__0", runtime)
        self.assertNotIn("CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTSECRET", runtime)
        self.assertFalse(json.loads(runtime["AUTOPILOT_AGENT_CONFIG_JSON"])["collaboration"]["outbound"])
        self.assertEqual(json.loads(runtime["AUTOPILOT_HOST_CONFIG_JSON"])["bindings"], config["bindings"])
        runtime["FOUNDRY_AGENT_BLUEPRINT_CLIENT_ID"] = BLUEPRINT_CLIENT
        settings, host = activity_host.runtime_configuration(runtime, Path("/missing"), Path("/missing"))
        self.assertEqual(host.client_id, BLUEPRINT_CLIENT)
        self.assertEqual(host.tenant_id, TENANT)
        self.assertEqual(settings.collaboration_host, "m365_agents")
        self.assertNotIn("bindings", json.dumps(deploy.report(value)))

    def test_defaults_never_enable_work_iq_or_channels_and_permissions_are_explicit(self):
        env, config, agent = inputs(False)
        value = deploy.plan(env, config, agent)
        self.assertFalse(json.loads(value["runtime"]["AUTOPILOT_AGENT_CONFIG_JSON"])["work_iq"])
        self.assertNotIn("AUTOPILOT_HOST_CONFIG_JSON", value["runtime"])
        config["work_iq"] = True
        with self.assertRaisesRegex(ProvisioningError, "channels_required"):
            deploy.plan(env, config, agent)

    def test_invalid_whole_plan_rejected_before_construction_and_binding_not_widened(self):
        env, config, agent = inputs()
        config["bindings"][0]["channels"].append("agents:word")
        with self.assertRaisesRegex(ProvisioningError, "channels_invalid"):
            deploy.plan(env, config, agent)
        env, config, agent = inputs()
        config["auth_secret"]["vault_url"] = "https://off-host.example/secret"
        with self.assertRaisesRegex(ProvisioningError, "secret_scope_mismatch"):
            deploy.plan(env, config, agent)

    def test_remote_build_context_uses_pinned_acr_recipe_and_no_external_config_or_installer(self):
        env, config, agent = inputs()
        data = deploy.build_context(deploy.plan(env, config, agent))
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            names = archive.getnames()
            recipe = archive.extractfile("Dockerfile").read().decode()
            self.assertIn("FROM " + config["images"]["runtime_image"], recipe)
            self.assertIn('"src.program_coordinator.activity_host"', recipe)
            self.assertIn("src/program_coordinator/activity_host.py", names)
            ignore = archive.extractfile(".dockerignore").read().decode()
            self.assertIn("!src/program_coordinator/\n", ignore)
            self.assertEqual(ignore.count("!src/\n"), 1)
            self.assertNotIn("RUN ", recipe)
            self.assertNotIn("/run/autopilot", recipe)
            self.assertEqual([name for name in names if "config/" in name], ["config/ontology.json"])
            self.assertFalse(any(".env" in name for name in names))
            self.assertIn("SOURCE_MANIFEST.json", names)


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_readiness_requires_reprovisioned_binding_and_each_exact_read_role(self):
        env, config, agent = inputs()
        value = deploy.plan(env, config, agent)
        mapping = {"runtime_principal_id": RUNTIME_OBJECT}
        context = state(value)
        required = deploy.required_roles(env, value, mapping)
        async def assignments(scope, **kwargs):
            for selected, principal, role in required:
                if selected == scope:
                    yield Model(scope=scope, principal_id=principal,
                                role_definition_id="/roles/" + role)
        context.rbac.role_assignments.list_for_scope.side_effect = assignments
        await deploy.verify_rbac(env, value, mapping, context)
        for mutate in (
                {"HOSTED_RUNTIME_PRINCIPAL_ID": RUNTIME_CLIENT},
                {"AUTOPILOT_READ_INDEX_NAMES_JSON": "[]"}):
            with self.assertRaisesRegex(ProvisioningError, "deployment_binding_mismatch"):
                await deploy.verify_rbac({**env, **mutate}, value, mapping, context)
        missing_scope = value["required_read_access"][0]["scope"]
        async def missing(scope, **kwargs):
            if scope != missing_scope:
                async for record in assignments(scope, **kwargs):
                    yield record
        context.rbac.role_assignments.list_for_scope.side_effect = missing
        with self.assertRaisesRegex(ProvisioningError, "hosted_runtime_rbac_missing"):
            await deploy.verify_rbac(env, value, mapping, context)

    async def test_identity_stage_can_read_creating_version_before_runtime_rbac_bootstrap(self):
        env, config, agent = inputs()
        config["recovery"]["version"] = "1"
        value = deploy.plan(env, config, agent)
        context = state(value)  # deliberately status=creating; identity already exists
        @asynccontextmanager
        async def fixture_context(_env):
            yield context
        with patch.object(deploy, "context", fixture_context):
            result = await deploy.execute(env, value, "identity")
        self.assertEqual(result["status"], "identity_confirmed")
        self.assertEqual(result["identity"]["runtime_principal_id"], RUNTIME_OBJECT)
        self.assertEqual(result["deployment_parameters"]["hostedRuntimePrincipalId"],
                         {"value": RUNTIME_OBJECT})
        self.assertEqual(result["azd_environment"]["HOSTED_RUNTIME_PRINCIPAL_ID"], RUNTIME_OBJECT)
        self.assertNotEqual(result["azd_environment"]["HOSTED_RUNTIME_PRINCIPAL_ID"], RUNTIME_CLIENT)
        indexes = json.loads(result["azd_environment"]["AUTOPILOT_READ_INDEX_NAMES_JSON"])
        self.assertEqual(
            {env["searchServiceId"] + "/indexes/" + index for index in indexes},
            {entry["scope"] for entry in value["required_read_access"]})
        self.assertEqual(result["deployment_parameters"]["readIndexNamesJson"]["value"],
                         result["azd_environment"]["AUTOPILOT_READ_INDEX_NAMES_JSON"])
        self.assertEqual(result["azd_environment"]["HOSTED_AUTH_VAULT_NAME"], value["vault_name"])
        self.assertFalse(result["ready"])
        context.project.agents.get_version.assert_awaited_once()

    async def test_missing_image_admission_is_reported_as_code_gap_not_external_proof(self):
        with patch.object(deploy, "require_admission"), \
                patch.object(deploy, "context", side_effect=AssertionError("SDK constructed")):
            with self.assertRaisesRegex(ProvisioningError, "runtime_image_admission_not_implemented"):
                deploy.require_image_admission()

    async def test_publish_requests_only_opted_in_scope_and_confirms_persisted_metadata(self):
        env, config, agent = inputs()
        config["work_iq"], config["work_iq_resource_app_id"] = True, RESOURCE_APP
        config["recovery"]["version"] = "1"
        value = deploy.plan(env, config, agent)
        context = state(value)
        context.project.agents.get_version.return_value = version(value)
        endpoint = Model(agent_endpoint=Model(
            protocol_configuration=Model(activity=Model(enable_m365_public_endpoint=True)),
            authorization_schemes=[Model(type="BotServiceRbac")]))
        context.project.agents.get.side_effect = None
        context.project.agents.get.return_value = endpoint
        config_publish = config["publish"]
        persisted = Model(
            app_registration_client_id=BLUEPRINT_CLIENT, app_publish_scope=config_publish["scope"],
            agent_display_name=config_publish["display_name"], title_id="title", teams_app_id="teams",
            **{k: v for k, v in config_publish.items() if k not in ("scope", "display_name")})
        context.project.agents.get_microsoft365_publish_defaults = AsyncMock(side_effect=[
            Model(app_version=None, title_id=None), persisted])
        context.project.agents.publish_to_microsoft365 = AsyncMock(
            return_value=Model(title_id="title", teams_app_id="teams"))
        with patch.object(deploy, "consent", AsyncMock(return_value={
                "status": "delegated_grants_confirmed", "ready": False})) as consent:
            result = await deploy.publish(value, context)
        consent.assert_awaited_once()
        kwargs = context.project.agents.publish_to_microsoft365.call_args.kwargs
        self.assertEqual(kwargs["publish_scope"], "Personal")
        self.assertFalse(kwargs["can_respond_without_mention"])
        self.assertEqual(len(kwargs["optional_permission_scopes"]), 1)
        scope = kwargs["optional_permission_scopes"][0]
        self.assertEqual(scope.resource_app_id, RESOURCE_APP)
        self.assertEqual(scope.scopes, ["WorkIQAgent.Ask"])
        self.assertEqual(result["status"], "publication_metadata_confirmed")
        self.assertFalse(result["ready"])

    async def test_configure_missing_runtime_role_stops_before_monitoring_connection_or_endpoint_write(self):
        env, config, agent = inputs()
        config["recovery"]["version"] = "1"
        value = deploy.plan(env, config, agent)
        context = state(value)
        context.project.agents.get_version.return_value = version(value)
        context.monitor = Model(components=Model(get=AsyncMock()))
        context.management = Model(project_connections=Model(create=AsyncMock()))
        async def empty(*args, **kwargs):
            if False:
                yield
        context.rbac.role_assignments.list_for_scope.side_effect = empty
        with self.assertRaisesRegex(ProvisioningError, "runtime_rbac_missing"):
            await deploy.configure(env, value, context)
        context.monitor.components.get.assert_not_awaited()
        context.management.project_connections.create.assert_not_awaited()
        context.project.agents.update_details.assert_not_awaited()

    async def test_create_readback_before_rbac_wait_and_real_typed_payload(self):
        env, config, agent = inputs()
        value = deploy.plan(env, config, agent)
        context = state(value)
        result = await deploy.create(value, context)
        self.assertEqual(result["status"], "version_created")
        self.assertFalse(result["ready"])
        args, kwargs = context.project.agents.create_version.call_args
        self.assertEqual(args, ("program-coordinator",))
        definition = kwargs["definition"]
        self.assertEqual(definition.container_configuration.image,
                         config["images"]["output_image"].split(":")[0] + "@" + config["image_digest"])
        self.assertEqual(definition.protocol_versions[0].protocol, "activity")
        self.assertEqual(definition.protocol_versions[0].version, "2.0.0")
        self.assertEqual(kwargs["digital_worker_type"], "m365")
        self.assertEqual(definition.environment_variables["AUTOPILOT_HOST_CONFIG_JSON"],
                         value["runtime"]["AUTOPILOT_HOST_CONFIG_JSON"])
        context.project.agents.get_version.assert_awaited_once()

    async def test_create_unknown_write_never_retried_or_read_back_as_success(self):
        env, config, agent = inputs()
        value = deploy.plan(env, config, agent)
        context = state(value)
        context.project.agents.create_version.side_effect = TimeoutError()
        with self.assertRaisesRegex(ProvisioningError, "write_outcome_unknown"):
            await deploy.create(value, context)
        context.project.agents.create_version.assert_awaited_once()
        context.project.agents.get_version.assert_not_awaited()

    async def test_source_readback_checks_actual_definition_not_only_echoed_metadata(self):
        env, config, agent = inputs()
        config["recovery"]["version"] = "1"
        value = deploy.plan(env, config, agent)
        context = state(value)
        resource = version(value)
        resource.definition.container_configuration.image = "wrong.azurecr.io/agent:latest"
        context.project.agents.get_version.return_value = resource
        with self.assertRaisesRegex(ProvisioningError, "definition_readback_mismatch"):
            await deploy.version_readback(value, context)

    async def test_roles_target_actual_instance_object_not_client_or_project_mi(self):
        env, config, agent = inputs()
        value = deploy.plan(env, config, agent)
        mapping = deploy.identity_mapping(version(value))
        self.assertEqual(mapping["runtime_principal_id"], RUNTIME_OBJECT)
        requirements = deploy.required_roles(env, value, mapping)
        self.assertEqual({p for _, p, _ in requirements}, {RUNTIME_OBJECT})
        self.assertIn((env["searchServiceId"] + "/indexes/autopilot-continuations",
                       RUNTIME_OBJECT, deploy.ROLES["state"]), requirements)
        context = state(value)
        async def wrong(*args, **kwargs):
            yield Model(principal_id=RUNTIME_CLIENT, scope=args[0],
                        role_definition_id="/roles/" + deploy.ROLES["foundry"])
        context.rbac.role_assignments.list_for_scope.side_effect = wrong
        with self.assertRaisesRegex(ProvisioningError, "runtime_rbac_missing"):
            await deploy.verify_rbac(env, value, mapping, context)

    async def test_admission_precedes_any_sdk_or_credentials_for_all_apply(self):
        env, config, agent = inputs()
        config["recovery"] = {"version": "1", "session_id": "stable-session"}
        config["publish"]["developer_name"] = "Deployment operator"
        for key in ("developer_website_url", "privacy_url", "terms_of_use_url"):
            config["publish"][key] = "https://enterprise.example/policy"
        value = deploy.plan(env, config, agent)
        with patch("scripts.deployment_sdk.require_admission",
                   side_effect=ProvisioningError("sdk_acquisition_unverified")), \
                patch("scripts.deploy_application.require_admission",
                      side_effect=ProvisioningError("sdk_acquisition_unverified")), \
                patch("builtins.__import__", wraps=__import__) as imports:
            for stage in ("build", "create", "identity", "configure", "publish", "start", "stop"):
                with self.assertRaisesRegex(ProvisioningError, "sdk_acquisition_unverified"):
                    await deploy.execute(env, value, stage)
        self.assertFalse(any(c.args[0].startswith(("azure", "msgraph"))
                             for c in imports.call_args_list))

    async def test_readonly_consent_requires_exact_resource_scope_and_bound_user(self):
        env, config, agent = inputs()
        config["work_iq"], config["work_iq_resource_app_id"] = True, RESOURCE_APP
        value = deploy.plan(env, config, agent)
        context = state(value)
        query = Mock(side_effect=lambda **kw: Model(**kw))
        context.hosted_sdk.ServicePrincipalsRequestBuilder = Model(
            ServicePrincipalsRequestBuilderGetQueryParameters=query)
        context.hosted_sdk.Oauth2PermissionGrantsRequestBuilder = Model(
            Oauth2PermissionGrantsRequestBuilderGetQueryParameters=query)
        context.hosted_sdk.RequestConfiguration = Mock(side_effect=lambda **kw: Model(**kw))
        resource = Model(id=RESOURCE_OBJECT, app_id=RESOURCE_APP,
                         service_principal_names=["api://workiq.svc.cloud.microsoft"],
                         oauth2_permission_scopes=[Model(value="WorkIQAgent.Ask", is_enabled=True)])
        graph = Model(
            service_principals=Model(get=AsyncMock(return_value=Model(
                value=[resource], odata_next_link=None))),
            oauth2_permission_grants=Model(get=AsyncMock(return_value=Model(
                value=[], odata_next_link=None))))
        mapping = deploy.identity_mapping(version(value))
        with self.assertRaisesRegex(ProvisioningError, "delegated_consent_missing"):
            await deploy._consent(value, mapping, context, graph)
        grant = Model(client_id=BLUEPRINT_OBJECT, resource_id=RESOURCE_OBJECT,
                      scope="WorkIQAgent.Ask", consent_type="Principal", principal_id=RUNTIME_OBJECT)
        graph.oauth2_permission_grants.get.return_value.value = [grant]
        with self.assertRaisesRegex(ProvisioningError, "delegated_consent_missing"):
            await deploy._consent(value, mapping, context, graph)
        grant.principal_id = config["bindings"][0]["object_id"]
        result = await deploy._consent(value, mapping, context, graph)
        self.assertEqual(result["status"], "delegated_grants_confirmed")
        self.assertFalse(result["ready"])
        self.assertEqual(query.call_args.kwargs["filter"], f"clientId eq '{BLUEPRINT_OBJECT}'")


class ReadAccessInfrastructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = Path.home() / ".azure/bin/bicep"
        if not compiler.is_file():
            raise unittest.SkipTest("Existing Bicep compiler unavailable; no install/restore")
        result = subprocess.run([str(compiler), "build", str(ROOT / "infra/azd.bicep"),
                                 "--no-restore", "--stdout"], capture_output=True, text=True,
                                cwd=ROOT, timeout=120)
        if result.returncode or result.stderr:
            raise AssertionError(result.stderr)
        cls.azd = json.loads(result.stdout)

    @staticmethod
    def resources(template):
        value = template["resources"]
        return list(value.values()) if isinstance(value, dict) else value

    def test_actual_parameter_chain_and_scoped_read_assignment_matches_emitted_requirement(self):
        foundation = next(row for row in self.resources(self.azd)
                          if row["name"] == "autopilot-foundation")
        self.assertEqual(foundation["properties"]["parameters"]["readIndexNamesJson"],
                         {"value": "[parameters('readIndexNamesJson')]"})
        main = foundation["properties"]["template"]
        self.assertEqual(main["variables"]["readIndexNames"],
                         "[array(json(parameters('readIndexNamesJson')))]")
        hosted = next(row for row in self.resources(main)
                      if row["name"] == "actual-hosted-runtime-access")
        self.assertEqual(hosted["properties"]["parameters"]["readIndexNames"],
                         {"value": "[variables('readIndexNames')]"})
        self.assertEqual(hosted["condition"], "[not(empty(parameters('hostedRuntimePrincipalId')))]")
        readers = next(row for row in self.resources(hosted["properties"]["template"])
                       if row.get("copy", {}).get("name") == "readIndexes")
        params = readers["properties"]["parameters"]
        self.assertEqual(params["principalId"], {"value": "[parameters('hostedRuntimePrincipalId')]"})
        self.assertEqual(params["principalType"], {"value": "ServicePrincipal"})
        self.assertEqual(params["roleName"], {"value": "Search Index Data Reader"})
        self.assertEqual(params["indexName"], {"value": "[parameters('readIndexNames')[copyIndex()]]"})
        self.assertEqual(readers["copy"]["count"], "[length(parameters('readIndexNames'))]")
        assignment_template = readers["properties"]["template"]
        assignments = self.resources(assignment_template)
        self.assertEqual(len(assignments), 1)
        assignment = assignments[0]
        self.assertEqual(assignment["type"], "Microsoft.Authorization/roleAssignments")
        self.assertEqual(assignment["scope"], "[variables('indexScope')]")
        self.assertEqual(assignment_template["variables"]["indexScope"],
                         "[format('Microsoft.Search/searchServices/{0}/indexes/{1}', "
                         "parameters('searchServiceName'), parameters('indexName'))]")
        self.assertEqual(assignment_template["variables"]["roleId"],
                         "[subscriptionResourceId('Microsoft.Authorization/roleDefinitions', "
                         "if(equals(parameters('roleName'), 'Search Index Data Reader'), "
                         "'1407120a-92aa-4202-b7e9-c0e197c71c8f', "
                         "'8ebe5a00-799e-43f5-93ac-243d3dce84a7'))]")
        self.assertEqual(assignment["properties"]["principalId"], "[parameters('principalId')]")
        self.assertEqual(assignment["name"],
                         "[guid(variables('indexId'), parameters('principalId'), variables('roleId'))]")
        env, config, agent = inputs(False)
        value = deploy.plan(env, config, agent)
        for read in value["required_read_access"]:
            self.assertIn(read["role_definition_id"], assignment_template["variables"]["roleId"])
            self.assertEqual(read["role"], params["roleName"]["value"])
        parameter_file = json.loads((ROOT / "infra/azd.parameters.json").read_text())["parameters"]
        for parameter, variable in (
                ("readIndexNamesJson", "AUTOPILOT_READ_INDEX_NAMES_JSON"),
                ("hostedRuntimePrincipalId", "HOSTED_RUNTIME_PRINCIPAL_ID"),
                ("hostedAuthVaultName", "HOSTED_AUTH_VAULT_NAME")):
            self.assertEqual(parameter_file[parameter], {"value": "${" + variable + "}"})
            self.assertEqual(self.azd["outputs"][variable]["value"],
                             "[reference('foundation').outputs." + variable + ".value]")

    def test_local_reads_are_scoped_to_explicit_local_principal_and_continuation_default_is_preserved(self):
        main = next(row for row in self.resources(self.azd)
                    if row["name"] == "autopilot-foundation")["properties"]["template"]
        reader = next(row for row in self.resources(main)
                      if row.get("copy", {}).get("name") == "localReadIndexes")
        self.assertEqual(reader["condition"], "[not(empty(parameters('localPrincipalId')))]")
        params = reader["properties"]["parameters"]
        self.assertEqual(params["principalId"], {"value": "[parameters('localPrincipalId')]"})
        self.assertEqual(params["roleName"], {"value": "Search Index Data Reader"})
        self.assertEqual(reader["properties"]["template"]["parameters"]["roleName"]["defaultValue"],
                         "Search Index Data Contributor")
        schema = next(row for row in self.resources(main) if row["name"] == "local-read-schema")
        self.assertEqual(schema["properties"]["parameters"]["roleName"], {"value": "Reader"})


if __name__ == "__main__":
    unittest.main()
