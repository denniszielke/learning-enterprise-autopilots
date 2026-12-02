"""Explorer source/HTTP contracts; not installed SDK or live Search proof."""

from copy import deepcopy
from contextlib import redirect_stdout
import http.client
import io
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src.graph_ui.contracts import (
    DEFAULT_ONTOLOGY, ExplorerError, load_ontology, ontology_graph, topic_rows, validate_config,
)
from src.graph_ui.demo import DemoBackend, TOPICS
from src.graph_ui.sdk import SDKBackend, load_sdk, retrieval_request
from src.graph_ui.server import ExplorerServer, UnconfiguredBackend, dispatch, main
from src.program_coordinator.foundry import AgentError


CONFIG = {
    "content": {"index": "project-content", "key_field": "uid", "title_field": "title",
                "content_field": "content", "topic_field": "topic_id"},
    "topic": {"index": "project-topics", "knowledge_source": "project-topic-source",
              "knowledge_base": "project-topic-base", "fields": {
                  "id": "uid", "title": "name", "description": "summary", "parent": "parent_id",
                  "level": "level", "size": "size"}},
    "entity": {"knowledge_source": "project-entity-source", "knowledge_base": "project-entity-base"},
}
ONTOLOGY = json.loads(DEFAULT_ONTOLOGY.read_text(encoding="utf-8"))


class ExplorerContractsTests(unittest.TestCase):
    def test_config_explicit_bindings_and_no_inferred_plugin_schema(self):
        self.assertEqual(validate_config(deepcopy(CONFIG)), CONFIG)
        self.assertEqual(validate_config(UnconfiguredBackend.config), UnconfiguredBackend.config)
        for mutate in (
            lambda config: config.update(endpoint="https://untrusted.invalid"),
            lambda config: config["topic"]["fields"].pop("parent"),
            lambda config: config["content"].update(topic_field="topic eq evil"),
            lambda config: config["topic"]["fields"].update(title="uid"),
        ):
            value = deepcopy(CONFIG)
            mutate(value)
            with self.assertRaises(ExplorerError):
                validate_config(value)

    def test_documented_json_ld_directed_edges_and_literal_types(self):
        ontology = deepcopy(ONTOLOGY)
        ontology["@graph"].append({
            "@id": "ex:projectName", "@type": "owl:DatatypeProperty",
            "rdfs:domain": {"@id": "ex:Project"},
            "rdfs:range": {"@id": "http://www.w3.org/2001/XMLSchema#string"}})
        graph = ontology_graph(ontology)
        self.assertEqual(len(graph["nodes"]), 15)
        ownership = next(edge for edge in graph["edges"] if edge["label"] == "OWNS_PROJECT")
        self.assertEqual(ownership["source"], ONTOLOGY["@context"]["ex"] + "Team")
        self.assertEqual(ownership["target"], ONTOLOGY["@context"]["ex"] + "Project")
        literal = next(node for node in graph["nodes"] if node["kind"] == "literal")
        self.assertEqual(literal["label"], "string")
        self.assertEqual(graph["document"], ontology)
        for mutate in (
            lambda value: value["@graph"].append(value["@graph"][0]),
            lambda value: next(term for term in value["@graph"] if term["@id"] == "ex:OWNS_PROJECT")[
                "rdfs:range"].update({"@id": "ex:Missing"}),
            lambda value: value["@graph"][0].update({"@type": "owl:Unknown"}),
        ):
            value = deepcopy(ONTOLOGY)
            mutate(value)
            with self.assertRaises(ExplorerError):
                ontology_graph(value)

    def test_file_ontology_contains_requested_scenario_types_and_traceability(self):
        graph = load_ontology()
        self.assertEqual({node["label"] for node in graph["nodes"]}, {
            "Team", "Person", "Agent", "Tools", "Workflow", "Document", "Project",
            "Change", "Event", "Repository", "Deployment", "Requirements", "Tests", "Incident"})
        namespace = ONTOLOGY["@context"]["ex"]
        edges = {edge["label"]: (edge["source"].removeprefix(namespace),
                                 edge["target"].removeprefix(namespace))
                 for edge in graph["edges"]}
        self.assertEqual(edges["PROPOSES_CHANGE"], ("Agent", "Change"))
        self.assertEqual(edges["APPROVED_BY"], ("Change", "Person"))
        self.assertEqual(edges["IMPLEMENTS_REQUIREMENT"], ("Change", "Requirements"))
        self.assertEqual(edges["VALIDATES_REQUIREMENT"], ("Tests", "Requirements"))
        self.assertEqual(edges["INCLUDES_CHANGE"], ("Deployment", "Change"))
        self.assertEqual(edges["CAUSED_BY_DEPLOYMENT"], ("Incident", "Deployment"))
        self.assertEqual(graph["source"], "config/ontology.json")
        for backend in (DemoBackend(), UnconfiguredBackend(), SDKBackend(CONFIG, "", None)):
            self.assertEqual(backend.ontology(), graph)
        status = dispatch(UnconfiguredBackend(), "/api/status", {})
        self.assertTrue(status["ontology"])
        self.assertEqual(status["ontology_source"], graph["source"])

    def test_file_reload_mutations_and_missing_invalid_definitions_fail_explicitly(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ontology.json"
            path.write_text(json.dumps(ONTOLOGY), encoding="utf-8")
            with patch("src.graph_ui.contracts.DEFAULT_ONTOLOGY", path):
                self.assertEqual(DemoBackend().ontology()["document"], ONTOLOGY)
                changed = deepcopy(ONTOLOGY)
                changed["@graph"][0]["rdfs:comment"] = "Updated team definition."
                path.write_text(json.dumps(changed), encoding="utf-8")
                self.assertEqual(DemoBackend().ontology()["nodes"][0]["description"],
                                 "Updated team definition.")
                changed["@graph"][0]["@type"] = "owl:Unknown"
                path.write_text(json.dumps(changed), encoding="utf-8")
                with self.assertRaisesRegex(ExplorerError, "term_unsupported"):
                    DemoBackend().ontology()
                path.write_text("{broken", encoding="utf-8")
                with self.assertRaisesRegex(ExplorerError, "file_invalid"):
                    UnconfiguredBackend().ontology()
                path.unlink()
                with self.assertRaisesRegex(ExplorerError, "file_unavailable"):
                    SDKBackend(CONFIG, "", None).ontology()

    def test_topic_documents_missing_fields_cycles_and_partial_pages(self):
        fields = {key: key for key in TOPICS[0]}
        self.assertEqual(topic_rows(deepcopy(TOPICS), fields), TOPICS)
        partial = deepcopy(TOPICS[1:2])
        self.assertEqual(topic_rows(partial, fields), partial)
        for mutate in (
            lambda rows: rows[0].pop("size"),
            lambda rows: rows[0].update(size=True),
            lambda rows: rows[0].update(parent="capacity"),
            lambda rows: rows.append(rows[0]),
        ):
            rows = deepcopy(TOPICS)
            mutate(rows)
            with self.assertRaises(ExplorerError):
                topic_rows(rows, fields)

    def test_demo_search_topic_members_and_empty_results_are_not_graph_answers(self):
        backend = DemoBackend()
        found = dispatch(backend, "/api/search", {}, {"method": "content", "query": "inventory"})
        self.assertEqual([entry["id"] for entry in found["entries"]], ["entry-2", "entry-4"])
        members = dispatch(backend, "/api/search", {}, {
            "method": "content", "query": "*", "topic": "capacity"})
        self.assertEqual([entry["id"] for entry in members["entries"]], ["entry-1"])
        self.assertEqual(dispatch(backend, "/api/search", {}, {
            "method": "content", "query": "not present"})["entries"], [])
        with self.assertRaisesRegex(ExplorerError, "demo_retrieval_unavailable"):
            dispatch(backend, "/api/search", {}, {"method": "entity", "query": "Who owns checkout?"})
        for offset in (-100, 1, 10100, True):
            with self.assertRaisesRegex(ExplorerError, "page_invalid"):
                dispatch(backend, "/api/search", {}, {
                    "method": "content", "query": "inventory", "offset": offset})

    def test_cli_live_admission_before_imports_credentials_or_listener(self):
        output = io.StringIO()
        with patch("src.graph_ui.server.Path.read_text",
                   return_value=json.dumps(CONFIG)), \
                patch("src.graph_ui.server.ExplorerServer") as listener, \
                redirect_stdout(output):
            self.assertEqual(main([]), 1)
        listener.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())["reason"], "sdk_acquisition_unverified")
        with self.assertRaisesRegex(AgentError, "sdk_acquisition_unverified"):
            load_sdk()


class SDKSourceContractTests(unittest.TestCase):
    def models(self):
        # Explicit constructor seam, never registered as an installed SDK module.
        names = (
            "AgentRuntimeGraphHydrateDocumentsParams", "AgentRuntimeGraphParams",
            "AgentRuntimeGraphProvenanceParams", "AzureBlobKnowledgeSourceParams",
            "KnowledgeBaseMessage", "KnowledgeBaseMessageTextContent",
            "KnowledgeBaseRetrievalRequest", "KnowledgeRetrievalMinimalReasoningEffort",
            "KnowledgeRetrievalSemanticIntent", "SearchIndexKnowledgeSourceParams",
            "BalancedVectorQueryTopicGraph", "DiverseVectorQueryTopicGraph",
            "NoneVectorQueryTopicGraph",
        )
        return SimpleNamespace(**{name: SimpleNamespace for name in names})

    def test_current_entity_messages_hydration_and_topic_intents_strategies(self):
        sdk = self.models()
        entity = retrieval_request(sdk, CONFIG, "entity", "Who owns checkout?")
        self.assertEqual(entity.messages[0].content[0].text, "Who owns checkout?")
        self.assertEqual(entity.output_mode, "extractiveData")
        source = entity.knowledge_source_params[0]
        self.assertEqual(source.knowledge_source_name, CONFIG["entity"]["knowledge_source"])
        self.assertTrue(source.fail_on_error)
        self.assertTrue(source.graph_parameters.include_query)
        self.assertEqual(source.graph_parameters.provenance.kind, "hydrate")
        self.assertEqual(source.graph_parameters.provenance.hydrate_documents.top, 10)
        for method in ("topic-balanced", "topic-diverse", "topic-none"):
            request = retrieval_request(sdk, CONFIG, method, "What themes recur?")
            self.assertEqual(request.intents[0].search, "What themes recur?")
            self.assertEqual(request.knowledge_source_params[0].knowledge_source_name,
                             CONFIG["topic"]["knowledge_source"])
            graph = request.knowledge_source_params[0].topic_graph
            if method == "topic-diverse":
                self.assertEqual(graph.diversity_factor, 0.1)
                self.assertEqual(graph.min_diversity_pool_size, 1000)
            elif method == "topic-balanced":
                self.assertEqual(graph.min_diversity_pool_size, 1000)
            else:
                self.assertEqual(vars(graph), {})

    def backend(self, documents=None):
        sdk = self.models()
        self.events = []
        self.documents = documents or [{"uid": "entry-1", "title": "Entry", "content": "Evidence"}]
        self.payload = {"response": [], "references": [{"id": "ref-1", "sourceData": {"uid": "entry-1"}}],
                        "activity": [{"type": "graph"}]}
        events = self.events
        owner = self

        class Credential:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                events.append(("credential_closed",))

        class Client(Credential):
            def __init__(self, **kwargs):
                events.append(("client", kwargs))

            def __exit__(self, *args):
                events.append(("client_closed",))

            def search(self, **kwargs):
                events.append(("search", kwargs))
                return owner.documents

            def retrieve(self, request):
                events.append(("retrieve", request))
                return SimpleNamespace(as_dict=lambda: owner.payload)

        sdk.DefaultAzureCredential = Credential
        sdk.SearchClient = sdk.KnowledgeBaseRetrievalClient = Client
        return SDKBackend(CONFIG, "https://demo.search.windows.net", sdk)

    def test_content_select_bounded_pages_members_escaping_and_cleanup(self):
        backend = self.backend()
        result = backend.search("content", "*", 100, "customer's-topic")
        self.assertEqual(result["entries"], [{"id": "entry-1", "title": "Entry", "content": "Evidence"}])
        kwargs = next(event[1] for event in self.events if event[0] == "search")
        self.assertEqual(kwargs, {"search_text": "*", "select": ["uid", "title", "content"],
                                  "filter": "topic_id eq 'customer''s-topic'", "top": 101, "skip": 100})
        client = self.events[0][1]
        self.assertEqual(client["api_version"], "2026-11-01-preview")
        self.assertEqual(client["retry_total"], 0)
        self.assertFalse(client["logging_enable"])
        self.assertEqual(self.events[-2:], [("client_closed",), ("credential_closed",)])
        backend = self.backend([{"uid": f"entry-{i}", "title": "Entry", "content": "Evidence"}
                                for i in range(101)])
        result = backend.search("content", "*", 0)
        self.assertEqual(len(result["entries"]), 100)
        self.assertTrue(result["has_more"])

    def test_topic_schema_mapping_and_ontology_file_read_without_cloud_calls(self):
        documents = [{field: topic[key] for key, field in CONFIG["topic"]["fields"].items()}
                     for topic in TOPICS]
        backend = self.backend(documents)
        self.assertEqual(backend.topics(0)["topics"], TOPICS)
        kwargs = next(event[1] for event in self.events if event[0] == "search")
        self.assertEqual(kwargs["order_by"], ["uid"])
        self.assertEqual(kwargs["top"], 101)
        self.events.clear()
        self.assertEqual(backend.ontology()["document"], ONTOLOGY)
        self.assertEqual(self.events, [])

    def test_retrieval_preserves_reference_and_activity_payload_and_no_offset(self):
        backend = self.backend()
        self.assertEqual(backend.search("entity", "Who owns checkout?", 0), {"response": self.payload})
        self.assertEqual(self.events[0][1]["knowledge_base_name"], "project-entity-base")
        with self.assertRaisesRegex(ExplorerError, "retrieval_page_invalid"):
            backend.search("entity", "Who owns checkout?", 100)


class HTTPExplorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ExplorerServer(("127.0.0.1", 0), DemoBackend())
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def request(self, path, *, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        try:
            connection.request("POST" if body is not None else "GET", path, body=body,
                               headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            connection.close()

    def test_actual_routes_assets_and_data_contracts(self):
        for route in ("/", "/topics", "/ontology"):
            status, body, headers = self.request(route)
            self.assertEqual(status, 200)
            self.assertIn(b'id="ontology-svg"', body)
            self.assertIn(b'id="topic-filter"', body)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        status, body, _ = self.request("/api/topics")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["topics"], TOPICS)
        status, body, _ = self.request("/api/ontology")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["document"], ONTOLOGY)
        self.assertEqual(json.loads(body)["source"], "config/ontology.json")
        status, body, _ = self.request("/api/search", body=json.dumps({
            "method": "content", "query": "checkout"}), headers={"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(body)["entries"]), 3)
        status, body, _ = self.request("/static/app.js")
        self.assertEqual(status, 200)
        self.assertIn(b"document.createElementNS", body)
        self.assertNotIn(b"innerHTML", body)

    def test_cross_origin_rebinding_path_traversal_bad_json_and_wrong_method(self):
        for headers in ({"Host": "attacker.invalid"}, {"Origin": "https://attacker.invalid"},
                        {"Sec-Fetch-Site": "cross-site"}):
            status, body, _ = self.request("/api/ontology", headers=headers)
            self.assertEqual(status, 403)
            self.assertIn(json.loads(body)["error"], {"graph_host_denied", "graph_origin_denied"})
        for path in ("/static/../../pyproject.toml", "/api/unknown"):
            self.assertEqual(self.request(path)[0], 404)
        self.assertEqual(self.request("/api/search")[0], 405)
        self.assertEqual(self.request("/api/topics", body="{}",
                                     headers={"Content-Type": "application/json"})[0], 405)
        status, body, _ = self.request("/api/search", body="{broken",
                                      headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body)["error"], "graph_json_invalid")
        self.assertEqual(self.request("/api/search", body="{}")[0], 415)

    def test_sdk_errors_are_sanitized_not_succeeded_or_retried(self):
        error = RuntimeError("secret corpus detail")
        error.status_code = 403
        with patch.object(self.server.backend, "ontology", side_effect=error) as call:
            status, body, _ = self.request("/api/ontology")
        self.assertEqual(status, 403)
        self.assertEqual(json.loads(body), {"error": "graph_authorization_failed"})
        call.assert_called_once()
        self.assertNotIn(b"secret", body)


if __name__ == "__main__":
    unittest.main()
