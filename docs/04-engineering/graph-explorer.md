# Graph Explorer

A local, read-only interface inspired by the supplied older EKG Explorer:

- **Retrieval Explorer:** search entries and compare configured entity graph,
  balanced topic, diverse topic, and vector-only retrieval independently.
  Browse entry pages and inspect returned references, provenance, and activity.
- **Topic Explorer:** filter names/descriptions, expand/collapse the hierarchy,
  inspect topics, and browse entries through an explicit topic membership field.
- **Ontology Viewer:** filter entity/literal types and directed relationships,
  pan/zoom/fit the SVG diagram, and inspect the local scenario's JSON-LD definitions.
  A dependency-free column layout replaces the older ELK layout. Light/dark
  themes follow system settings; the Theme button switches them.

## Run locally

The coordinator now reuses this viewer's canonical ontology loader, topic-row
mapping and genuine entity/topic request builder through its own **asynchronous,
scoped read-only function dispatch**. See [coordinator source bindings](developer-guide.md#coordinator-read-only-context-sources).
The UI remains unchanged and does not inherit the coordinator's tenant/owner/
program filters. Neither path creates topics, graphs or Azure ontology resources.

From the repository root, using the existing Python runtime:

```sh
python -m src.graph_ui.server --demo
```

Open <http://127.0.0.1:8080>. `--port` selects another loopback port.
`--demo` uses **fictional in-memory fixtures**, explicitly labeled in every
view. It performs no cloud calls and advertises only local entry search:
it does not fabricate entity/topic retrieval answers. It is not a production
datastore or an automatic fallback. The ontology is loaded from the separate
scenario definition below, not from the fictional entry fixtures.

Without `--demo`, the default configuration launches the local ontology viewer
with retrieval unconfigured. No Azure credentials are read until live bindings are supplied.
The server never loads `.env` files. Stop it with Ctrl+C.

```sh
python -m src.graph_ui.server --validate-config
python -m unittest discover -s tests -p test_graph_ui.py -q
```

## Scenario ontology

[config/ontology.json](../../config/ontology.json) is the canonical local
definition for enterprise collaboration in software engineering projects.
All viewer modes load it on each ontology request; use **Reload** after editing
the file. There is no embedded Python ontology, Azure read, or fallback when
the file is missing or invalid.

The definition contains the requested 14 types: **Team, Person, Agent, Tools,
Workflow, Document, Project, Change, Event, Repository, Deployment,
Requirements, Tests, Incident**. Its directed relationships cover team
accountability, human/agent collaboration, tool usage, document authorship,
repositories and changes, requirements/test traceability, release events,
and incident response. Like the supplied example, descriptions state endpoint
roles and distinguish proposals, approvals, verification, and causation.

The reference used older `nodes`/`edges` JSON. This file uses the current Azure
entity graph documentation's constrained JSON-LD: `owl:Class` for types and
`owl:ObjectProperty` with explicit `rdfs:domain` / `rdfs:range` for relationships.
The UI shows the file source in its ontology status, independent of the entry
retrieval mode.

**This is a scenario definition, not extracted graph data or a readback of the
deployed Azure ontology.** Editing it changes the viewer only. To use it for
Azure graph extraction, an independently authorized provisioning workflow would
serialize this document into `graphExtraction.ontology.value` with `kind=inline`.
This change does not provision or update a knowledge source, reprocess content,
or assert that an existing deployed source uses the same definition.

## Bind existing resources

Edit [config/graph-ui.json](../../config/graph-ui.json). Each binding can be
`null` to leave that capability disabled. This example is **a mapping template,
not a claim about the plugin's topic document schema**:

```json
{
  "content": {
    "index": "project-content",
    "key_field": "uid",
    "title_field": "title",
    "content_field": "content",
    "topic_field": "topic_id"
  },
  "topic": {
    "index": "project-topics",
    "knowledge_source": "project-topic-source",
    "knowledge_base": "project-topic-base",
    "fields": {
      "id": "uid",
      "title": "name",
      "description": "summary",
      "parent": "parent_id",
      "level": "level",
      "size": "size"
    }
  },
  "entity": {
    "knowledge_source": "project-entity-source",
    "knowledge_base": "project-entity-base"
  }
}
```

Use your actual index fields. Content key/title/content fields must be
retrievable strings; the optional membership field must be a filterable scalar
string containing the topic ID. Omit `topic_field` if your dataset has no such
mapping; member drill-down then reports that it is unavailable. It doesn't
infer community membership from vector proximity or automatically include
descendant topics.

All topic fields must be retrievable. Topic IDs must be strings and sortable;
parents are strings or null, levels and sizes are nonnegative integers.
The browser loads 100 topics/entries per page, up to offset 10,000; filtering
topics applies to **loaded pages**. Missing parents on a partial page are
explicitly reported; cycles and duplicate IDs are rejected. Topic reload
reflects the current index, not a transactional snapshot. Ontologies are bounded
to 500 node types and 2,000 edge types.

The topic knowledge source must already point to populated content with a
vector field linked through `topicGraphProfile` to a plugin-prepared topic
index and a working vectorizer. Entity retrieval needs an **existing**
graph-enabled Blob knowledge source and a **newly created graph-capable
knowledge base** with its own model configuration. The deployed extraction ontology must use the documented constrained, inline
JSON-LD format. The viewer does not fetch that deployed definition or follow
external ontology URLs.

This UI does not create knowledge bases/sources/indexes, ingest Blob data,
restore snapshots, request RBAC, or alter the existing disabled-by-default
[knowledge provisioning](../../config/knowledge.json). Live entity ingestion
still requires the repository's separate Blob design exception. Reading an
already-authorized graph source is not a grant to ingest or create one.

For an authorized local operator, provide `AZURE_AI_SEARCH_ENDPOINT` through a
trusted shell and use Azure `DefaultAzureCredential`. The endpoint must be an
Azure Search HTTPS endpoint without a trailing slash. Your identity needs
document/knowledge-base read permissions for retrieval; the local ontology viewer
does not require knowledge-source definition read access. Respect all source-access restrictions.
Queries can incur Search and model charges.

## Current official SDK and installation blocker

Documentation checked on **November 29, 2026**:

- [Entity graph Python walkthrough](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-entity-graph?tabs=python&pivots=python):
  `KnowledgeBaseRetrievalClient.retrieve`, `AzureBlobKnowledgeSourceParams`,
  graph hydration, and inline `KnowledgeSourceGraphOntology`.
- [Topic graph Python walkthrough](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-topic-graph?tabs=python&pivots=python):
  semantic `intents`, minimal reasoning, `SearchIndexKnowledgeSourceParams`,
  and explicit balanced/diverse/none topic overrides. Preview does not
  automatically classify diverse queries, so the UI exposes that choice.
- [Knowledge-base prerequisites](https://learn.microsoft.com/en-us/azure/search/agentic-retrieval-how-to-create-knowledge-base?pivots=python):
  latest preview `azure-search-documents` and `azure-identity`.
- [Official Python preview overview](https://learn.microsoft.com/en-us/python/api/overview/azure/search-documents-readme?view=azure-python-preview):
  **12.2.0b1**, default API **2026-11-01-preview**.

[pyproject.toml](../../pyproject.toml) now declares that specific documented
Search preview source baseline, rather than the older stable Search dependency.
It is **not an admitted package selection or a claim that a future preview is
compatible**. Current docs' public-feed installation command is not executed:
the repository's [package policy](package-policy.md) remains authoritative.
No wheels, installed packages, or SDK source are copied from the reference
project; only its UI interaction patterns informed this implementation.

An approved-feed metadata-only recheck on November 29 found both 12.2.0b1
artifacts still pointing to `ms-feed-25.pkgs.visualstudio.com`, outside the
exact approved artifact path. Neither artifact was downloaded. Proxy upload-time
assertions aren't independently verified original publication evidence.
All direct/transitive versions, non-yanked releases/artifacts, original
publication before **2026-11-19T00:00:00Z**, and every acquisition/redirect hop
must be authentically verified through the exact approved feeds. No public
fallback, local wheels, cache trust, or installation override is provided.

Live bindings fail with `sdk_acquisition_unverified` **before SDK imports,
credentials, or opening the listener**. The existing admission checker has no
trustworthy acquisition verifier; configuration flags cannot override it.
Offline tests verify constructor/composition and HTTP/UI contracts, not installed
SDK types or live Azure behavior. Those remain blocked, not completed.

## Local boundary

The listener is always `127.0.0.1`; no public-host switch is provided.
Host/Origin and browser cross-site checks reject cross-origin/rebinding requests.
There is no CORS or remote asset/CDN dependency. Corpus text is rendered as text,
not HTML; query bodies, responses, credentials, and source URLs are not logged.
Responses use `no-store`. Four concurrent API slots bound work; SDK automatic
retries are disabled and transport/browser timeouts report explicit errors.
Transport timeouts aren't hard cancellation of a cloud retrieval already started.
Successful comparison methods remain visible if another method fails.

This is a **trusted-local operator UI**, not authenticated enterprise hosting.
It does not implement Entra sign-in/OBO or replace the Activity host's access
checks. Do not expose it via tunnels or bind a reverse proxy to it.
