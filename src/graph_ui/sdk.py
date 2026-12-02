"""Current Learn Python graph contracts. No resource writes or REST fallback."""

from __future__ import annotations

from contextlib import ExitStack
from types import SimpleNamespace

from ..program_coordinator.sdk_runtime import require_admission
from .contracts import ExplorerError, load_ontology, require, topic_rows


API_VERSION = "2026-11-01-preview"


def load_sdk():
    require_admission()
    try:
        from azure.identity import DefaultAzureCredential
        from azure.search.documents import SearchClient
        from azure.search.documents.knowledgebases import KnowledgeBaseRetrievalClient
        from azure.search.documents.knowledgebases.models import (
            AgentRuntimeGraphHydrateDocumentsParams, AgentRuntimeGraphParams,
            AgentRuntimeGraphProvenanceParams, AzureBlobKnowledgeSourceParams,
            KnowledgeBaseMessage, KnowledgeBaseMessageTextContent,
            KnowledgeBaseRetrievalRequest, KnowledgeRetrievalMinimalReasoningEffort,
            KnowledgeRetrievalSemanticIntent, SearchIndexKnowledgeSourceParams,
        )
        from azure.search.documents.models import (
            BalancedVectorQueryTopicGraph, DiverseVectorQueryTopicGraph, NoneVectorQueryTopicGraph,
        )
    except ImportError:
        raise ExplorerError("graph_preview_sdk_missing", 503) from None
    return SimpleNamespace(**locals())


def retrieval_request(sdk, config: dict, method: str, text: str):
    if method == "entity":
        source = sdk.AzureBlobKnowledgeSourceParams(
            knowledge_source_name=config["entity"]["knowledge_source"],
            include_references=True, include_reference_source_data=True, fail_on_error=True,
            graph_parameters=sdk.AgentRuntimeGraphParams(
                include_query=True, provenance=sdk.AgentRuntimeGraphProvenanceParams(
                    kind="hydrate", hydrate_documents=sdk.AgentRuntimeGraphHydrateDocumentsParams(
                        select="uid,snippet,snippet_parent_id,blob_url", top=10))))
        return sdk.KnowledgeBaseRetrievalRequest(
            messages=[sdk.KnowledgeBaseMessage(role="user", content=[
                sdk.KnowledgeBaseMessageTextContent(text=text)])],
            include_activity=True, output_mode="extractiveData", max_runtime_in_seconds=60,
            knowledge_source_params=[source])
    strategies = {
        "topic-balanced": lambda: sdk.BalancedVectorQueryTopicGraph(min_diversity_pool_size=1000),
        "topic-diverse": lambda: sdk.DiverseVectorQueryTopicGraph(
            diversity_factor=0.1, min_diversity_pool_size=1000),
        "topic-none": sdk.NoneVectorQueryTopicGraph,
    }
    require(method in strategies, "graph_method_invalid")
    source = sdk.SearchIndexKnowledgeSourceParams(
        knowledge_source_name=config["topic"]["knowledge_source"], include_references=True,
        include_reference_source_data=True, fail_on_error=True, topic_graph=strategies[method]())
    return sdk.KnowledgeBaseRetrievalRequest(
        intents=[sdk.KnowledgeRetrievalSemanticIntent(search=text)],
        retrieval_reasoning_effort=sdk.KnowledgeRetrievalMinimalReasoningEffort(),
        output_mode="extractiveData", include_activity=True, max_runtime_in_seconds=60,
        knowledge_source_params=[source])


class SDKBackend:
    mode = "live"

    def __init__(self, config: dict, endpoint: str, sdk):
        self.config, self.endpoint, self.sdk = config, endpoint, sdk

    def methods(self) -> list[str]:
        return (["content"] if self.config["content"] else []) + (
            ["entity"] if self.config["entity"] else []) + (
            ["topic-balanced", "topic-diverse", "topic-none"] if self.config["topic"] else [])

    def _session(self):
        return ExitStack()

    def _client(self, stack, client_type, **kwargs):
        credential = stack.enter_context(self.sdk.DefaultAzureCredential())
        return stack.enter_context(client_type(
            endpoint=self.endpoint, credential=credential, api_version=API_VERSION,
            retry_total=0, connection_timeout=5, read_timeout=65, logging_enable=False, **kwargs))

    def search(self, method: str, text: str, offset: int, topic: str | None = None) -> dict:
        require(method in self.methods(), "graph_method_not_configured", 409)
        require(topic is None or method == "content", "graph_topic_filter_invalid")
        with self._session() as stack:
            if method == "content":
                binding = self.config["content"]
                client = self._client(stack, self.sdk.SearchClient, index_name=binding["index"])
                filter_value = None
                if topic is not None:
                    require("topic_field" in binding, "graph_topic_members_not_configured", 409)
                    filter_value = f"{binding['topic_field']} eq '{topic.replace(chr(39), chr(39) * 2)}'"
                selected = list(dict.fromkeys(
                    binding[key] for key in ("key_field", "title_field", "content_field")))
                documents = list(client.search(
                    search_text=text, select=selected, filter=filter_value, top=101, skip=offset))
                entries = []
                for document in documents[:100]:
                    try:
                        entry = {key: document[binding[field]] for key, field in
                                 (("id", "key_field"), ("title", "title_field"),
                                  ("content", "content_field"))}
                    except KeyError:
                        raise ExplorerError("graph_entry_document_invalid", 502) from None
                    require(all(isinstance(value, str) for value in entry.values()),
                            "graph_entry_document_invalid", 502)
                    entries.append(entry)
                return {"entries": entries, "has_more": len(documents) > 100, "offset": offset}
            require(offset == 0 and topic is None, "graph_retrieval_page_invalid")
            kind = "entity" if method == "entity" else "topic"
            client = self._client(stack, self.sdk.KnowledgeBaseRetrievalClient,
                                  knowledge_base_name=self.config[kind]["knowledge_base"])
            result = client.retrieve(retrieval_request(self.sdk, self.config, method, text))
            payload = result.as_dict()
            require(isinstance(payload, dict), "graph_retrieval_response_invalid", 502)
            return {"response": payload}

    def topics(self, offset: int) -> dict:
        binding = self.config["topic"]
        require(binding is not None, "graph_topics_not_configured", 409)
        with self._session() as stack:
            client = self._client(stack, self.sdk.SearchClient, index_name=binding["index"])
            documents = list(client.search(search_text="*", select=list(binding["fields"].values()),
                                           order_by=[binding["fields"]["id"]], top=101, skip=offset))
            return {"topics": topic_rows(documents[:100], binding["fields"]),
                    "has_more": len(documents) > 100, "offset": offset}

    def ontology(self) -> dict:
        return load_ontology()
