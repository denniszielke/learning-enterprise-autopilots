"""Offline checks against actual compiled modules; never download a compiler."""

import json
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import unittest

from scripts.provision_memory import DEFAULT_DEFINITION, validate_definition


ROOT = Path(__file__).resolve().parents[1]


def resources(template):
    value = template["resources"]
    return list(value.values()) if isinstance(value, dict) else value


def leaf_resources(template):
    for resource in resources(template):
        nested = resource.get("properties", {}).get("template")
        if nested is not None:
            yield from leaf_resources(nested)
        else:
            yield resource


class InfrastructureInputsTests(unittest.TestCase):
    def test_sample_parameters_and_memory_definition_are_consistent(self):
        document = json.loads((ROOT / "infra/main.parameters.json").read_text())
        self.assertEqual(document["contentVersion"], "1.0.0.0")
        params = {key: value["value"] for key, value in document["parameters"].items()}
        store = validate_definition(json.loads(DEFAULT_DEFINITION.read_text()))
        self.assertEqual(params["memoryStoreName"], store["name"])
        self.assertEqual(params["localPrincipalId"], "")
        self.assertGreater(params["chatModel"]["capacity"], 0)
        self.assertGreater(params["embeddingModel"]["capacity"], 0)


class CompiledInfrastructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = shutil.which("bicep")
        cached = Path.home() / ".azure/bin/bicep"
        if compiler is None and cached.is_file():
            compiler = str(cached)
        if compiler is None:
            raise unittest.SkipTest("Bicep compiler unavailable; no downloads permitted")
        result = subprocess.run(
            [compiler, "build", str(ROOT / "infra/main.bicep"), "--no-restore", "--stdout"],
            capture_output=True, text=True, cwd=ROOT, timeout=120,
        )
        if result.returncode or result.stderr.strip():
            raise AssertionError("Bicep compile/type validation failed:\n" + result.stderr)
        cls.template = json.loads(result.stdout)
        cls.modules = {r["name"]: r for r in resources(cls.template)}

    def module(self, name):
        return self.modules[name]["properties"]["template"]

    def resource(self, module, resource_type):
        matched = [r for r in resources(self.module(module)) if r["type"] == resource_type]
        self.assertEqual(len(matched), 1, f"{module}: {resource_type}")
        return matched[0]

    def test_discovered_hosted_emitter_gets_scoped_runtime_not_setup_or_query_roles(self):
        hosted = self.modules["actual-hosted-runtime-access"]
        self.assertEqual(hosted["condition"],
                         "[not(empty(parameters('hostedRuntimePrincipalId')))]")
        params = hosted["properties"]["parameters"]
        self.assertEqual(params["hostedRuntimePrincipalId"]["value"],
                         "[parameters('hostedRuntimePrincipalId')]")
        template = self.module("actual-hosted-runtime-access")
        assignments = [r for r in leaf_resources(template)
                       if r["type"] == "Microsoft.Authorization/roleAssignments"]
        # Includes the nested continuation setup template even though that
        # module's condition is false by default, plus opt-in vault Reader.
        self.assertEqual(len(assignments), 7)
        serialized = json.dumps(assignments)
        self.assertIn("3913510d-42f4-4e42-8a64-420c390055eb",
                      json.dumps(template))
        self.assertNotIn("73c42c96-874c-492b-b04d-ab87d138a893", serialized)
        self.assertNotIn("dbc9c667-e97f-4491-aee6-90b9cf960190", serialized)
        self.assertNotIn("b24988ac-6180-42a0-ab88-20f7382dd24c", json.dumps(template))
        for assignment in assignments:
            self.assertIn("scope", assignment)
            self.assertEqual(assignment["properties"]["principalId"],
                             "[parameters('principalId')]")
        setup = self.modules["deployment-project-setup-access"]
        self.assertEqual(setup["condition"],
                         "[not(empty(parameters('deploymentSetupPrincipalId')))]")

    def test_composition_binds_both_model_configs_to_real_deployments(self):
        for module, parameter, deployment in (
                ("memory-chat-deployment", "chatModel", "memory-chat"),
                ("memory-embedding-deployment", "embeddingModel", "memory-embedding")):
            with self.subTest(module=module):
                passed = self.modules[module]["properties"]["parameters"]
                self.assertEqual(passed["deploymentName"]["value"], deployment)
                for child, parent in (("modelName", "name"), ("modelVersion", "version"),
                                      ("skuName", "sku"), ("capacity", "capacity")):
                    self.assertEqual(passed[child]["value"],
                                     f"[parameters('{parameter}').{parent}]")
                resource = self.resource(module, "Microsoft.CognitiveServices/accounts/deployments")
                self.assertEqual(resource["properties"]["model"], {
                    "format": "OpenAI", "name": "[parameters('modelName')]",
                    "version": "[parameters('modelVersion')]",
                })
                self.assertEqual(resource["properties"]["versionUpgradeOption"], "NoAutoUpgrade")
                self.assertEqual(resource["sku"]["capacity"], "[parameters('capacity')]")
        chat = next(key for key, r in self.template["resources"].items()
                    if r["name"] == "memory-chat-deployment")
        self.assertIn(chat, self.modules["memory-embedding-deployment"]["dependsOn"])
        store = json.loads(DEFAULT_DEFINITION.read_text())
        self.assertEqual(store["definition"]["chat_model"], "memory-chat")
        self.assertEqual(store["definition"]["embedding_model"], "memory-embedding")

    def test_auth_and_search_read_grant_survive_without_arm_connections(self):
        account = self.resource("foundry-account", "Microsoft.CognitiveServices/accounts")
        search = self.resource("shared-knowledge-search", "Microsoft.Search/searchServices")
        self.assertIs(account["properties"]["allowProjectManagement"], True)
        self.assertIs(account["properties"]["disableLocalAuth"], True)
        self.assertIs(search["properties"]["disableLocalAuth"], True)
        self.assertNotIn("authOptions", search["properties"])
        self.assertEqual(account["properties"]["publicNetworkAccess"], "Enabled")
        self.assertEqual(search["properties"]["publicNetworkAccess"], "Enabled")
        reader = self.modules["project-search-read-access"]["properties"]["parameters"]
        self.assertIn("search", reader["searchServiceName"]["value"])
        self.assertIn("project", reader["projectPrincipalId"]["value"])
        self.assertEqual(self.template["outputs"]["AZURE_AI_SEARCH_CONNECTION_NAME"]["value"],
                         "shared-knowledge-search")
        self.assertIn("/connections/shared-knowledge-search",
                      self.template["outputs"]["AZURE_AI_SEARCH_CONNECTION_ID"]["value"])

    def test_assignments_bind_identity_scope_and_role_into_deterministic_name(self):
        for module, resource_type, principal, role in (
                ("project-memory-model-access", "Microsoft.CognitiveServices/accounts",
                 "projectPrincipalId", "foundryUserRoleId"),
                ("runtime-memory-access", "Microsoft.CognitiveServices/accounts/projects",
                 "principalId", "foundryUserRoleId"),
                ("local-memory-access", "Microsoft.CognitiveServices/accounts/projects",
                 "principalId", "foundryUserRoleId"),
                ("project-search-read-access", "Microsoft.Search/searchServices",
                 "projectPrincipalId", "searchReaderRoleId"),
                ("project-registry-pull-access", "Microsoft.ContainerRegistry/registries",
                 "principalId", "registryRoleId"),
                ("registry-publisher-access", "Microsoft.ContainerRegistry/registries",
                 "principalId", "registryRoleId")):
            with self.subTest(module=module):
                assignment = self.resource(module, "Microsoft.Authorization/roleAssignments")
                scope = assignment["scope"]
                self.assertTrue(scope.startswith(f"[resourceId('{resource_type}',"), scope)
                self.assertEqual(
                    assignment["name"],
                    f"[guid({scope[1:-1]}, parameters('{principal}'), variables('{role}'))]",
                )
                self.assertEqual(assignment["properties"]["principalId"],
                                 f"[parameters('{principal}')]")
                self.assertEqual(assignment["properties"]["roleDefinitionId"],
                                 f"[variables('{role}')]")
                self.assertIn("principalType", assignment["properties"])
        runtime = self.modules["runtime-memory-access"]["properties"]["parameters"]
        self.assertIn("identity", runtime["principalId"]["value"])
        self.assertEqual(runtime["principalType"]["value"], "ServicePrincipal")
        for name in ("project-memory-model-access", "project-search-read-access"):
            params = self.modules[name]["properties"]["parameters"]
            self.assertIn("project", params["projectPrincipalId"]["value"])
        local = self.modules["local-memory-access"]
        self.assertEqual(local["condition"], "[not(empty(parameters('localPrincipalId')))]")
        self.assertEqual(self.template["parameters"]["localPrincipalId"]["defaultValue"], "")

    def test_registry_is_composed_with_keyless_project_pull_and_opt_in_publish(self):
        registry = self.resource("container-registry", "Microsoft.ContainerRegistry/registries")
        self.assertEqual(registry["name"], "[parameters('name')]")
        self.assertEqual(registry["sku"]["name"], "[parameters('skuName')]")
        self.assertIs(registry["properties"]["adminUserEnabled"], False)
        self.assertIs(registry["properties"]["anonymousPullEnabled"], False)
        self.assertEqual(registry["properties"]["roleAssignmentMode"], "LegacyRegistryPermissions")
        self.assertEqual(registry["properties"]["publicNetworkAccess"], "Enabled")
        registry_params = self.modules["container-registry"]["properties"]["parameters"]
        self.assertEqual(registry_params["name"]["value"], "[parameters('containerRegistryName')]")
        self.assertEqual(registry_params["skuName"]["value"], "[parameters('containerRegistrySku')]")
        pull = self.modules["project-registry-pull-access"]["properties"]["parameters"]
        self.assertEqual(pull["roleName"]["value"], "AcrPull")
        self.assertEqual(pull["principalType"]["value"], "ServicePrincipal")
        self.assertIn("project", pull["principalId"]["value"])
        publisher = self.modules["registry-publisher-access"]
        self.assertEqual(publisher["condition"],
                         "[not(empty(parameters('registryPublisherPrincipalId')))]")
        self.assertEqual(self.template["parameters"]["registryPublisherPrincipalId"]["defaultValue"], "")
        publish = publisher["properties"]["parameters"]
        self.assertEqual(publish["principalId"]["value"], "[parameters('registryPublisherPrincipalId')]")
        self.assertEqual(publish["principalType"]["value"], "[parameters('registryPublisherPrincipalType')]")
        self.assertEqual(publish["roleName"]["value"], "AcrPush")
        for name in ("AZURE_CONTAINER_REGISTRY_NAME", "AZURE_CONTAINER_REGISTRY_ENDPOINT",
                     "AZURE_CONTAINER_REGISTRY_RESOURCE_ID"):
            self.assertIn("registry", self.template["outputs"][name]["value"])
        self.assertEqual(self.template["outputs"]["AZURE_CONTAINER_REGISTRY_CONNECTION_NAME"]["value"],
                         "acr-connection")
        self.assertIn("/connections/acr-connection",
                      self.template["outputs"]["AZURE_CONTAINER_REGISTRY_CONNECTION_ID"]["value"])

    def test_monitoring_is_connected_without_claiming_exporter_or_host(self):
        insights = self.resource("application-insights", "Microsoft.Insights/components")
        workspace = self.resource("log-analytics", "Microsoft.OperationalInsights/workspaces")
        self.assertEqual(insights["properties"]["WorkspaceResourceId"], "[parameters('workspaceId')]")
        self.assertIs(insights["properties"]["DisableLocalAuth"], True)
        self.assertIs(workspace["properties"]["features"]["disableLocalAuth"], True)
        params = self.modules["application-insights"]["properties"]["parameters"]
        self.assertIn("workspace", params["workspaceId"]["value"])
        all_types = {r["type"] for r in leaf_resources(self.template)}
        self.assertEqual(all_types, {
            "Microsoft.CognitiveServices/accounts",
            "Microsoft.CognitiveServices/accounts/projects",
            "Microsoft.CognitiveServices/accounts/deployments",
            "Microsoft.Search/searchServices",
            "Microsoft.ManagedIdentity/userAssignedIdentities",
            "Microsoft.ContainerRegistry/registries",
            "Microsoft.Authorization/roleAssignments",
            "Microsoft.OperationalInsights/workspaces",
            "Microsoft.Insights/components",
        })
        outputs = self.template["outputs"]
        self.assertIn("project", outputs["FOUNDRY_PROJECT_ENDPOINT"]["value"])
        self.assertEqual(outputs["FOUNDRY_MEMORY_STORE_NAME"]["value"],
                         "[parameters('memoryStoreName')]")
        self.assertNotIn("FOUNDRY_ACCESS_TOKEN", outputs)
        self.assertNotIn("APPLICATIONINSIGHTS_CONNECTION_STRING", outputs)

    def test_continuation_rbac_is_opt_in_index_content_and_separate_schema_read(self):
        access = self.modules["continuation-access"]
        passed = access["properties"]["parameters"]
        self.assertIn("search", passed["searchServiceName"]["value"])
        nested = access["properties"]["template"]
        grants = {r["name"]: r for r in resources(nested)}
        for name, principal in (
                ("continuation-content-access", "continuationPrincipalId"),
                ("continuation-schema-read-access", "continuationPrincipalId"),
                ("continuation-index-setup-access", "continuationSetupPrincipalId")):
            grant = grants[name]
            self.assertEqual(grant["condition"], f"[not(empty(parameters('{principal}')))]")
            self.assertEqual(nested["parameters"][principal]["defaultValue"], "")
            self.assertEqual(self.template["parameters"][principal]["defaultValue"], "")
            self.assertEqual(passed[principal]["value"], f"[parameters('{principal}')]")
            self.assertEqual(grant["properties"]["parameters"]["principalId"]["value"],
                             f"[parameters('{principal}')]")
            self.assertEqual(len(resources(grant["properties"]["template"])), 1)
        content = grants["continuation-content-access"]["properties"]["template"]
        assignment = resources(content)[0]
        self.assertEqual(assignment["type"], "Microsoft.Authorization/roleAssignments")
        self.assertEqual(assignment["scope"], "[variables('indexScope')]")
        self.assertEqual(content["variables"]["indexScope"],
                         "[format('Microsoft.Search/searchServices/{0}/indexes/{1}', "
                         "parameters('searchServiceName'), parameters('indexName'))]")
        self.assertIn("resourceId('Microsoft.Search/searchServices'", content["variables"]["indexId"])
        self.assertIn("/indexes/{1}", content["variables"]["indexId"])
        self.assertEqual(assignment["name"],
                         "[guid(variables('indexId'), parameters('principalId'), variables('roleId'))]")
        self.assertIn("8ebe5a00-799e-43f5-93ac-243d3dce84a7", content["variables"]["roleId"])
        for name, role in (("continuation-schema-read-access", "Reader"),
                           ("continuation-index-setup-access", "Search Service Contributor")):
            props = grants[name]["properties"]
            self.assertEqual(props["parameters"]["roleName"]["value"], role)
            assignment = resources(props["template"])[0]
            self.assertEqual(assignment["scope"],
                             "[resourceId('Microsoft.Search/searchServices', parameters('searchServiceName'))]")
            self.assertIn("acdd72a7-3385-48ef-bd42-f606fba81ae7",
                          props["template"]["variables"]["roleId"])
            self.assertIn("7ca78c08-252a-4471-8644-bb5ff32d4ba0",
                          props["template"]["variables"]["roleId"])
        self.assertEqual(nested["outputs"]["AUTOPILOT_STATE_INDEX"]["value"],
                         "[parameters('continuationIndexName')]")

    def test_continuation_scope_guard_rejects_service_wide_content_mutation(self):
        original = self.modules
        self.modules = deepcopy(original)
        nested = self.modules["continuation-access"]["properties"]["template"]
        grant = next(r for r in resources(nested) if r["name"] == "continuation-content-access")
        template = grant["properties"]["template"]
        resources(template)[0]["scope"] = (
            "[resourceId('Microsoft.Search/searchServices', parameters('searchServiceName'))]")
        try:
            with self.assertRaises(AssertionError):
                self.test_continuation_rbac_is_opt_in_index_content_and_separate_schema_read()
        finally:
            self.modules = original
        self.test_continuation_rbac_is_opt_in_index_content_and_separate_schema_read()

    def test_azd_entry_provisions_rg_and_forwards_actual_foundation_outputs(self):
        compiler = shutil.which("bicep") or str(Path.home() / ".azure/bin/bicep")
        result = subprocess.run(
            [compiler, "build", str(ROOT / "infra/azd.bicep"), "--no-restore", "--stdout"],
            capture_output=True, text=True, cwd=ROOT, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr.strip(), "")
        template = json.loads(result.stdout)
        emitted = resources(template)
        group = next(r for r in emitted if r["type"] == "Microsoft.Resources/resourceGroups")
        self.assertEqual(group["name"], "[parameters('resourceGroupName')]")
        foundation = next(r for r in emitted if r["name"] == "autopilot-foundation")
        self.assertEqual(foundation["properties"]["template"]["outputs"], self.template["outputs"])
        nested = resources(foundation["properties"]["template"])
        self.assertEqual(len(nested), len(self.modules))
        for deployment in nested:
            self.assertNotIn(
                "Microsoft.CognitiveServices/accounts/projects/connections",
                {r["type"] for r in leaf_resources(deployment["properties"]["template"])},
            )
        for key in ("FOUNDRY_PROJECT_ENDPOINT", "AZURE_CONTAINER_REGISTRY_RESOURCE_ID",
                    "foundryProjectId", "searchServiceId"):
            self.assertIn("foundation", template["outputs"][key]["value"])


if __name__ == "__main__":
    unittest.main()
