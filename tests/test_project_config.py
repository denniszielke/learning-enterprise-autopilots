"""Actual local/hosted project composition; no SDK compatibility or cloud claims."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts.configure_project import main as configure_main
from scripts.deploy_application import plan
from scripts.ingest_markdown import configured_scope
from scripts.project_config import compose, memory_definition, shared_index
from scripts.project_config import validate_rbac_environment
from scripts.deployment_auth import ProvisioningError
from scripts.provision_memory import DEFAULT_DEFINITION
from src.program_coordinator import app
from src.program_coordinator.foundry import AgentError
from src.program_coordinator.shared_documents import FIELDS
from test_hosted_deployment import inputs, TENANT
from test_knowledge import native_environment, topic_config

ROOT = Path(__file__).resolve().parents[1]


class ProjectConfigTests(unittest.TestCase):
    def test_untrusted_rbac_index_or_principal_inputs_fail_before_preflight_compiler(self):
        from scripts.deployment_preflight import validate_environment
        for value in ("{}", '["valid-index","valid-index"]', '["a/../../foreign"]',
                      '["valid-index/providers/Microsoft.Authorization"]', "null"):
            with patch("scripts.deployment_preflight.subprocess.run",
                       side_effect=AssertionError("compiler")), \
                    self.assertRaisesRegex(ProvisioningError, "read_index_names_invalid"):
                validate_environment({"AUTOPILOT_READ_INDEX_NAMES_JSON": value})
        with self.assertRaisesRegex(ProvisioningError, "rbac_principal_invalid"):
            validate_rbac_environment({"HOSTED_RUNTIME_PRINCIPAL_ID": "client-not-object"})
        validate_rbac_environment({"AUTOPILOT_READ_INDEX_NAMES_JSON": '["valid-index"]'})

    def test_shipped_deployment_composes_exact_scopes_endpoints_and_default(self):
        env, deployment, agent = inputs(False)
        value = plan(env, deployment, agent)
        runtime = value["runtime"]
        selected = json.loads(runtime["AUTOPILOT_AGENT_CONFIG_JSON"])
        self.assertTrue(selected["private_memory_read_default"])
        self.assertTrue(selected["read_sources"]["ontology"])
        for key in ("FOUNDRY_PROJECT_ENDPOINT", "FOUNDRY_MEMORY_STORE_NAME",
                    "AZURE_AI_SEARCH_ENDPOINT", "AUTOPILOT_STATE_INDEX"):
            self.assertEqual(runtime[key], env[key])
        self.assertEqual(runtime["ModelDeployment"], env["MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME"])
        self.assertEqual(selected["private_memory"]["endpoint_env"], "FOUNDRY_PROJECT_ENDPOINT")
        sources = selected["read_sources"]["instances"]
        atlas, secondary, boreal = (sources[key] for key in
                                   ("atlas-primary", "atlas-secondary", "boreal-primary"))
        self.assertEqual(atlas, secondary)
        self.assertNotEqual(atlas["shared"]["index"], boreal["shared"]["index"])
        self.assertEqual(atlas["tenant"], TENANT)
        self.assertEqual(atlas["program"], "atlas")
        self.assertEqual(atlas["shared"]["owner"], "owner-atlas")
        self.assertEqual(atlas["shared"]["corpora"], ["engineering"])
        self.assertEqual(atlas["shared"]["index"], shared_index(TENANT, "owner-atlas", "atlas"))
        self.assertIsNone(atlas["topic"])
        self.assertIsNone(atlas["entity"])
        self.assertEqual(value["source_readiness"], "source_configured_not_live_verified")
        self.assertEqual({row["reason"] for row in value["unavailable_sources"]}, {"knowledge_disabled"})
        self.assertNotIn("AUTOPILOT_AGENT_CONFIG", runtime)

    def test_new_default_preserves_explicit_false_and_validates_environment_authority(self):
        env, deployment, agent = inputs(False)
        agent.pop("private_memory_read_default")
        self.assertTrue(compose(env, agent)["agent"]["private_memory_read_default"])
        agent["private_memory_read_default"] = False
        self.assertFalse(compose(env, agent)["agent"]["private_memory_read_default"])
        for key, value in (("FOUNDRY_PROJECT_ENDPOINT", "https://wrong.services.ai.azure.com/api/projects/wrong"),
                           ("AZURE_AI_SEARCH_ENDPOINT", "https://foreign.search.windows.net")):
            with self.subTest(key=key), self.assertRaises(ProvisioningError):
                compose({**env, key: value}, agent, deployment["runtime_sources"])
        agent["private_memory"]["endpoint_env"] = "OTHER_ENDPOINT"
        with self.assertRaisesRegex(ProvisioningError, "memory_environment_mismatch"):
            compose(env, agent)

    def test_scope_and_grant_mismatch_rejects_without_credentials(self):
        env, deployment, agent = inputs(False)
        for mutate in (
            lambda e, s, a: e.pop("AZURE_TENANT_ID"),
            lambda e, s, a: s["instances"]["atlas-primary"].update(shared_owner="owner-boreal"),
            lambda e, s, a: s["instances"].pop("atlas-secondary"),
            lambda e, s, a: s["instances"]["atlas-primary"].update(corpora=[]),
            lambda e, s, a: a["scenario_grants"].remove("shared_knowledge_search"),
        ):
            e, sources, a = deepcopy(env), deepcopy(deployment["runtime_sources"]), deepcopy(agent)
            mutate(e, sources, a)
            with patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("SDK")), \
                    self.assertRaises((ProvisioningError, AgentError)):
                compose(e, a, sources)
        agent["read_sources"]["instances"] = {"atlas-primary": {
            "tenant": TENANT, "program": "foreign", "shared": None, "topic": None, "entity": None}}
        with self.assertRaisesRegex(ProvisioningError, "source_definition_mismatch"):
            compose(env, agent, deployment["runtime_sources"])

    def test_memory_definition_uses_real_outputs_not_example_model_names(self):
        env, _, _ = inputs(False)
        env.update(FOUNDRY_MEMORY_STORE_NAME="selected-store",
                   MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME="selected-chat",
                   MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME="selected-embedding")
        template = json.loads(DEFAULT_DEFINITION.read_text())
        payload = memory_definition(template, env)
        self.assertEqual(payload["name"], "selected-store")
        self.assertEqual(payload["definition"]["chat_model"], "selected-chat")
        self.assertEqual(payload["definition"]["embedding_model"], "selected-embedding")
        self.assertEqual(payload["definition"]["options"], template["definition"]["options"])
        self.assertNotEqual(payload["name"], template["name"])

    def test_real_cli_emits_local_environment_consumed_without_config_mount(self):
        with patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("SDK")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(configure_main(["--emit-runtime-env"]), 0)
        runtime = json.loads(output.getvalue())
        selected = json.loads(runtime["AUTOPILOT_AGENT_CONFIG_JSON"])
        self.assertTrue(selected["private_memory_read_default"])
        self.assertEqual(len(selected["read_sources"]["instances"]), 3)
        with patch.dict("os.environ", runtime, clear=True), \
                patch.object(app, "AgentSettings", wraps=app.AgentSettings) as settings, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(app.main(["--validate-config"]), 0)
        self.assertEqual(settings.call_args.args[0], selected)
        with patch("scripts.deployment_sdk.load_sdk", side_effect=AssertionError("SDK")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(configure_main([]), 0)
        report = json.loads(output.getvalue())
        self.assertNotIn("runtime", report)
        self.assertEqual(len(report["shared_indexes"]), 2)
        self.assertEqual({row["index"] for row in report["shared_indexes"]},
                         {scope["shared"]["index"] for scope in
                          selected["read_sources"]["instances"].values()})
        self.assertEqual(len(report["required_read_access"]), 2)

    def test_topic_requires_real_schema_and_field_mapping_no_fabricated_entity(self):
        env, deployment, agent = inputs(False)
        env.update(native_environment())
        knowledge = topic_config(schemas=True)
        fields = {"id": "id", "title": "title", "description": "description",
                  "parent": "parent", "level": "level", "size": "size"}
        knowledge["index_definitions"]["topic"]["fields"] = [
            {"name": name, "type": "Edm.Int32" if key in {"level", "size"} else "Edm.String",
             "retrievable": True} for key, name in fields.items()]
        sources = deepcopy(deployment["runtime_sources"])
        # One authenticated owner/program may share resources across its instances.
        agent["instances"].pop("boreal-primary")
        agent["user_grants"].pop("owner-boreal")
        agent["agent_grants"].pop("agent-boreal")
        sources["instances"].pop("boreal-primary")
        for scope in sources["instances"].values():
            scope["topic_fields"] = fields
        value = compose(env, agent, sources, knowledge)
        binding = value["agent"]["read_sources"]["instances"]["atlas-primary"]
        self.assertEqual(binding["topic"], {
            "index": knowledge["topic_index"], "knowledge_source": knowledge["knowledge_source"],
            "knowledge_base": knowledge["knowledge_base"], "fields": fields,
            **{key: knowledge[key] for key in ("content_index", "vector_field", "content_field")}})
        self.assertIsNone(binding["entity"])
        self.assertFalse(value["knowledge"]["live_verified"])
        without_exports = deepcopy(knowledge)
        without_exports.pop("index_definitions")
        self.assertIsNone(compose(env, agent, sources, without_exports)["agent"][
            "read_sources"]["instances"]["atlas-primary"]["topic"])
        broken = deepcopy(knowledge)
        broken["index_definitions"]["content"]["fields"][1]["topicGraphProfile"] = "missing"
        with self.assertRaisesRegex(ProvisioningError, "knowledge_topic"):
            compose(env, agent, sources, broken)
        sources["instances"]["atlas-secondary"]["program"] = "different"
        with self.assertRaisesRegex(AgentError, "read_source_configuration_invalid"):
            compose(env, agent, sources, knowledge)

    def test_ingestion_resolves_same_boundary_and_corpus_from_real_config(self):
        env, deployment, agent = inputs(False)
        composed = compose(env, agent, deployment["runtime_sources"])
        scope = configured_scope(env, deployment, agent, "atlas-primary", "engineering")
        binding = composed["agent"]["read_sources"]["instances"]["atlas-primary"]
        self.assertEqual(scope, {"index": binding["shared"]["index"], "tenant": binding["tenant"],
                                 "owner": binding["shared"]["owner"], "program": binding["program"],
                                 "corpus": "engineering"})
        self.assertEqual([f["name"] for f in composed["shared_indexes"][0]["fields"]], list(FIELDS))
        with self.assertRaisesRegex(ProvisioningError, "corpus_not_configured"):
            configured_scope(env, deployment, agent, "atlas-primary", "foreign")


if __name__ == "__main__":
    unittest.main()
