"""Real compiled composition and offline refusal contracts, not installed SDK proof."""

from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from scripts.configure_project import configure, main as configure_main
from scripts.deployment_auth import ProvisioningError
from scripts.provision_knowledge import knowledge_plan, main, validate_config
from scripts.provision_memory import DEFAULT_DEFINITION
from test_provision_connections import CONFIG, HTTPFixture, environment
import test_infra


ROOT = Path(__file__).resolve().parents[1]
COMPILER = Path.home() / ".azure/bin/bicep"


def native_environment():
    return {**environment(), "KNOWLEDGE_SEARCH_MODE": "native",
            "KNOWLEDGE_SEARCH_SKU": "serverless", "KNOWLEDGE_SEARCH_LOCATION": "westcentralus",
            "KNOWLEDGE_RETRIEVAL_PLAN": "standard",
            "KNOWLEDGE_SEARCH_ARM_API_VERSION": "2026-09-01-preview",
            "KNOWLEDGE_SEARCH_DATA_API_VERSION": "2026-11-01-preview"}


def topic_config(*, schemas=False):
    config = {"mode": "topic", "content_index": "project-content", "topic_index": "project-topics",
              "vector_field": "embedding", "content_field": "content",
              "knowledge_source": "project-topic-source", "knowledge_base": "project-topic-base",
              "min_diversity_pool_size": 1000}
    if schemas:
        # Schema fixture only: no populated topic data or SDK compatibility is asserted.
        config["index_definitions"] = {
            "content": {
                "name": "project-content",
                "fields": [
                    {"name": "content", "type": "Edm.String", "retrievable": True},
                    {"name": "embedding", "type": "Collection(Edm.Single)", "searchable": True,
                     "dimensions": 1536, "topicGraphProfile": "prepared-topics",
                     "vectorSearchProfile": "content-vector"}],
                "vectorSearch": {
                    "topicGraphProfiles": [{"name": "prepared-topics", "indexName": "project-topics"}],
                    "profiles": [{"name": "content-vector", "vectorizer": "foundry-embedding"}],
                    "vectorizers": [{"name": "foundry-embedding", "kind": "azureOpenAI",
                                     "azureOpenAIParameters": {
                                         "resourceUri": "https://demo-foundry.openai.azure.com",
                                         "deploymentId": "memory-embedding",
                                         "modelName": "text-embedding-3-small"}}]}},
            "topic": {"name": "project-topics", "fields": [{"name": "id", "type": "Edm.String"}]}}
    return config


class KnowledgePlanningTests(unittest.TestCase):
    def test_default_disables_graph_without_outputs_auth_or_sdk(self):
        config = json.loads((ROOT / "config/knowledge.json").read_text())
        plan = knowledge_plan(config, {})
        self.assertEqual(plan["mode"], "disabled")
        self.assertEqual(plan["operations"], [])
        self.assertFalse(plan["applied"])
        result = configure(environment(), CONFIG, json.loads(DEFAULT_DEFINITION.read_text()))
        self.assertEqual(result["knowledge"], plan)
        self.assertEqual(result["status"], "planned")

    def test_topic_plan_links_actual_fields_source_and_base_not_generic_edges(self):
        config = topic_config(schemas=True)
        plan = knowledge_plan(config, native_environment())
        self.assertEqual([op["method"] for op in plan["operations"]], [
            "get_index", "create_or_update_knowledge_source", "get_knowledge_source",
            "create_or_update_knowledge_base", "get_knowledge_base"])
        source = plan["operations"][1]["definition"]
        params = source["searchIndexParameters"]
        self.assertEqual(params["searchIndexName"], config["content_index"])
        self.assertEqual(params["searchFields"], [{"name": config["vector_field"]}])
        self.assertEqual(params["sourceDataFields"], [{"name": config["content_field"]}])
        self.assertEqual(params["topicGraph"], {"kind": "balanced", "minDiversityPoolSize": 1000})
        self.assertEqual(plan["operations"][3]["definition"]["knowledgeSources"],
                         [{"name": source["name"]}])
        self.assertTrue(plan["index_schemas_validated"])
        self.assertIn("populated_plugin_topic_index_unverified", plan["blockers"])
        self.assertFalse(plan["sdk_verified"])
        self.assertFalse(plan["live_verified"])

    def test_broken_schema_profile_vectorizer_is_rejected_before_planning(self):
        for mutation in (
                lambda c: c["fields"][1].update(topicGraphProfile="missing"),
                lambda c: c["fields"][1].update(topicGraphProfile=[]),
                lambda c: c["fields"][1].update(searchable=False),
                lambda c: c["fields"][0].update(retrievable=False),
                lambda c: c["vectorSearch"]["topicGraphProfiles"][0].update(indexName="other"),
                lambda c: c["vectorSearch"]["profiles"][0].update(vectorizer="missing"),
                lambda c: c["vectorSearch"]["profiles"][0].update(vectorizer=[]),
                lambda c: c["vectorSearch"]["vectorizers"][0]["azureOpenAIParameters"].update(
                    apiKey="must-not-be-used"),
                lambda c: c["fields"].append(deepcopy(c["fields"][0]))):
            config = topic_config(schemas=True)
            mutation(config["index_definitions"]["content"])
            with self.assertRaisesRegex(ProvisioningError, "knowledge_topic_"):
                knowledge_plan(config, native_environment())
        for pool in (249, 10001, True, 1000.0):
            with self.assertRaisesRegex(ProvisioningError, "pool_invalid"):
                validate_config({**topic_config(), "min_diversity_pool_size": pool})

    def test_incompatible_or_missing_deployment_outputs_fail_closed(self):
        for key, value in (
                ("KNOWLEDGE_SEARCH_MODE", "disabled"), ("KNOWLEDGE_SEARCH_LOCATION", "swedencentral"),
                ("KNOWLEDGE_RETRIEVAL_PLAN", "free"), ("KNOWLEDGE_SEARCH_SKU", "free"),
                ("KNOWLEDGE_SEARCH_ARM_API_VERSION", "2025-05-01"),
                ("KNOWLEDGE_SEARCH_DATA_API_VERSION", "2025-09-01"),
                ("AZURE_AI_SEARCH_ENDPOINT", "https://evil.example/")):
            with self.subTest(key=key), self.assertRaises(ProvisioningError):
                knowledge_plan(topic_config(), {**native_environment(), key: value})
        with self.assertRaisesRegex(ProvisioningError, "output_mismatch"):
            knowledge_plan(topic_config(), environment())

    def test_snapshot_is_not_live_extraction_and_boolean_does_not_admit_sdk(self):
        plan = knowledge_plan({"mode": "snapshot", "ontology_preview_approved": False})
        self.assertIn("november_ontology_private_preview_required", plan["blockers"])
        plan = knowledge_plan({"mode": "snapshot", "ontology_preview_approved": True})
        self.assertNotIn("november_ontology_private_preview_required", plan["blockers"])
        self.assertIn("native_snapshot_ontology_sdk_contract_unverified", plan["blockers"])
        self.assertIn("authorized_snapshot_bundle_required", plan["blockers"])
        self.assertEqual(plan["operations"], [])
        entity = knowledge_plan({"mode": "live_entity"})
        self.assertIn("blob_source_exception_required", entity["blockers"])
        self.assertIn("not platform-only", entity["storage_classification"])
        with self.assertRaisesRegex(ProvisioningError, "config_invalid"):
            validate_config({"mode": "live_entity", "blob_source_exception_approved": True})

    def test_every_enabled_apply_refuses_before_tokens_connections_and_memory(self):
        for config, reason in (
                (topic_config(), "sdk_artifact_admission_blocked"),
                ({"mode": "snapshot", "ontology_preview_approved": True},
                 "sdk_artifact_admission_blocked"),
                ({"mode": "live_entity"}, "blob_source_exception_required")):
            fixture = HTTPFixture([])
            with patch("scripts.configure_project.acquire_token") as auth, \
                    patch("scripts.configure_project.provision_store") as memory, \
                    self.assertRaisesRegex(ProvisioningError, reason):
                configure(native_environment(), CONFIG, json.loads(DEFAULT_DEFINITION.read_text()),
                          apply=True, knowledge=config, token_provider=auth,
                          connection_transport=fixture, memory_transport=fixture)
            auth.assert_not_called()
            memory.assert_not_called()
            self.assertEqual(fixture.calls, [])

    def test_cli_paths_read_real_config_and_never_load_environment_files(self):
        output = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), redirect_stdout(output):
            self.assertEqual(main(["--validate-config"]), 0)
        self.assertEqual(json.loads(output.getvalue())["mode"], "disabled")
        output = io.StringIO()
        with patch.dict(os.environ, environment(), clear=True), redirect_stdout(output):
            self.assertEqual(configure_main([]), 0)
        self.assertEqual(json.loads(output.getvalue())["knowledge"]["mode"], "disabled")
        output = io.StringIO()
        with patch.dict(os.environ, native_environment(), clear=True), \
                patch("scripts.provision_knowledge.Path.read_text",
                      return_value=json.dumps(topic_config())), redirect_stdout(output):
            self.assertEqual(main(["--apply"]), 1)
        self.assertEqual(json.loads(output.getvalue())["reason"],
                         "knowledge_sdk_artifact_admission_blocked")
        output = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), \
                patch("scripts.provision_knowledge.Path.read_text", return_value="{bad"), \
                redirect_stdout(output):
            self.assertEqual(main([]), 1)
        self.assertEqual(json.loads(output.getvalue())["reason"], "knowledge_config_unreadable")


class KnowledgeCompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not COMPILER.is_file():
            raise unittest.SkipTest("Required existing compiler unavailable; never download")
        result = subprocess.run([str(COMPILER), "build", str(ROOT / "infra/azd.bicep"),
                                 "--no-restore", "--stdout"], capture_output=True, text=True,
                                timeout=120, cwd=ROOT)
        if result.returncode or result.stderr:
            raise AssertionError(result.stderr)
        cls.azd = json.loads(result.stdout)
        foundation = next(r for r in test_infra.resources(cls.azd)
                          if r["name"] == "autopilot-foundation")
        cls.foundation = foundation
        cls.template = foundation["properties"]["template"]
        cls.modules = {r["name"]: r for r in test_infra.resources(cls.template)}

    def test_exclusive_search_resources_keep_defaults_and_wire_preview(self):
        ordinary = self.modules["shared-knowledge-search"]
        native = self.modules["native-knowledge-search"]
        self.assertEqual(ordinary["condition"], "[equals(parameters('knowledgeSearch').mode, 'disabled')]")
        self.assertEqual(native["condition"], "[equals(parameters('knowledgeSearch').mode, 'native')]")
        old = test_infra.resources(ordinary["properties"]["template"])[0]
        graph = test_infra.resources(native["properties"]["template"])[0]
        self.assertEqual(old["apiVersion"], "2025-05-01")
        self.assertNotIn("knowledgeRetrieval", old["properties"])
        self.assertEqual(graph["apiVersion"], "2026-09-01-preview")
        self.assertEqual(graph["location"], "[parameters('config').location]")
        self.assertEqual(graph["sku"]["name"], "[parameters('config').sku]")
        self.assertEqual(graph["properties"]["knowledgeRetrieval"],
                         "[parameters('config').knowledgeRetrieval]")
        self.assertEqual(graph["identity"]["type"], "SystemAssigned")
        self.assertNotIn("partitionCount", graph["properties"])
        self.assertTrue(graph["properties"]["disableLocalAuth"])
        self.assertEqual(self.template["parameters"]["knowledgeSearch"]["defaultValue"],
                         {"mode": "disabled"})
        self.assertEqual(self.foundation["properties"]["parameters"]["knowledgeSearch"]["value"],
                         "[parameters('knowledgeSearch')]")
        self.assertEqual(self.template["parameters"]["searchSku"]["defaultValue"], "basic")
        self.assertFalse(any(r["type"].startswith("Microsoft.Storage/")
                             for r in test_infra.leaf_resources(self.template)))
        for output in ("KNOWLEDGE_SEARCH_MODE", "KNOWLEDGE_SEARCH_SKU",
                       "KNOWLEDGE_SEARCH_LOCATION", "KNOWLEDGE_RETRIEVAL_PLAN",
                       "KNOWLEDGE_SEARCH_ARM_API_VERSION", "KNOWLEDGE_SEARCH_DATA_API_VERSION"):
            self.assertIn("foundation", self.azd["outputs"][output]["value"])
        for name in ("main.parameters.json", "azd.parameters.json"):
            params = json.loads((ROOT / "infra" / name).read_text())["parameters"]
            self.assertEqual(params["knowledgeSearch"]["value"], {"mode": "disabled"})

    def test_model_and_setup_access_are_explicit_scoped_and_wait_for_search(self):
        module = self.modules["knowledge-search-model-access"]
        self.assertEqual(module["condition"],
                         "[if(equals(parameters('knowledgeSearch').mode, 'native'), "
                         "parameters('knowledgeSearch').modelAccess, false())]")
        params = module["properties"]["parameters"]
        self.assertIn("graphSearch", params["principalId"]["value"])
        template = module["properties"]["template"]
        assignment = test_infra.resources(template)[0]
        self.assertEqual(assignment["scope"],
                         "[resourceId('Microsoft.CognitiveServices/accounts', parameters('accountName'))]")
        self.assertEqual(assignment["name"],
                         "[guid(resourceId('Microsoft.CognitiveServices/accounts', "
                         "parameters('accountName')), parameters('principalId'), variables('roleId'))]")
        self.assertEqual(assignment["properties"]["principalType"], "ServicePrincipal")
        self.assertIn("5e0bd9bd-7b93-4f28-af87-19fc36ad61bd", template["variables"]["roleId"])
        setup = self.modules["knowledge-definition-setup-access"]
        self.assertIn("not(empty(parameters('knowledgeSetupPrincipalId')))", setup["condition"])
        self.assertEqual(setup["properties"]["parameters"]["roleName"]["value"],
                         "Search Service Contributor")
        for name in ("project-search-read-access", "continuation-access",
                     "knowledge-definition-setup-access"):
            self.assertIn("search", self.modules[name]["dependsOn"])
            self.assertIn("graphSearch", self.modules[name]["dependsOn"])

    def test_real_module_type_rejects_paid_region_sku_and_blob_bypass_mutations(self):
        good = {"mode": "native", "location": "westcentralus", "sku": "serverless",
                "knowledgeRetrieval": "standard", "paidPlanApproved": True, "modelAccess": False}
        cases = [(good, True)] + [
            ({**good, key: value}, False) for key, value in (
                ("location", "swedencentral"), ("sku", "free"),
                ("knowledgeRetrieval", "free"), ("paidPlanApproved", False),
                ("createSearchGraphIdentity", True))]
        path = ROOT / "tests/.knowledge-typecheck.bicep"
        self.assertFalse(path.exists(), "Do not overwrite a preexisting scratch file")
        try:
            for config, valid in cases:
                entries = "\n".join(f"      {key}: " +
                                    (str(value).lower() if type(value) is bool else f"'{value}'")
                                    for key, value in config.items())
                path.write_text("module graph '../infra/core/search/graph-service.bicep' = {\n"
                                "  name: 'test-graph'\n  params: {\n    name: 'test-search'\n"
                                "    config: {\n" + entries + "\n    }\n  }\n}\n")
                result = subprocess.run([str(COMPILER), "build", str(path),
                                         "--no-restore", "--stdout"], capture_output=True,
                                        text=True, cwd=ROOT, timeout=120)
                with self.subTest(config=config):
                    self.assertEqual(result.returncode == 0, valid, result.stderr)
                    if valid:
                        self.assertEqual(result.stderr, "")
                    else:
                        self.assertIn("Error BCP", result.stderr)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
