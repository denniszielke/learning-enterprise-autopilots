# Approved package setup

The offline validation commands use only the Python standard library. Production
SDK requirements are declared, not selected/admitted/installed. These settings
select feeds; they do **not** enforce publication age. The
[offline validator](docs/04-engineering/package-policy.md) checks the supported
declarations/configuration separately from acquisition, but never authorizes install.
Do not install packages: trustworthy acquisition verification is not implemented.

## Shell configuration

From the repository root, use a shell-local configuration (no secrets):

```sh
export PYPI_INDEX_URL=https://packagefeedproxy.microsoft.io/pypi/simple
export NPM_INDEX_URL=https://packagefeedproxy.microsoft.io/npm/
unset PIP_EXTRA_INDEX_URL PIP_FIND_LINKS PIP_NO_INDEX
export PIP_CONFIG_FILE="$PWD/pip.conf"
export PIP_INDEX_URL="$PYPI_INDEX_URL"
unset NPM_CONFIG_REGISTRY
export npm_config_registry="$NPM_INDEX_URL"
```

The safe [.env.example](.env.example) records the custom variable names; neither
pip nor npm automatically loads that file. pip understands `PIP_INDEX_URL`, not
`PYPI_INDEX_URL`; npm understands `npm_config_registry` (or `registry` in
[.npmrc](.npmrc)), not `NPM_INDEX_URL`. pip does not automatically discover a
repository [pip.conf](pip.conf): select it using `PIP_CONFIG_FILE` as above.
Clear conflicting environment settings and check other config/CLI overrides,
including scoped npm registries, before package use. Do not print secret-bearing
user/global configuration. These commands do not alter user/global settings.

Use one `.venv` only. With an existing plain `python` executable, create it only
if absent and then activate it:

```sh
test -d .venv || python -m venv .venv
. .venv/bin/activate
python --version
python -m pip --version
```

Do not substitute `python3`, bare `pip`, or another environment. If plain `python`
is unavailable, stop and make an existing supported Python installation's
plain `python` executable available on PATH; do not create a second environment.

## Mandatory package selection rules

- Python: only `https://packagefeedproxy.microsoft.io/pypi/simple`.
- npm: only `https://packagefeedproxy.microsoft.io/npm/`.
- Microsoft owns these feeds; packages can still be authored by third parties.
- No alternate/public feeds, extra-index fallback, direct URL/git/archive
  dependencies, local/vendored external-package bypasses, unapproved lockfile
  artifact URLs, scoped-registry overrides or artifact redirects. Obtain metadata
  and artifacts exclusively through approved feeds; stop if they are unavailable.
  Cached artifacts need validated approved-feed provenance too.
- Public access is blocked, including `pypi.org/simple`, `files.pythonhosted.org`,
  `api.nuget.org` and `nuget.org/api/v2`.
- Allow only publication before `2026-11-19T00:00:00Z` (the entire November 18,
  2026 UTC day is allowed). Reject timestamps at or after that boundary. Fail
  closed on missing/unverifiable evidence or yanked releases, for all direct and
  transitive versions and artifacts.

## Enforcement and future implementation

The required SDK declarations in `pyproject.toml`, unresolved comment-only `constraints.txt`, offline
checker and focused tests reconcile the cutoff and fail-closed policy locally:

```sh
python -m scripts.package_policy
python -m unittest discover -s tests -p 'test_package_policy.py' -v
```

Standard pip/npm settings do not enforce age, yanked handling or all bypass
restrictions. The checker does not intercept installers or inspect user/global/
environment/CLI overrides. JSON evidence checks only asserted consistency,
never actual feed provenance; every nonempty graph is denied even if internally
consistent because authentic acquisition verification is absent.
Valid declarations return `dependencies_declared_acquisition_unverified`, exit 1;
no empty graph or receipt can conceal them. `install_approved` is always false.
No packages are retrieved.

Future implementation and its PRD must preserve reconciliation of checker,
constraints, documentation and tests to the November 18 cutoff, including the
exact UTC boundary, missing/ambiguous evidence and strict yanked failure cases.
Production dependency admission additionally requires a trustworthy acquisition
chain for approved-feed-only metadata/artifacts, all direct/transitive versions,
every artifact and redirect, caches and supported overrides/bypasses.

Infra owns feed settings; Tester owns offline fail-closed validation. Lead owns
scope and technical decisions. See the [bounded contract and limitations](docs/04-engineering/package-policy.md).

## Deployment SDK adoption gate

**Source-adopted; no deployment SDK has been selected, installed or live-validated.** The
[November 30 recheck](docs/04-engineering/package-policy.md#sdk-acquisition-recheck--november-30-2026)
confirmed HTTP 200 approved Simple metadata for projects, Identity, Search and
management Cognitive Services, but all 433 advertised artifact URLs remained
off-feed. No artifacts/sidecars were fetched or packages installed; authoritative
publication evidence, complete graph resolution and a production acquisition
verifier remain missing. The feed operator must repair artifact/core-metadata
delivery and authoritative evidence before acquisition can proceed.
The historical
[November 25 feed investigation](docs/04-engineering/package-policy.md#sdk-feed-investigation--november-25-2026)
found HTTP 200 Simple JSON/HTML for all 18 sample dependency baselines, but all
15,195 advertised artifacts were outside the exact approved Python feed at
`ms-feed-25.pkgs.visualstudio.com`. Their core-metadata sidecars were also
off-feed and were not fetched. Neither package ownership nor asserted upload
dates repair provenance. The manifest declares required SDK API-source baselines,
not eligible/admitted versions; constraints record the unresolved selection;
do not install sample requirements, reuse a host SDK or vendor sample packages.

### What the exact sample actually demonstrates

Source root read:
`/Users/dennis/hack/foundry-samples/samples/python/foundry-autopilot-agent`.
These are source observations, **not verified compatibility with an admitted
SDK**:

- `src/hello_world_a365_agent/requirements.txt` and `pyproject.toml` pin
  `azure-ai-projects==2.4.0` and require `azure-identity>=1.17.0`. The sample
  manifest additionally declares the `hatchling` build backend; those build
  requirements are not covered by counting the 18 requirements baselines.
  `agent.py` also imports OpenAI, so its actual distribution/transitive graph
  must be established from admissible core metadata, not inferred from imports.
- `agent.py:27–32,169–174,191–205` uses async `AIProjectClient` with async Azure
  Identity credentials (`ManagedIdentityCredential`, `DefaultAzureCredential`,
  `AzureCliCredential`) and `get_openai_client()`.
  `agent.py:630–688,750–764` calls `responses.create(**request_args)` and
  `credential.get_token("https://ai.azure.com/.default")` for the Toolbox.
  `agent.py:248–252` closes the OpenAI/project clients and credential.
  This is runtime consumption, not SDK project/tool/Memory provisioning.
- `scripts/setup-toolbox.ps1` uses `azd ai project set` and
  `azd ai toolbox show/create --from-file ./toolbox.yaml`; `toolbox.yaml`
  selects web search and code interpreter. It does not use a Python SDK.
- `scripts/post-provision.ps1` sequences Toolbox setup, session stopping,
  `az acr build`, hosted agent creation and M365 publishing.
  `agent-creation-script.ps1` and `publish-digital-worker.ps1` use PowerShell
  `Invoke-RestMethod` with `2025-11-15-preview`; `stop-agent-sessions.ps1`
  uses REST `v1`. They do not prove SDK operation names or supported signatures.
- `infra/modules/project.bicep` creates the project, model, ACR, scoped identity
  grants and an ARM AppInsights connection. Moving project connections to
  Python is this repository's required split, not behavior copied from the
  sample. The sample source/scripts provide no Memory store provisioning
  call site. The source repository's `LICENSE` is MIT, copyright Microsoft
  Corporation (2025); retain its notice when adapting substantial source.

### Source-adopted deployment SDKs, runtime admission blocked

Deployment apply now uses genuine official async SDK operations, not legacy
REST or SDK labels around HTTP. Required API-source declarations are projects
>=2.11.0, Identity >=1.25.1, management Cognitive Services >=13.7.0 and Search
>=11.6.0. These are **not admitted selections**. Installation, actual SDK imports,
serialization/interoperability and live deployment remain blocked.

| Entry point | Source-adopted behavior | Remaining validation gate |
| --- | --- | --- |
| `scripts/deployment_auth.py`, `scripts/deployment_sdk.py` | Actual subscription-scoped async AzureCliCredential, preacquired scoped audiences, shared deadline and bounded cleanup | Real repository admission before official import/client/token; no receipt/boolean/cache bypass. Identity 1.25.1 proves subscription keyword; 1.17.0 does not. |
| `scripts/deployment_preflight.py` | Offline configuration and installed compiler checks | Preserve this non-authenticating/non-installing gate; a pass does not admit dependencies or verify SDK compatibility. |
| `scripts/configure_project.py` | Prevalidates connections/Memory/knowledge before any authentication, then composes both SDK phases in one lifecycle | Graph prerequisite refusal precedes admission and all mutations; explicit `--apply`, no legacy transport execution. |
| `scripts/provision_connections.py` | CognitiveServicesManagementClient `projects.get`, `project_connections.get/create` with typed ManagedIdentity/ACR and AAD/Search properties; PUT replacement/readback | Management 13.7.0 source proves create/get/update/list; AIProjectClient's connections only get/list. No secrets/shared users, wildcard tenant or broad enumeration. Toolbox/hosted registration not implemented. |
| `scripts/provision_memory.py` | AIProjectClient.beta.memory_stores `get/create`, typed default definition/options, timedelta TTL and aware datetime readback | Projects 2.11.0 source proves exact types. Existing TTL/model drift fails, never description-update masquerading as TTL migration. |
| `scripts/provision_search.py` | SearchIndexClient `get_index/create_index`, actual SearchIndex/SearchField models, create-only POST/readback | Search 11.6.0 source proves ordinary `2025-09-01` POST semantics and hidden/retrievable conversion; conflicts never overwrite/retry. No graph support claim. |

Source references and exact operator entrypoints are in
[application deployment](infra/application.md#infrastructure-and-sdk-operation-ownership).
Focused tests exercise source-grounded call contracts with minimal mocks, not
fake SDK packages. They do not verify SDK imports, serialization, operation
compatibility, service availability or live success.
Do not execute `--apply` as part of resolving package admission.

After the feed exposes admissible artifacts/core metadata, Tester must verify
the complete direct/transitive/build graph and every selected artifact against
the cutoff/yanked/provenance rules before installation.
Then Infra must validate actual SDK imports/signatures and offline serialized
operations. Live tests require separate authorization. No candidate or
latest-observed version in the feed report is an approved selection.

Throughout migration, azd+Bicep retain resource/model/ACR/identity/scoped-RBAC
ownership; Python retains project/tool connections, Memory initialization and
Search index setup. Keep Search as the only application persistence with the
private Foundry Memory exception, keyless connections, explicit setup versus
runtime permissions, conflict rejection and confirmed readback. Registry
provisioning is not image publishing or hosted-agent deployment.

### Authoritative Memory and Search SDK contracts (November 25, 2026)

The complete Python examples, including their remaining paginated sections,
were read in these user-specified sources:

- [Foundry Memory usage](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/memory-usage?pivots=python).
- [Search entity graph](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-entity-graph?tabs=python).
- [Search topic graph](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-topic-graph?tabs=python).
- Both Search articles link to [knowledge-base SDK prerequisites](https://learn.microsoft.com/en-us/azure/search/agentic-retrieval-how-to-create-knowledge-base#prerequisites),
  which say **latest preview**; **numeric minimum not stated**.
  `azure-search-documents==12.2.0b1` is the latest feed observation recorded in
  [package-policy evidence](docs/04-engineering/package-policy.md#search-graphs-and-memory-follow-up--november-25-2026),
  not a documented minimum or feature floor. The previously cited
  [official Python SDK changelog](https://github.com/Azure/azure-sdk-for-python/blob/main/sdk/search/azure-search-documents/CHANGELOG.md#1220b1-2026-11-14)
  has no independently verified version-specific support evidence here.
  Actual SDK API compatibility remains **unverified**, with no admitted selection.
- The [Search Python SDK reference](https://learn.microsoft.com/en-us/python/api/overview/azure/search-documents-readme)
  describes ordinary index/document operations. Its `12.1.0` GA build defaults
  to `2026-10-01` and explicitly excludes preview-only features; ordinary index
  support is not evidence of entity/topic graph support.
- [Blob prerequisites](https://learn.microsoft.com/en-us/azure/search/agentic-knowledge-source-how-to-blob#prerequisites)
  and knowledge-base prerequisites supply ingestion/model identity requirements.
  The entity-graph article's narrower restrictions take precedence over the
  general Blob article's ADLS/permission-ingestion capabilities.

Read documentation as API evidence only. Do **not** execute its public-feed
installation commands or follow its package links for metadata acquisition.
An unverified changelog citation is not approved-feed artifact,
core-metadata, publication or unyanked evidence. Tester must separately admit
the exact selected SDK and complete dependency/build graph. Memory documents
`azure-ai-projects>=2.3.0`; this does not establish compatibility of the sample's
`2.4.0` pin with every example, especially the latest TTL/item/command schema.
Versioned public source now proves the deployment model types/signatures below;
actual installed SDK imports and compatible serialization remain unverified.

#### Memory provisioning versus runtime

The documented Python administration surface is
`azure.ai.projects.AIProjectClient` with
`azure.identity.DefaultAzureCredential`, and
`azure.ai.projects.models.MemoryStoreDefaultDefinition` /
`MemoryStoreDefaultOptions`. Create through
`project_client.beta.memory_stores.create(name=..., definition=...,
description=...)`, not a homemade route. The definition requires deployment
names in `chat_model` and `embedding_model`; options include
`user_profile_enabled`, `chat_summary_enabled`, `procedural_memory_enabled`,
`default_ttl_seconds` and `user_profile_details`. The Python TTL example supplies
`datetime.timedelta(days=30)` while the documented wire TTL is seconds. Verify
actual admitted-version option types/serialization rather than passing the
legacy integer dictionary unchanged.

The article's Memory REST examples specify `2025-11-15-preview`, while its
agent examples use `v1`; this is not evidence that the repository's legacy
Memory `v1` plus `MemoryStores=V1Preview` header implements the latest schema.
Both Search graph articles require `2026-11-01-preview` service support.

The article demonstrates store `update(name=..., description=...)`, `list()`
and `delete(...)`. Projects 2.11.0 versioned source separately proves
`get(name)` → `MemoryStoreDetails`, with aware datetime timestamps and timedelta
TTL. The implementation now uses this SDK read/check/create/readback workflow.
Creation-time options are not generally
mutable through the documented description update. TTL applies only to stores
created after TTL support, resets on update/consolidation, and `0` means no
expiration. Never claim an existing legacy store gained TTL because validation
or a description update passed.

Runtime remains Agents-owned: documented models are `MemorySearchPreviewTool`,
`PromptAgentDefinition` and `MemorySearchOptions` in `azure.ai.projects.models`.
The article shows `agents.create_version`, `get_openai_client()` and Responses;
`beta.memory_stores.begin_update_memories(...).result()` with optional
`previous_update_id`, `search_memories`, `create_memory`, `get_memory`,
`list_memories`, `update_memory`, `delete_memory`, and `delete_scope`.
Latest search output is `memories`, not legacy `results`; direct
remember/forget returns `memory_command_call` items and does not bypass TTL.
Low-level calls require explicit trusted scope; automatic user-ID resolution
belongs to the memory tool, not provisioning.

#### Search ordinary indexes and continuation

Source-grounded continuation setup now calls the async
`azure.search.documents.indexes.aio.SearchIndexClient` and models
`SearchIndex` / `SearchField` from `azure.search.documents.indexes.models`,
with import/execution admission-gated. The SDK reference demonstrates
`create_index`; the graph articles demonstrate `get_index`.
Preserve creation-only behavior, conflict rejection and confirmed readback;
verify admitted conditional-create semantics before using an update operation.
The continuation index remains four nonsearchable, retrievable `Edm.String`
fields (`id` key, `scope`, `response_id`, `policy`), not a graph.
Ordinary shared content/entity/edge documents require their own approved
schemas; `SearchClient` document upload/merge/get/search operations and pageable
results do not turn them into managed graph resources. Runtime document/query
calls remain Agents-owned.

#### Actual entity-graph knowledge source

The entity Python example imports from
`azure.search.documents.indexes.models`:
`AzureBlobKnowledgeSource`, `AzureBlobKnowledgeSourceParameters`,
`AzureOpenAIVectorizerParameters`, `KnowledgeBaseAzureOpenAIModel`,
`KnowledgeSourceContentExtractionMode`,
`KnowledgeSourceGraphExtractionParameters`, and
**`KnowledgeSourceGraphOntology`** (not an invented `GraphOntology` alias).
It imports `KnowledgeSourceAzureOpenAIVectorizer` and
`KnowledgeSourceIngestionParameters` from
`azure.search.documents.knowledgebases.models`.

The request uses minimal content extraction, disabled image verbalization,
explicit ingestion chat/embedding models, a graph name, and an inline ontology
whose `value` is the constrained JSON-LD document serialized as a JSON string.
`AzureBlobKnowledgeSourceParameters` contains keyless
`connection_string="ResourceId=<storage-resource-id>"`, `container_name`,
`ingestion_parameters` and `graph_extraction`. Submit the
`AzureBlobKnowledgeSource` through
`SearchIndexClient.create_or_update_knowledge_source`, then verify readback,
generated resources and extraction separately. A returned definition alone is
not provision success: `createdResources.graphIndex` may appear later;
`createdResources.index` identifies source chunks. Generated data source,
indexer, skillset, chunk index and graph index are source-owned.

Wait for synchronization end time, no current synchronization and zero failed
item updates; inspect errors and generated indexer status. An `active` source
is not completed extraction; `triplesWritten` is synchronization writes, not
total graph size. Verify representative relationships; empty results do not
prove successful extraction. Source deletion removes generated Search
resources, not the input blobs.

Create a **new** `KnowledgeBase` referencing `KnowledgeSourceReference` through
`SearchIndexClient.create_or_update_knowledge_base`; existing KBs cannot be
converted to entity graph retrieval. Configure the KB's model separately from
ingestion, even when reusing a deployment. The example uses `gpt-5.6-luna`,
low reasoning and extractive output. Retrieval is a separate
`azure.search.documents.knowledgebases.KnowledgeBaseRetrievalClient.retrieve`
operation, with `AzureBlobKnowledgeSourceParams`, `AgentRuntimeGraphParams`,
`AgentRuntimeGraphProvenanceParams`, `AgentRuntimeGraphHydrateDocumentsParams`,
`KnowledgeBaseMessage`, `KnowledgeBaseMessageTextContent` and
`KnowledgeBaseRetrievalRequest` in `knowledgebases.models`.
Direct GQL uses `SearchClient.graph(gql=...)` and
`GraphQueryProvenanceParameters` /
`GraphQueryProvenanceHydrateDocumentsParameters` in `documents.models`.
Neither retrieval path is a provisioning substitute.

#### Actual topic-graph knowledge source

The topic example imports `SearchIndexFieldReference`,
`SearchIndexKnowledgeSource` and `SearchIndexKnowledgeSourceParameters` from
`azure.search.documents.indexes.models`, and
`BalancedVectorQueryTopicGraph` from `azure.search.documents.models`.
Create the source through `SearchIndexClient.create_or_update_knowledge_source`
with explicit `search_index_name`, vector `search_fields`, returned
`source_data_fields`, `results_processing="none"` and
`topic_graph=BalancedVectorQueryTopicGraph(min_diversity_pool_size=1000)`;
read back through `get_knowledge_source`.

This requires **already populated** content and plugin-prepared topic indexes
on the same service. Inspect both with `get_index`, the content vector field's
`topicGraphProfile`, matching `vectorSearch.topicGraphProfiles[].indexName`,
vector-search profile and string-input vectorizer. Do not replace those index
definitions or synthesize a topic index from ordinary edge documents.
Verify the admitted SDK's topic-profile model and serialization separately.

Attach a task-owned KB through `KnowledgeBase` / `KnowledgeSourceReference`;
minimal reasoning and extractive output need no query model in this example.
Runtime retrieval uses `KnowledgeBaseRetrievalClient.retrieve` with
`KnowledgeBaseRetrievalRequest`, `KnowledgeRetrievalSemanticIntent`,
`SearchIndexKnowledgeSourceParams`, `KnowledgeRetrievalMinimalReasoningEffort`
and `KnowledgeRetrievalOutputMode` from `knowledgebases.models`.
Request-only overrides use `DiverseVectorQueryTopicGraph` or
`NoneVectorQueryTopicGraph` in `documents.models`.
Balanced fixes diversity at `0.2` and must omit `diversity_factor`; diverse
allows `0..1`; pool size is `250..10000`. None disables sampling and must omit
both tuning fields. Preview does not automatically recognize diverse queries.

#### Current prerequisite gaps and capability boundary

| Capability | Documented support | Repository status / blocker |
| --- | --- | --- |
| Memory administration | `AIProjectClient.beta.memory_stores` with latest options | Source-adopted projects 2.11.0 create/get/typed TTL/readback. Imports, serialization and live compatibility unverified; admission blocked. |
| Ordinary Search/continuation setup | Official index SDK operations | Source-adopted Search 11.6.0 typed create-only POST/readback, admission gated. No managed graph created. |
| Entity graph setup | November preview Blob knowledge source and new KB | No Blob source/container, ontology, graph/KB definitions or extraction verification. Requires an explicit architecture exception before any source storage is added. |
| Topic graph setup | November preview search-index source | No populated content/topic indexes, vectorizer/topic binding or KB/source definitions. Ordinary edges are not a topic graph. |
| Project/ACR/Search connections | Existing keyless management contracts | Source-adopted management 13.7.0 typed project connection GET/PUT/readback. Project client is read-only; Toolbox/hosted configuration still not authorized/implemented. |

Entity ingestion needs a text Blob container, native soft delete enabled
**before first indexing**, and **versioning disabled**; no ADLS Gen2, ACL or
sensitivity-label ingestion in this workflow. That application-source Blob
content violates the current Search-only persistence invariant. It is not
platform-only storage. Escalate the exception to Lead/Agents without adding
storage or silently relaxing the invariant.

Current Bicep deploys `memory-chat` and `memory-embedding`; its parameter sample
chooses `gpt-4.1-mini` and `text-embedding-3-small`. Memory docs suggest `gpt-5.2`;
entity docs recommend `gpt-5.6-luna`. These examples do not prove compatibility
of the current chat model/region/version/SKU/quota. Verify supported deployments
and model endpoints; do not silently repin models. Graph KB query-model
configuration is currently absent. Bicep enables project managed identity and
grants parent-account Foundry User for Memory, but the Search service has no
managed identity or Search-to-model/storage grants. Project-to-Search read
access is not Search-to-Foundry model access. Blob prerequisites distinguish
Storage Blob Data Reader, Cognitive Services User extraction access and
Cognitive Services OpenAI User on the model's parent resource. Setup and
retrieval caller permissions must be independently validated.

Keep azd+Bicep responsible for resources/models/ACR/identities/scoped RBAC,
and Python responsible for data-plane setup. Current dry-run entrypoints remain
usable and unchanged. No `--apply`, storage addition, SDK install/import check
against host packages, or false completed migration is authorized by this
documentation. Offline deployment tests verify only existing contracts.
