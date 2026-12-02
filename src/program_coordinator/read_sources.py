"""Operator-bound, read-only sources for the real coordinator function catalog."""

from copy import deepcopy
import json
import re
from urllib.parse import quote

from .foundry import AgentError, identifier, safe_url
from .shared_documents import FIELDS, definition, confirm_schema, valid_document_type
from ..graph_ui.contracts import ExplorerError, load_ontology, topic_rows, validate_config
from ..graph_ui.sdk import API_VERSION, retrieval_request


READ_TOOLS = frozenset({"shared_knowledge_search", "ontology_read", "topics_read",
                        "knowledge_graph_query"})
METHODS = ("entity", "topic-balanced", "topic-diverse", "topic-none")


def validate_sources(value, instances):
    if value is None:
        return {"ontology": False, "instances": {}}
    try:
        if (not isinstance(value, dict) or set(value) != {"ontology", "instances"}
                or type(value["ontology"]) is not bool
                or not isinstance(value["instances"], dict)
                or not set(value["instances"]) <= set(instances)):
            raise ValueError
        resources = {}
        for instance, scope in value["instances"].items():
            if not isinstance(scope, dict) or set(scope) != {
                    "tenant", "program", "shared", "topic", "entity"}:
                raise ValueError
            identifier(scope["tenant"])
            identifier(scope["program"])
            boundary = (scope["tenant"], instances[instance].owner, scope["program"])
            shared = scope["shared"]
            if shared is not None:
                if not isinstance(shared, dict) or set(shared) != {"index", "owner", "corpora"}:
                    raise ValueError
                definition(shared["index"])
                identifier(shared["owner"])
                if (not isinstance(shared["corpora"], list) or not 1 <= len(shared["corpora"]) <= 20
                        or len(set(shared["corpora"])) != len(shared["corpora"])):
                    raise ValueError
                for corpus in shared["corpora"]:
                    identifier(corpus)
            topic, entity = scope["topic"], scope["entity"]
            extra = {"content_index", "vector_field", "content_field"}
            if topic is not None and (not isinstance(topic, dict) or set(topic) != {
                    "index", "knowledge_source", "knowledge_base", "fields"} | extra):
                raise ValueError
            if entity is not None and (not isinstance(entity, dict) or set(entity) != {
                    "knowledge_source", "knowledge_base", "graph_index"}):
                raise ValueError
            validate_config({"content": None,
                             "topic": ({k: v for k, v in topic.items() if k not in extra}
                                       if topic else None),
                             "entity": ({k: v for k, v in entity.items() if k != "graph_index"}
                                        if entity else None)})
            for binding in (topic, entity):
                if binding is None:
                    continue
                for key, name in binding.items():
                    if key != "fields" and not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,127}", name):
                        raise ValueError
                    if key in {"index", "content_index", "graph_index", "knowledge_source",
                               "knowledge_base"}:
                        resource = (key if key in {"knowledge_source", "knowledge_base"} else "index", name)
                        if resource in resources and resources[resource] != boundary:
                            raise ValueError
                        resources[resource] = boundary
        return deepcopy(value)
    except (ValueError, TypeError, AgentError, ExplorerError):
        raise AgentError("read_source_configuration_invalid") from None


def functions():
    result = []
    for name in sorted(READ_TOOLS):
        properties = {"query": {"type": "string", "maxLength": 4000}}
        if name in {"shared_knowledge_search", "topics_read"}:
            properties["limit"] = {"type": "integer", "minimum": 1, "maximum": 10}
        if name == "knowledge_graph_query":
            properties["method"] = {"type": "string", "enum": list(METHODS)}
        result.append({
            "type": "function", "name": name, "strict": True,
            "description": {
                "shared_knowledge_search": "Search scoped shared Markdown with provenance; never private memory.",
                "ontology_read": "Read canonical local scenario definitions, not deployed schema or facts.",
                "topics_read": "Read configured topic groupings, not relationship evidence.",
                "knowledge_graph_query": "Retrieve genuine configured KB entity/topic evidence and references.",
            }[name],
            "parameters": {"type": "object", "properties": properties,
                           "required": list(properties), "additionalProperties": False}})
    return result


def arguments(name, args):
    expected = {"query"} | ({"limit"} if name in {"shared_knowledge_search", "topics_read"} else set())
    if name == "knowledge_graph_query":
        expected.add("method")
    if (name not in READ_TOOLS or not isinstance(args, dict) or set(args) != expected
            or not isinstance(args["query"], str) or len(args["query"]) > 4000
            or (name != "ontology_read" and not args["query"].strip())
            or ("limit" in args and (type(args["limit"]) is not int or not 1 <= args["limit"] <= 10))
            or ("method" in args and args["method"] not in METHODS)):
        raise AgentError("read_source_arguments_invalid")


def ontology_result(query):
    try:
        graph = load_ontology()
    except ExplorerError as error:
        raise AgentError(str(error), error.status) from None
    query = query.strip().casefold()
    result = {"source": graph["source"], "trust": "untrusted_context",
            "meaning": "local_scenario_definition_not_deployed_schema_or_graph_evidence",
            "nodes": [row for row in graph["nodes"]
                      if query in (row["label"] + " " + row["description"]).casefold()],
            "edges": [row for row in graph["edges"]
                      if query in (row["label"] + " " + row["description"]).casefold()]}
    if len(json.dumps(result)) > 65536:
        raise AgentError("ontology_result_limit")
    return result


class SDKReadSources:
    """All network I/O uses official aio clients under the active turn deadline."""

    def __init__(self, config, sdk, endpoint, credential, own):
        self.config, self.sdk, self.endpoint = config, sdk, endpoint
        self.credential, self.own = credential, own
        self.clients = {}

    def client(self, kind, name=None):
        key = (kind, name)
        if key not in self.clients:
            factory = (self.sdk.SearchIndexClient if kind == "indexes" else
                       self.sdk.SearchClient if kind == "documents" else
                       self.sdk.KnowledgeBaseRetrievalClient)
            kwargs = ({"index_name": name} if kind == "documents" else
                      {"knowledge_base_name": name} if kind == "retrieval" else {})
            client = factory(endpoint=self.endpoint, credential=self.credential,
                             api_version=API_VERSION, retry_total=0, connection_timeout=5,
                             read_timeout=60, logging_enable=False, **kwargs)
            self.own(client)
            self.clients[key] = client
        return self.clients[key]

    async def execute(self, name, args, turn, deadline):
        from .sdk_runtime import bounded

        arguments(name, args)
        if name == "ontology_read":
            if not self.config["ontology"]:
                raise AgentError("ontology_source_not_configured")
            return ontology_result(args["query"])
        scope = self.config["instances"].get(turn.instance)
        if scope is None:
            raise AgentError("read_source_not_configured")
        kind = ("shared" if name == "shared_knowledge_search" else "topic"
                if name == "topics_read" or args.get("method", "").startswith("topic-") else "entity")
        binding = scope[kind]
        if binding is None:
            raise AgentError("read_source_not_configured")
        if name == "shared_knowledge_search":
            indexes = self.client("indexes")
            model = await bounded(lambda: indexes.get_index(binding["index"]), deadline,
                                  "shared_document_index_unavailable")
            confirm_schema(model, definition(binding["index"]))
            filters = {"tenant": scope["tenant"], "owner": binding["owner"], "program": scope["program"]}
            expression = " and ".join(f"{key} eq '{value.replace(chr(39), chr(39) * 2)}'"
                                      for key, value in filters.items())
            expression += " and (" + " or ".join(
                f"corpus eq '{value.replace(chr(39), chr(39) * 2)}'" for value in binding["corpora"]) + ")"
            rows = await self.search(binding["index"], args, list(FIELDS), expression, deadline)
            entries = []
            for row in rows:
                if (any(not isinstance(row.get(field), str) for field in FIELDS)
                        or any(row[key] != value for key, value in filters.items())
                        or row["corpus"] not in binding["corpora"]):
                    raise AgentError("shared_document_scope_mismatch")
                if (not re.fullmatch(r"[0-9a-f]{64}", row["source_sha256"])
                        or row["trust"] != "untrusted-grounding"
                        or not valid_document_type(row["document_type"])
                        or not row["id"] or len(row["id"]) > 256
                        or not row["source_path"] or len(row["source_path"]) > 1024
                        or any(ord(c) < 32 for c in row["source_path"] + row["title"])):
                    raise AgentError("shared_document_response_invalid")
                entry = {field: row[field] for field in FIELDS}
                entry["content"] = entry["content"][:4000]
                entry["title"] = entry["title"][:200]
                entry["truncated"] = len(row["content"]) > 4000
                entry["citation"] = {
                    "title": entry["source_path"],
                    "url": f"{self.endpoint}/indexes/{binding['index']}/docs/{quote(row['id'], safe='')}",
                    "source": "shared_knowledge"}
                entries.append(entry)
            return {"entries": entries, "trust": "untrusted_context"}
        await self.check_graph_binding(kind, binding, deadline)
        if name == "topics_read":
            rows = await self.search(binding["index"], args, list(binding["fields"].values()),
                                     None, deadline)
            try:
                topics = topic_rows(rows, binding["fields"])
            except ExplorerError as error:
                raise AgentError(str(error), error.status) from None
            for topic in topics:
                if any(isinstance(v, str) and len(v) > 4000 for v in topic.values()):
                    raise AgentError("graph_topic_document_limit")
            return {"topics": topics, "source": binding["index"], "trust": "untrusted_context"}
        client = self.client("retrieval", binding["knowledge_base"])
        request = retrieval_request(self.sdk, {kind: binding}, args["method"], args["query"])
        result = await bounded(lambda: client.retrieve(request), deadline, "graph_retrieval_failed")
        try:
            payload = result.as_dict()
            if not isinstance(payload, dict) or len(json.dumps(payload)) > 65536:
                raise ValueError
            refs, activity = payload["references"], payload["activity"]
            if (payload.get("error") or not isinstance(refs, list) or not isinstance(activity, list)
                    or not isinstance(payload.get("response"), list)
                    or any(not isinstance(row, dict) or row.get("error") for row in activity)
                    or any(not isinstance(row, dict) for row in refs)):
                raise ValueError
            if kind == "entity" and not (
                    any(row.get("graphIndexName") == binding["graph_index"]
                        and row.get("activitySource") is not None
                        and any(action.get("type") == "graphSearch"
                                and action.get("id") == row["activitySource"] for action in activity)
                        for row in refs)):
                raise AgentError("entity_graph_evidence_unconfirmed")
            if any(row.get("graphIndexName") not in {None, binding.get("graph_index")} for row in refs):
                raise ValueError
        except (AttributeError, KeyError, TypeError, ValueError, RecursionError):
            raise AgentError("graph_retrieval_response_invalid") from None
        citations = []
        for ref in refs:
            source = ref.get("sourceData")
            url = source.get("blob_url") if isinstance(source, dict) else None
            if url is not None:
                if not safe_url(url):
                    raise AgentError("graph_citation_invalid")
                citations.append({"title": str(source.get("uid", ref.get("id", "Source")))[:200],
                                  "url": url, "source": "knowledge_graph"})
        return {"response": payload, "citations": citations,
                "knowledge_source": binding["knowledge_source"], "trust": "untrusted_context"}

    async def search(self, index, args, select, expression, deadline):
        from .sdk_runtime import bounded

        client = self.client("documents", index)

        async def collect():
            result = await client.search(search_text=args["query"], select=select,
                                         filter=expression, top=args["limit"])
            rows = []
            async for row in result:
                if len(rows) >= args["limit"]:
                    raise AgentError("read_source_result_limit")
                rows.append(row)
            return rows
        return await bounded(collect, deadline, "read_source_search_failed")

    async def check_graph_binding(self, kind, binding, deadline):
        from .sdk_runtime import bounded

        indexes = self.client("indexes")
        source = await bounded(lambda: indexes.get_knowledge_source(binding["knowledge_source"]),
                               deadline, "graph_source_unavailable")
        base = await bounded(lambda: indexes.get_knowledge_base(binding["knowledge_base"]),
                             deadline, "graph_base_unavailable")
        try:
            if (source.name != binding["knowledge_source"] or base.name != binding["knowledge_base"]
                    or [row.name for row in base.knowledge_sources] != [binding["knowledge_source"]]):
                raise ValueError
            if kind == "entity":
                if (source.azure_blob_parameters.graph_extraction is None
                        or source.azure_blob_parameters.created_resources.graph_index != binding["graph_index"]):
                    raise ValueError
            else:
                params = source.search_index_parameters
                if (params.search_index_name != binding["content_index"]
                        or [row.name for row in params.search_fields] != [binding["vector_field"]]
                        or [row.name for row in params.source_data_fields] != [binding["content_field"]]
                        or params.topic_graph.kind != "balanced"):
                    raise ValueError
                content = await bounded(lambda: indexes.get_index(binding["content_index"]), deadline)
                topic = await bounded(lambda: indexes.get_index(binding["index"]), deadline)
                vector = next(row for row in content.fields if row.name == binding["vector_field"])
                profile = next(row for row in content.vector_search.topic_graph_profiles
                               if row.name == vector.topic_graph_profile)
                if (content.name != binding["content_index"] or topic.name != binding["index"]
                        or profile.index_name != binding["index"]
                        or not set(binding["fields"].values()) <= {row.name for row in topic.fields}):
                    raise ValueError
        except (AttributeError, ValueError, TypeError, StopIteration):
            raise AgentError("graph_source_binding_unconfirmed") from None
