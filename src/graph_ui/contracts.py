"""Explicit index bindings and normalized explorer data."""

from __future__ import annotations

import re
import json
from pathlib import Path


DEFAULT_ONTOLOGY = Path(__file__).resolve().parents[2] / "config/ontology.json"


class ExplorerError(Exception):
    def __init__(self, reason: str, status: int = 400):
        super().__init__(reason)
        self.status = status


def require(condition: bool, reason: str, status: int = 400) -> None:
    if not condition:
        raise ExplorerError(reason, status)


def name(value: object) -> str:
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,127}", value)
            is not None, "graph_binding_invalid")
    return value


def validate_config(config: object) -> dict:
    require(isinstance(config, dict) and set(config) == {"content", "topic", "entity"},
            "graph_config_invalid")
    keys = {
        "content": {"index", "key_field", "title_field", "content_field"},
        "topic": {"index", "knowledge_source", "knowledge_base", "fields"},
        "entity": {"knowledge_source", "knowledge_base"},
    }
    for kind, binding in config.items():
        if binding is None:
            continue
        optional = {"topic_field"} if kind == "content" else set()
        require(isinstance(binding, dict) and keys[kind] <= set(binding) <= keys[kind] | optional,
                "graph_config_invalid")
        for key, value in binding.items():
            if key != "fields":
                name(value)
        if kind == "topic":
            fields = binding["fields"]
            require(isinstance(fields, dict) and set(fields) ==
                    {"id", "title", "description", "parent", "level", "size"},
                    "graph_topic_fields_invalid")
            for field in fields.values():
                name(field)
            require(len(set(fields.values())) == len(fields), "graph_topic_fields_invalid")
    return config


def page(value: object) -> int:
    require(type(value) is int and 0 <= value <= 10000 and value % 100 == 0,
            "graph_page_invalid")
    return value


def question(value: object) -> str:
    require(isinstance(value, str) and 0 < len(value.strip()) <= 4000,
            "graph_query_invalid")
    return value.strip()


def topic_rows(documents: list[dict], fields: dict) -> list[dict]:
    rows, seen = [], set()
    for document in documents:
        try:
            row = {key: document[field] for key, field in fields.items()}
        except KeyError:
            raise ExplorerError("graph_topic_document_invalid", 502) from None
        require(isinstance(row["id"], str) and row["id"] and row["id"] not in seen
                and isinstance(row["title"], str) and isinstance(row["description"], str)
                and (row["parent"] is None or isinstance(row["parent"], str))
                and type(row["level"]) is int and row["level"] >= 0
                and type(row["size"]) is int and row["size"] >= 0,
                "graph_topic_document_invalid", 502)
        seen.add(row["id"])
        rows.append(row)
    parents = {row["id"]: row["parent"] for row in rows}
    for start in parents:
        visited, current = set(), start
        while current in parents:
            require(current not in visited, "graph_topic_cycle", 502)
            visited.add(current)
            current = parents[current]
    return rows


def ontology_graph(value: object) -> dict:
    """Read the constrained JSON-LD used by the current entity graph docs."""
    require(isinstance(value, dict) and isinstance(value.get("@context"), dict)
            and isinstance(value.get("@graph"), list), "graph_ontology_invalid", 502)
    context, terms = value["@context"], value["@graph"]
    require(len(terms) <= 2500, "graph_ontology_limit", 502)

    def expand(term):
        require(isinstance(term, str) and term, "graph_ontology_invalid", 502)
        prefix, separator, suffix = term.partition(":")
        namespace = context.get(prefix)
        return namespace + suffix if separator and isinstance(namespace, str) else term

    owl = "http://www.w3.org/2002/07/owl#"
    rdfs = "http://www.w3.org/2000/01/rdf-schema#"
    nodes, edges, seen = [], [], set()
    for term in terms:
        require(isinstance(term, dict), "graph_ontology_invalid", 502)
        uid = expand(term.get("@id"))
        require(uid not in seen, "graph_ontology_duplicate", 502)
        seen.add(uid)
        types = term.get("@type")
        types = types if isinstance(types, list) else [types]
        types = {expand(item) for item in types}
        properties = {expand(key): item for key, item in term.items() if not key.startswith("@")}
        base = {"id": uid, "label": term["@id"].split(":")[-1].split("#")[-1],
                "description": properties.get(rdfs + "comment", ""), "definition": term}
        if owl + "Class" in types:
            nodes.append({**base, "kind": "entity"})
        elif types & {owl + "ObjectProperty", owl + "DatatypeProperty"}:
            domain, target = properties.get(rdfs + "domain"), properties.get(rdfs + "range")
            require(isinstance(domain, dict) and isinstance(target, dict),
                    "graph_ontology_relationship_invalid", 502)
            edges.append({**base, "source": expand(domain.get("@id")),
                          "target": expand(target.get("@id")),
                          "kind": "literal" if owl + "DatatypeProperty" in types else "relationship"})
        else:
            raise ExplorerError("graph_ontology_term_unsupported", 502)
    by_id = {node["id"]: node for node in nodes}
    for edge in edges:
        require(edge["source"] in by_id, "graph_ontology_relationship_invalid", 502)
        if edge["target"] not in by_id and edge["kind"] == "literal":
            by_id[edge["target"]] = {
                "id": edge["target"], "label": edge["target"].split("#")[-1].split(":")[-1],
                "kind": "literal", "description": "Literal value type", "definition": {}}
        require(edge["target"] in by_id, "graph_ontology_relationship_invalid", 502)
    require(len(by_id) <= 500 and len(edges) <= 2000, "graph_ontology_limit", 502)
    return {"nodes": list(by_id.values()), "edges": edges, "document": value}


def load_ontology() -> dict:
    try:
        with DEFAULT_ONTOLOGY.open("rb") as source:
            raw = source.read(5 * 1024 * 1024 + 1)
    except OSError:
        raise ExplorerError("graph_ontology_file_unavailable", 503) from None
    require(len(raw) <= 5 * 1024 * 1024, "graph_ontology_limit", 502)
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError):
        raise ExplorerError("graph_ontology_file_invalid", 502) from None
    return {**ontology_graph(value), "source": "config/ontology.json"}
