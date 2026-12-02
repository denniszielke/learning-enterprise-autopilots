"""Offline knowledge planning; SDK apply is refused until package admission."""

import argparse
import json
import os
from pathlib import Path
import re

from scripts.deployment_auth import ProvisioningError


DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config/knowledge.json"
ARM_API = "2026-09-01-preview"
DATA_API = "2026-11-01-preview"


def _require(condition, reason):
    if not condition:
        raise ProvisioningError(reason)


def validate_config(config):
    _require(isinstance(config, dict), "knowledge_config_invalid")
    mode = config.get("mode")
    fields = {
        "disabled": {"mode"},
        "snapshot": {"mode", "ontology_preview_approved"},
        "live_entity": {"mode"},
        "topic": {"mode", "content_index", "topic_index", "vector_field", "content_field",
                  "knowledge_source", "knowledge_base", "min_diversity_pool_size"},
    }
    _require(isinstance(mode, str) and mode in fields, "knowledge_mode_unsupported")
    optional = {"index_definitions"} if mode == "topic" else set()
    _require(fields[mode] <= set(config) <= fields[mode] | optional,
             "knowledge_config_invalid")
    if mode == "snapshot":
        _require(type(config["ontology_preview_approved"]) is bool, "knowledge_config_invalid")
    if mode == "topic":
        for key in ("content_index", "topic_index", "vector_field", "content_field",
                    "knowledge_source", "knowledge_base"):
            _require(isinstance(config[key], str) and
                     re.fullmatch(r"[a-z][a-z0-9_-]{1,127}", config[key]) is not None,
                     "knowledge_name_invalid")
        _require(config["content_index"] != config["topic_index"] and
                 config["knowledge_source"] != config["knowledge_base"] and
                 config["content_field"] != config["vector_field"],
                 "knowledge_binding_invalid")
        pool = config["min_diversity_pool_size"]
        _require(type(pool) is int and 250 <= pool <= 10000, "knowledge_topic_pool_invalid")
        if "index_definitions" in config:
            validate_topic_indexes(config)
    return config


def validate_topic_indexes(config):
    """Inspect supplied schema exports, never infer population or rewrite indexes."""
    exports = config["index_definitions"]
    _require(isinstance(exports, dict) and set(exports) == {"content", "topic"},
             "knowledge_topic_schema_invalid")
    content, topic = exports["content"], exports["topic"]
    _require(isinstance(content, dict) and isinstance(topic, dict) and
             content.get("name") == config["content_index"] and
             topic.get("name") == config["topic_index"] and
             isinstance(topic.get("fields"), list) and bool(topic["fields"]) and
             all(isinstance(field, dict) and isinstance(field.get("name"), str)
                 for field in topic["fields"]),
             "knowledge_topic_schema_invalid")
    fields = content.get("fields")
    _require(isinstance(fields, list) and
             all(isinstance(field, dict) and isinstance(field.get("name"), str)
                 for field in fields), "knowledge_topic_schema_invalid")
    by_name = {field["name"]: field for field in fields}
    _require(len(by_name) == len(fields), "knowledge_topic_schema_invalid")
    vector, text = by_name.get(config["vector_field"], {}), by_name.get(config["content_field"], {})
    _require(vector.get("type") == "Collection(Edm.Single)" and
             vector.get("searchable") is True and type(vector.get("dimensions")) is int and
             vector["dimensions"] > 0 and text.get("type") == "Edm.String" and
             text.get("retrievable") is True, "knowledge_topic_fields_invalid")
    search = content.get("vectorSearch")
    _require(isinstance(search, dict), "knowledge_topic_profile_invalid")
    for key in ("topicGraphProfiles", "profiles", "vectorizers"):
        values = search.get(key)
        _require(isinstance(values, list) and
                 all(isinstance(value, dict) and isinstance(value.get("name"), str)
                     for value in values) and
                 len({value["name"] for value in values}) == len(values),
                 "knowledge_topic_profile_invalid")
    topics = {value["name"]: value for value in search["topicGraphProfiles"]}
    profiles = {value["name"]: value for value in search["profiles"]}
    vectorizers = {value["name"]: value for value in search["vectorizers"]}
    _require(all(isinstance(vector.get(key), str) and vector[key]
                 for key in ("topicGraphProfile", "vectorSearchProfile")),
             "knowledge_topic_profile_invalid")
    _require(topics.get(vector.get("topicGraphProfile"), {}).get("indexName") ==
             config["topic_index"], "knowledge_topic_binding_invalid")
    profile = profiles.get(vector.get("vectorSearchProfile"), {})
    _require(isinstance(profile.get("vectorizer"), str), "knowledge_topic_vectorizer_invalid")
    vectorizer = vectorizers.get(profile.get("vectorizer"), {})
    parameters = vectorizer.get("azureOpenAIParameters", {})
    _require(vectorizer.get("kind") == "azureOpenAI" and isinstance(parameters, dict) and
             all(isinstance(parameters.get(key), str) and parameters[key]
                 for key in ("resourceUri", "deploymentId", "modelName")) and
             not (set(parameters) & {"apiKey", "authIdentity"}) and
             re.fullmatch(r"https://[a-z0-9-]+\.(?:openai\.azure\.com|"
                          r"cognitiveservices\.azure\.com|services\.ai\.azure\.com)",
                          parameters["resourceUri"]) is not None,
             "knowledge_topic_vectorizer_invalid")


def _validate_outputs(env):
    _require(env.get("KNOWLEDGE_SEARCH_MODE") == "native" and
             isinstance(env.get("KNOWLEDGE_SEARCH_SKU"), str) and
             env.get("KNOWLEDGE_SEARCH_SKU") in
             {"serverless", "basic", "standard", "standard2", "standard3"} and
             env.get("KNOWLEDGE_SEARCH_LOCATION") == "westcentralus" and
             env.get("KNOWLEDGE_RETRIEVAL_PLAN") == "standard" and
             env.get("KNOWLEDGE_SEARCH_ARM_API_VERSION") == ARM_API and
             env.get("KNOWLEDGE_SEARCH_DATA_API_VERSION") == DATA_API,
             "knowledge_search_deployment_output_mismatch")
    endpoint = env.get("AZURE_AI_SEARCH_ENDPOINT")
    _require(isinstance(endpoint, str) and re.fullmatch(
        r"https://[a-z0-9][a-z0-9-]{0,58}[a-z0-9]\.search\.windows\.net", endpoint) is not None
        and "--" not in endpoint, "knowledge_search_endpoint_invalid")


def knowledge_plan(config, env=None):
    config = validate_config(config)
    mode = config["mode"]
    result = {"status": "disabled" if mode == "disabled" else "blocked",
              "mode": mode, "applied": False, "sdk_verified": False,
              "live_verified": False, "operations": [], "blockers": []}
    if mode == "disabled":
        return result
    if env is not None:
        _validate_outputs(env)
        result["endpoint"] = env["AZURE_AI_SEARCH_ENDPOINT"]
    result["data_api_version"] = DATA_API
    result["blockers"] = ["sdk_artifact_admission_blocked", "sdk_contract_unverified"]
    if mode == "live_entity":
        result["storage_classification"] = "application-source Blob (not platform-only)"
        result["blockers"].extend(["blob_source_exception_required",
                                   "live_entity_provisioning_not_implemented"])
    elif mode == "snapshot":
        result["storage_classification"] = "Search indexes; no Blob needed for restoration"
        result["blockers"].extend(["authorized_snapshot_bundle_required",
                                   "native_snapshot_ontology_sdk_contract_unverified",
                                   "native_graph_validation_sdk_contract_unverified"])
        if not config["ontology_preview_approved"]:
            result["blockers"].append("november_ontology_private_preview_required")
        result["restore_contract"] = [
            "validate authorized bundle checksums, schema, vectors, ontology and provenance",
            "create absent indexes; reject conflicting existing schemas/data",
            "upload stored vectors/documents; verify every field and vector lookup",
            "verify native graph traversals and provenance",
            "create/readback inline-ontology knowledge sources",
            "create/readback explicitly configured knowledge base separately",
        ]
    else:
        result["storage_classification"] = "Search content and plugin-prepared topic indexes"
        result["blockers"].extend(["populated_plugin_topic_index_unverified",
                                   "populated_content_index_unverified",
                                   "vectorizer_model_access_unverified"])
        if "index_definitions" not in config:
            result["blockers"].append("topic_index_schema_exports_required")
        result["index_schemas_validated"] = "index_definitions" in config
        result["operations"] = [
            {"client": "SearchIndexClient", "method": "get_index",
             "names": [config["content_index"], config["topic_index"]]},
            {"client": "SearchIndexClient", "method": "create_or_update_knowledge_source",
             "definition": {
                 "name": config["knowledge_source"], "kind": "searchIndex",
                 "resultsProcessing": "none", "searchIndexParameters": {
                     "searchIndexName": config["content_index"],
                     "searchFields": [{"name": config["vector_field"]}],
                     "sourceDataFields": [{"name": config["content_field"]}],
                     "topicGraph": {"kind": "balanced",
                                    "minDiversityPoolSize": config["min_diversity_pool_size"]},
                 }}},
            {"client": "SearchIndexClient", "method": "get_knowledge_source",
             "name": config["knowledge_source"]},
            {"client": "SearchIndexClient", "method": "create_or_update_knowledge_base",
             "definition": {
                 "name": config["knowledge_base"],
                 "knowledgeSources": [{"name": config["knowledge_source"]}],
                 "retrievalReasoningEffort": {"kind": "minimal"},
                 "outputMode": "extractiveData",
             }},
            {"client": "SearchIndexClient", "method": "get_knowledge_base",
             "name": config["knowledge_base"]},
        ]
        result["mutation_policy"] = "task-owned new names; reject conflicts; readback required"
    return result


def refuse_unadmitted_apply(plan, *, apply):
    if apply and plan["mode"] != "disabled":
        reason = ("knowledge_blob_source_exception_required" if plan["mode"] == "live_entity"
                  else "knowledge_sdk_artifact_admission_blocked")
        raise ProvisioningError(reason)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--validate-config", action="store_true")
    group.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        plan = knowledge_plan(config, None if args.validate_config else os.environ)
        refuse_unadmitted_apply(plan, apply=args.apply)
    except (OSError, ValueError):
        print(json.dumps({"status": "failed", "reason": "knowledge_config_unreadable"}))
        return 1
    except ProvisioningError as error:
        print(json.dumps({"status": "failed", "reason": str(error), "applied": False}))
        return 1
    print(json.dumps(plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
