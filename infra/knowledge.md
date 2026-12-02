# Knowledge deployment — guarded LAB673 integration

Inspected **November 25, 2026**, against the exact public
[LAB673 `main/infra`](https://github.com/microsoft/ignite26-LAB673/tree/main/infra).
This is structural/API evidence from mutable `main`, not a pinned release,
admitted dependency or live deployment certification. No source data, PDFs,
snapshots, wheels, sidecars or binary assets were downloaded.

## Actual reference mapping

| Inspected public source | Verified behavior | Repository implementation |
| --- | --- | --- |
| [main.bicep](https://github.com/microsoft/ignite26-LAB673/blob/main/infra/main.bicep), [main.parameters.json](https://github.com/microsoft/ignite26-LAB673/blob/main/infra/main.parameters.json) | Search fixed `westcentralus`, ARM `2026-09-01-preview`, default `serverless`, paid `standard` Knowledge Retrieval independent of SKU. Foundry region separate. Optional graph UAMI off by default; Blob Data Reader and Cognitive Services OpenAI User for live builds. Private Blob `knowledge` container always provisioned by the lab. | `core/search/graph-service.bicep` and `knowledge-config.bicep`, composed through `main.bicep` and `azd.bicep`. Our default remains ordinary basic Search with no paid retrieval plan. No Blob or graph UAMI is provisioned, because live source storage has no approved exception. Existing account/project/ACR and pinned model inputs are preserved. |
| [create-knowledge.py](https://github.com/microsoft/ignite26-LAB673/blob/main/infra/create-knowledge.py) | Loads `.env`, runs `restore-graph-indexes.py --ensure`, propagates failure. Not live extraction. | `scripts.configure_project` adds a separately configured knowledge plan after existing connections/Memory. All knowledge validation/apply refusal occurs **before** tokens and mutations. We never load `.env` or install via a hook. |
| [restore-graph-indexes.py](https://github.com/microsoft/ignite26-LAB673/blob/main/infra/restore-graph-indexes.py) | Validates bundle checksums, ontology, graph profiles, provenance and float32 vectors; SDK `create_index`, `upload_documents`, readback; creates absent resources, rejects conflicts. Native GQL and inline ontology source creation use handwritten `HttpRequest` through SDK `send_request`, not typed SDK operations. | Snapshot is a **blocked modular restore plan**, not an invented `restore_graph` SDK method or copied transport wrapper. No bundle is supplied/admitted here. Ordinary edge uploads do not prove native graph compatibility. |
| [requirements-graph.txt](https://github.com/microsoft/ignite26-LAB673/blob/main/infra/requirements-graph.txt), [requirements.txt](https://github.com/microsoft/ignite26-LAB673/blob/main/infra/requirements.txt) | Graph requirements include infrastructure requirements. Search pin is `12.1.0a20261027002` from a direct `pkgs.dev.azure.com` wheel URL; Identity `1.25.3`, Blob `12.30.0`, dotenv `1.2.2`, requests `2.33.0`, aiohttp `>=3.13.5`. | No requirements copied, selected or installed. A Microsoft-owned host and the reference's feed option do not admit a prohibited direct artifact URL. |
| [infra README](https://github.com/microsoft/ignite26-LAB673/blob/main/infra/README.md), [self deployment](https://github.com/microsoft/ignite26-LAB673/blob/main/deploy_yourself.md), [root README](https://github.com/microsoft/ignite26-LAB673/blob/main/README.md) | Default restores three snapshot indexes plus three domain indexes, two inline-ontology knowledge sources; notebooks create document sources/KBs. Restore uses data API `2026-11-01-preview`, November ontology private preview. No graph-build identity needed. Content Understanding is an existing Foundry account capability used only for maintainer snapshot rebuild, not another resource/model. | No samples, notebook execution, Content Understanding resource, LLM/quota defaults, API keys, automatic installs or cloud hooks transplanted. Operator-controlled azd resources followed by Python configuration remains the common path. |

The [MIT license](https://github.com/microsoft/ignite26-LAB673/blob/main/LICENSE)
was inspected. This implementation does not copy substantial sample code/data.

## Resource composition and consent

`knowledgeSearch` defaults to `{"mode":"disabled"}` in **both** parameter files.
Ordinary `core/search/service.bicep` remains on `2025-05-01`, existing basic/
standard defaults, one replica/partition and disabled semantic search. The
native and ordinary modules are mutually exclusive and target the **same**
explicit `searchServiceName`; there is no second Search/application database.

For a separately approved resource deployment, replace only the
`knowledgeSearch.value` object in the applicable parameter file:

```json
{
  "mode": "native",
  "location": "westcentralus",
  "sku": "serverless",
  "knowledgeRetrieval": "standard",
  "paidPlanApproved": true,
  "modelAccess": false
}
```

Use `infra/azd.parameters.json` for azd; `main.parameters.json` is the standalone
resource-group example. `native` requires an explicit SKU (`serverless`,
`basic`, `standard`, `standard2`, `standard3`), fixed lab region, paid
`standard` plan and literal `true` budget approval. No free-plan or other-region
fallback is offered for this lab-compatible resource profile. This is a bounded
profile, not a claim that all public topic graph services require this region/
plan. Native services omit dedicated replica/partition settings, as the lab
does; serverless must not receive them. Existing deployment SKU/region migration
is **not** guaranteed: use a separately reviewed fresh service/name when needed;
never expect Bicep to move existing regional resources or overwrite data.

The official [ARM schema](https://learn.microsoft.com/en-us/azure/templates/microsoft.search/2026-09-01-preview/searchservices)
verifies `serverless`, `knowledgeRetrieval: free|standard`, managed identities
and region/tier-dependent billing. Search disables local authentication here,
unlike the lab. Native mode has a system identity, no graph UAMI or Blob.
`modelAccess:true` explicitly opts into account-scoped
[Cognitive Services OpenAI User](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/ai-machine-learning#cognitive-services-openai-user)
(`5e0bd9bd-7b93-4f28-af87-19fc36ad61bd`) for Search's identity; it does not select/
deploy a new model. The parent account, not project/deployment, is the documented
model-access scope. Deterministic grants depend on actual account/identity outputs.
Optional `knowledgeSetupPrincipalId`/type grants service-scoped Search Service
Contributor for definitions only. No snapshot uploader or runtime data-write
roles are silently assigned. Existing project-reader/continuation grants
explicitly wait for either Search module.

Outputs `KNOWLEDGE_SEARCH_MODE`, `KNOWLEDGE_SEARCH_SKU`,
`KNOWLEDGE_SEARCH_LOCATION`, `KNOWLEDGE_RETRIEVAL_PLAN`,
`KNOWLEDGE_SEARCH_ARM_API_VERSION`, `KNOWLEDGE_SEARCH_DATA_API_VERSION`
are forwarded through azd and validated by Python for every enabled mode.
Output presence is **not** a live service, private-preview or SKU-availability
check. Budget, regional capacity, model availability, Azure policy, RBAC and
preview enrollment remain operator prerequisites.

## Python phase and supported/blocked modes

`config/knowledge.json` defaults to `{"mode":"disabled"}`. The orchestrator
prevalidates connections, Memory, shared read sources and knowledge, rejects
blocked graph apply, then (only after SDK admission) acquires management,
Foundry and Search audiences before any mutation. It reads existing store/
shared-index schemas first, then configures connections → Memory → missing
empty shared indexes. Knowledge is included in the result; no graph SDK/client,
model call or graph mutation occurs. Ordinary connection/Memory/Search helpers
are source-adopted SDK calls, not admitted or live-verified operations.

`config/deployment.example.json.runtime_sources` is the trusted per-instance
source scope authority used by both local and hosted composition. The default
enables configured shared grounding and local ontology but does **not** enable
native resource modes. Topic read bindings derive only from `mode=topic` with
validated `index_definitions`, plus explicit per-instance `topic_fields`
mapping for id/title/description/parent/level/size matching the exported schema.
Missing exports/mapping leave topic null with a reason. Current snapshot/entity
modes do not supply supported complete source/created-graph definitions: entity
stays null. Different authenticated owner/program boundaries cannot reuse graph
indexes, sources or KBs; two instances of the same boundary can. Runtime checks
actual source/base/index/profile readback separately before querying.
`source_configured_not_live_verified` distinguishes declarations from SDK/image
admission, authorized runtime identity, populated indexes and extracted graphs.
See [the concrete day-one sequence](deployment.md#day-one-memory-and-source-wiring).
Composed index bindings also emit `readIndexNamesJson`/azd environment inputs
for the existing index-scoped Reader RBAC module. Hosted identity discovery
supplies only its genuine service-returned principal; explicit azd re-provision
assigns these Reader roles before readiness. This does not grant graph preview,
create knowledge sources, populate indexes or extract graphs.

| Mode | What actually works offline | What blocks apply |
| --- | --- | --- |
| `disabled` | No-op graph result; shared documents/Memory setup still planned. | No graph apply requested; ordinary SDK setup remains admission-gated. |
| `topic` | Validates names/pool and optional schema exports; emits documented typed-SDK operation plan with source fields, balanced settings and a linked new minimal/extractive KB. | SDK admission/types; actual populated plugin-prepared topic and content indexes; service-readback profile/vectorizer/model authorization and retrieval validation. |
| `snapshot` | Distinct ordered restore contract; accurately identifies Search-only restoration without Blob/model inference. | Authorized bundle and provenance; November private-preview eligibility; no verified admitted typed SDK equivalent for the reference's inline ontology creation and native GQL validation. No restoration runs. |
| `live_entity` | Explicit refusal and application-source classification. | User decision on Blob-source exception **plus** SDK/source/build/model/preview validation and future implementation. No boolean/config bypass enables it. |

Example topic configuration (no content downloaded/generated):

```json
{
  "mode": "topic",
  "content_index": "project-content",
  "topic_index": "project-topics",
  "vector_field": "embedding",
  "content_field": "content",
  "knowledge_source": "project-topic-source",
  "knowledge_base": "project-topic-base",
  "min_diversity_pool_size": 1000
}
```

Optional `index_definitions: {"content": <schema export>, "topic": <schema export>}`
checks the content vector's `topicGraphProfile` → matching
`vectorSearch.topicGraphProfiles.indexName`, `vectorSearchProfile` → profile →
Azure OpenAI vectorizer, positive dimensions and retrievable text. This bounded
planner accepts keyless native Azure OpenAI vectorizers without explicit
`authIdentity`; it neither rewrites schemas nor claims arbitrary vectorizer
support. Exports prove schema consistency only, never population or authentic
live readback. No topic indexes are built by this phase. New task-owned names,
conflict rejection and readback are required before any future SDK mutations.

The complete official [topic Python workflow](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-topic-graph?tabs=python)
uses `SearchIndexClient` get-index/get-source, `SearchIndexKnowledgeSource`,
`SearchIndexKnowledgeSourceParameters`, `SearchIndexFieldReference`,
`BalancedVectorQueryTopicGraph`, `KnowledgeBase`, `KnowledgeSourceReference`,
minimal effort and extractive output. Source/base creation is through
`create_or_update_knowledge_source` / `create_or_update_knowledge_base`, not REST.
`get_knowledge_base` is the planned readback target and still requires admitted
version-specific verification. Plan dictionaries describe documented **wire**
definitions, not instantiated or verified SDK model types. Retrieval belongs
to Agents through `KnowledgeBaseRetrievalClient`; no runtime edits were made.
Topic retrieval is public preview; the lab's inline-ontology sitemap/private
GQL format is a **different** contract, not silently substituted for this path.

The complete official [entity workflow](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-entity-graph?tabs=python)
requires `AzureBlobKnowledgeSource`, explicit ingestion models, constrained
JSON-LD ontology, generated graph/chunk names and completed error-free
synchronization, then a **new** KB with a separately configured query model.
Live Blob is **application-source persistence**, not platform-only storage.
Search-only persistence/private Foundry Memory is the current invariant; no
Blob exception has been approved. After a future explicit decision, native
soft delete before indexing, no Blob versioning, no ADLS Gen2/ACL/sensitivity
ingestion, graph UAMI + Blob Data Reader/OpenAI User, source lifecycle and
representative native traversals must be implemented/verified. A populated
ordinary entity/edge index is not a managed graph.

## SDK admission and honest validation

The [existing 19-package metadata investigation](../docs/04-engineering/package-policy.md#search-graphs-and-memory-follow-up--november-25-2026)
found approved Simple metadata but artifacts/sidecars on
`ms-feed-25.pkgs.visualstudio.com`, outside the **exact**
`https://packagefeedproxy.microsoft.io/pypi/simple` feed. The lab's direct alpha
wheel URL is also prohibited. No dependencies were installed, cached SDKs
reused, extra environments created or packages vendored.

`--apply` for any enabled knowledge mode fails **before** credential acquisition
and before any connection/Memory mutation. Topic/snapshot report
`knowledge_sdk_artifact_admission_blocked`; live entity reports
`knowledge_blob_source_exception_required`. Flags/preview assertions/mock clients
cannot satisfy admission. All direct/transitive/build versions/artifacts require
authentic non-yanked publication **before `2026-11-19T00:00:00Z`**, with exact-feed
metadata and artifact bytes at every redirect. Missing/ambiguous evidence fails
closed. The [KB prerequisites](https://learn.microsoft.com/en-us/azure/search/agentic-retrieval-how-to-create-knowledge-base#prerequisites)
say latest preview, not an admitted numeric SDK floor. Imports/types,
serialization, installed SDK operations, model compatibility and live contracts
remain **unverified**; no SDK migration or successful graph deployment is claimed.

## Operator commands

From the repository root, use the single existing `.venv`/approved package rules
without installation. The local commands below require neither auth nor Azure:

```sh
export PATH=/Users/dennis/.azure/bin:/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
python -m scripts.provision_knowledge --validate-config
bicep build infra/main.bicep --no-restore --stdout >/dev/null
bicep build infra/azd.bicep --no-restore --stdout >/dev/null
python -m unittest discover -s tests -p 'test_knowledge.py'
```

For a **separately authorized** resource deployment, preserve existing explicit
Foundry/model/ACR settings, review the native object in `azd.parameters.json`,
and existing preflight requirements (`AZD_BICEP_TOOL_PATH` must reference the
installed compiler), then use the same operator path:

```sh
azd provision
azd exec python -m scripts.configure_project
# Enabled knowledge currently refuses this before tokens/mutations:
azd exec python -m scripts.configure_project -- --apply
```

No provision/apply commands were executed for this integration. There is no
new apply hook, snapshot package installer, hosted deployment or `.env` writer.
`azd provision --preview` is Azure what-if, **not** an offline/dry-run validation,
so was not used. CLI help, offline plans, actual Bicep compilation and regression
tests prove only these bounded local contracts.

**Unresolved user decision:** approve a narrowly scoped live Blob application-source
exception with retention/deletion/source-access rules, or retain Search-only
and pursue admitted native snapshot/public topic-index paths. Neither choice
unblocks the independent package/preview/schema gates.
