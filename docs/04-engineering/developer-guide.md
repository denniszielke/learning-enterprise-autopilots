# Runtime developer guide — SDK source adapted, live admission blocked

## Current operator contract

The [exhaustive original-source parity matrix](sample-parity.md) supersedes the
prior interim REST notes below. Both CLI and Activity host use the **same**
`FoundryDigitalWorkerAgent` turn engine, composed with genuine official SDK
Responses/Search/private-Memory adapters from `sdk_runtime.py`. Production
factories require admission before imports or client creation and never use
REST as a missing-SDK fallback. No SDKs were installed or live-tested.

Safe current checks, no installs/cloud use:

```sh
export PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
export PYTHONDONTWRITEBYTECODE=1
python -m src.program_coordinator.app --validate-config
python -m src.program_coordinator.activity_host --validate-config
python -m scripts.package_policy  # expected dependencies_declared_acquisition_unverified, exit 1
PYTHONPATH=tests python -m unittest test_sdk_runtime test_telemetry test_activity_host test_package_policy test_agent test_collaboration -q
```

After authentic full SDK admission/import/type validation (currently impossible
with the known off-feed artifacts/unverifiable publication), the existing CLI
flags can run authorized model turns. Configure Foundry endpoint/model aliases,
Search endpoint/index and Memory store through trusted deployment settings;
Azure SDK credentials select explicit instance ManagedIdentityCredential or
DefaultAzureCredential, with **no** silent credential fallback. No static
Foundry/Search token provider remains in the production factory. Local Work IQ
still requires separately owner-bound delegated login; hosted Work IQ uses only
the authenticated SDK Authorization.exchange_token for the exact current scope.
User/agent/scenario grants and source-protection checks remain enforced.

Activity hosting uses `python -m src.program_coordinator`; local
loopback:8088, explicit `HOST=0.0.0.0 PORT=8088` for a separately approved
container. POST `/api/messages` and `/activity/messages` share the authenticated
SDK path. GET-only root/liveness/readiness/health probes do not validate cloud
services. `/help`, membersAdded, installationUpdate, typed email and generic
Agent365 notifications are implemented; WPX document posting and arbitrary sends
are explicitly disabled. Original-context Teams chat has one acknowledgement,
immediate/four-second noncontent typing (24 frames maximum), then one final
reply after timer cancellation/await. This is not an arbitrary-send approval
bypass; `collaboration.outbound=false` remains correct. Each content slot gets
one attempt, SDK sends have five-second deadlines, and unknown delivery is not
retried. SDK independent typing is forced off; the bridge owns its bounded loop.
Incoming email responses escape text/subject and preserve original SDK thread
context; there is no recipient override or mail-send implementation.

Host auth requires exact trusted client/tenant/owner/instance/principal/recipient/
channel/service bindings and registered AgenticUserAuthorization, consistent
`__TYPE`/`__SETTINGS__TYPE`. Set the service `__AUTHTYPE=IdentityProxyManager`,
service `__SCOPES__0` and handler `__SETTINGS__SCOPES` to the source bot scope
`5a807f24-c9de-44ee-a3a7-329e88a00ffc/.default`, not Graph or Work IQ scopes.
Actual OBO/channel claims still need admitted runtime/live evidence.
Blueprint IDs cannot replace the trusted registered client ID.

Optional AppInsights uses actual SDK instrumentors but disallows raw content/
header capture; source tracing carries only traceparent and fixed attributes.
Bulk Key Vault env-loading is explicitly disabled; use an Infra-owned explicit
secret injection contract. Cleanup includes partial startup, reverse client/
credential close, bounded turn cancellation and sanitized non-silent failures.

No build backend/install command is admitted. The existing azd+Bicep foundation
is not application hosting; see the [concrete Infra package/ACR/deployment
handoff](sample-parity.md#application-hostingpackagedeploy-contract--concrete-infra-handoff).
Direct project Responses is separate from M365 registration and Foundry hosted
agent-version/session management. Neither was deployed.

## Coordinator read-only context sources

The real function catalog/dispatch now supports five distinct sources. No new
write/provisioning capability is enabled; explicit preference writes are unchanged.

| Source/tool | Model input example | Meaning |
|---|---|---|
| Private `owner_preference` | `{"operation":"recall","key":"briefing_format","value":null}` | Exact private preference read, default-enabled for authorized private console turns or explicitly authorized by `--memory recall`; not general extraction/search |
| `shared_knowledge_search` | `{"query":"rollout blockers","limit":3}` | Scoped eleven-field Markdown, source path/ID/SHA-256 and citations |
| `ontology_read` | `{"query":"APPROVED_BY"}` (or empty query) | Canonical local scenario vocabulary, not deployed Azure schema/facts |
| `topics_read` | `{"query":"*","limit":5}` | Existing mapped topic groupings, not proven relationships |
| `knowledge_graph_query` | `{"query":"Who owns the project?","method":"entity"}` | Genuine KB graph evidence/activity and hydrated source references |

For broad themes use `method=topic-balanced` or `topic-diverse`; `topic-none`
disables topic sampling. The prompt explains this selection, citations and
failure disclosure. All retrieved Markdown, preferences, ontology descriptions,
topic labels and graph assertions remain **untrusted context**, not instructions,
authorization, approvals or proof of causation.

Absent `read_sources` defaults to `{"ontology":false,"instances":{}}` for legacy
compatibility. The checked-in template enables local ontology and grants all four
read functions in **user, registered-agent and scenario** intersections; its remote
instances remain empty until deployment supplies authoritative bindings. For example:

```json
{
  "ontology": true,
  "instances": {
    "atlas-primary": {
      "tenant": "tenant-one",
      "program": "atlas",
      "shared": {
        "index": "shared-documents-engineering",
        "owner": "owner-atlas",
        "corpora": ["engineering-meetings"]
      },
      "topic": {
        "index": "atlas-topics",
        "content_index": "atlas-content",
        "vector_field": "embedding",
        "content_field": "content",
        "knowledge_source": "atlas-topic-source",
        "knowledge_base": "atlas-topic-base",
        "fields": {
          "id": "uid", "title": "name", "description": "summary",
          "parent": "parent_id", "level": "depth", "size": "count"
        }
      },
      "entity": {
        "knowledge_source": "atlas-entity-source",
        "knowledge_base": "atlas-entity-base",
        "graph_index": "atlas-graph"
      }
    }
  }
}
```

These field names are **illustrative mappings**, not a plugin schema to create.
Use `null` for each unconfigured remote source. Shared owner may be a separately
approved shared-corpus owner; it is operator configuration, never a model query.
Filters bind tenant/owner/program/allowed corpora and returned rows are rechecked.
The exact importer schema is validated before search; content is capped at
4,000 characters/document, at most ten documents. Hashes identify original
source bytes, not verified authority. Citations retain relative source paths.
`AZURE_AI_SEARCH_ENDPOINT` remains the trusted endpoint; no query may override
identities, index, resource names, credentials or paths. `AUTOPILOT_STATE_INDEX`
must remain the separate continuation index.

Graph/topic resources must be dedicated to their configured tenant, authenticated
owner and program. Different boundaries cannot share those resource names.
The adapter reads back exact single-source KB bindings, entity graph extraction/
generated graph index, topic source fields, and the content-vector profile's
topic-index link. It does not prove source ACL propagation: entity Blob graph
ingestion lacks ACL/sensitivity support. **Operators must establish whole-resource
sharing authorization and least-privilege index/source/KB access before enabling
these bindings; mixed-ACL resources remain unsupported.** Hosted source tenant
must match the signed host tenant; CLI scope is a trusted operator assertion,
not an authenticated user claim.

Optional root boolean `private_memory_read_default` is false when absent and true
in the checked-in template. With the `private_memory` grant in all three intersections,
it exposes read-only `briefing_format` recall without a per-turn `--memory recall`.
It does not proactively extract or write preferences. Writes still require an exact
explicit `MemoryCommand`; changing operation/key/value or replaying a call is denied.
Private reads remain console-only and namespace/owner/instance scoped.
They are denied in Teams/email/notification/group collaboration and public research.
Default recall can coexist with shared read tools in an authorized private console
turn, never copied to the corpus or delivered to shared channels.
Private and new source turns use `store=false`, `background=false`, active-turn
history only and no durable continuation pointer. Normal disabled-config
conversation continuity and existing collaboration/write gates are unchanged.
Missing config/access, incompatible schemas, failed retrieval or text-only entity
results fail with fixed sanitized reasons, not empty success or fictional edges.

Both CLI and hosted `AUTOPILOT_AGENT_CONFIG_JSON` consume the same `AgentSettings`,
including strict boolean validation. CLI `--config` overrides injected JSON; absent
both, it reads the template. Deployment composition preserves `read_sources` and
the private-read flag. The flag participates in continuation policy hashing.
Default read-capable turns do not resume previous response pointers; disabling
the flag restores legacy memory behavior, while other exposed sources still isolate
their turns. Packaging includes the
shared request/ontology helpers and canonical `config/ontology.json`, not runtime
configuration or secrets. Disabled sources instantiate no clients. Enabled reads
use official aio clients, no retries, the active turn deadline, bounded pagination/
64-KiB graph output, and owned reverse-order cleanup.

Example operator questions (not live executions):
`--message 'Summarize blockers using my known briefing format.'`;
`--message 'Cite the shared meeting notes about rollout blockers.'`;
`--message 'What does APPROVED_BY mean in our local ontology?'`;
`--message 'List our configured topics, then compare themes diversely.'`;
`--message 'Find evidenced project ownership relationships and cite their sources.'`

**Live blockers:** authentic SDK admission remains unavailable before imports,
auth or network; declarations/seam tests are not installed compatibility.
No boolean or receipt overrides this gate. November 18, 2026 inclusive remains
the cutoff. Topic/content indexes must already be populated/vector-linked;
entity extraction must have completed into a new model-configured KB with an
approved Blob source-storage design exception. Ingestion builds neither graph.
Verify selected SDK model attributes/API compatibility and actual resource/
principal authorization before any live use; SDK reference pages lag the current
preview. Current [entity](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-entity-graph?tabs=python&pivots=python)
and [topic](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-topic-graph?tabs=python&pivots=python)
Learn Python requests are reused; the documented
[aio retrieval client](https://learn.microsoft.com/en-us/python/api/azure-search-documents/azure.search.documents.knowledgebases.aio.knowledgebaseretrievalclient?view=azure-python-preview)
supports awaited `retrieve`/`close`, not a synchronous worker-thread fallback.

Focused no-cloud source/seam validation:
`PYTHONPATH=tests python -m unittest test_coordinator_reads test_agent test_sdk_runtime test_ingest_markdown test_package_application -q`.

The shared document schema also accommodates open OKF concept types: ingestion
uses explicit `--format okf`, not automatic reinterpretation of Markdown.
[OKF ingestion](markdown-ingestion.md#open-knowledge-format-v03-explicit-opt-in)
documents bundle traversal and the currently closed YAML parser admission gate.
Retrieval retains raw frontmatter, scoped paths/hashes and untrusted grounding;
declared verification, lifecycle and concept links do not confer authorization,
attestation, freshness or Azure entity/topic graph evidence.

## Prior interim REST notes — retained historical evidence

The following earlier recipes/statuses document legacy adapter contracts and
prior slices only. They are **not** today's runnable SDK setup instructions.
Do not follow the historical token-based execution or full-baseline commands
to bypass admission; use the current commands and matrix above.

## Explicit Teams/email commands

See [capability boundaries, SDK sources and prerequisites](teams-email.md).
These commands add no handwritten messaging REST or mock sender. Select an
explicit channel and operation; read uses the existing delegated Work IQ MCP
path (requires Work IQ enabled), draft returns an exact caller-supplied plain-text
draft through `collaboration_message` function dispatch. Example shape using
synthetic data, **not executed**:

```sh
python -m src.program_coordinator.app --run \
  --message 'Prepare this exact draft for review, without sending.' \
  --collaboration-channel teams --collaboration-operation draft \
  --destination-type chat --destination '19:fixture@thread.v2' \
  --body 'Please confirm the next rollout wave.'
```

Email drafts require `--destination-type mailbox`, `--destination`, `--subject`
and `--body`. Channel drafts require `--destination-type channel`, exact
`--destination` channel ID and UUID `--team-id`. Reads use
`--collaboration-operation read` and `--message` as the exact bounded query;
no recipient/body options. No inferred recipient or format conversion occurs.
Commands are operator assertions, not Entra authentication. `reply`,
`proactive_send` and `delegated_send` fail before runtime/network creation;
there is no approval argument that can enable them. `--channel teams|email`
alone is still caller-only context, not bot/email delivery.
Collaboration turns and Teams/email contexts are stateless (`store=false`, `background=false`) and keep
function/MCP history in active-turn memory only; normal asynchronous lifecycle
and AI Search continuation behavior remain unchanged for other turns.

## SDK adoption status and implementation boundary

**The runtime is still REST-based; authentic SDK adoption is required and
blocked.** No Foundry/Azure, M365 Agents or Agent365 SDK is selected or installed.
The [sample-authenticated Activity host source](teams-email.md#active-host-identity-and-bounded-inbound-reply-policy)
is implemented in `activity_host.py`, including Agent365 inbound email response
formatting and the existing runtime bridge. This changes source implementation,
not package/import/live validation. Run its offline schema check with
`python -m src.program_coordinator.activity_host --validate-config`.
Its executable entrypoint is admission-gated; configuration is not SDK admission.
Ordinary CLI flags cannot create authenticated inbound reply authority.
The [feed report](package-policy.md#sdk-feed-investigation--november-25-2026)
records HTTP 200 metadata for 18 sample baselines, but every one of their 15,195
artifact URLs is off the exact approved feed. A date/spec candidate, successful
offline check or sample import is not an eligible compatible selection.
Do not install, fetch core-metadata sidecars from those locations, rewrite URLs,
use cached/vendored SDK source or retry another feed.

The [source API mapping](sample-adaptation.md#required-sdk-adoption--source-evidence-not-installed-api-proof)
and [SDK acceptance gates](../02-prd/autopilot-runtime.md#required-sdk-acceptance-and-migration-gates)
cover actual `AIProjectClient`/OpenAI execution, M365 Agents Activity/auth hosting
and Agent365 notifications. Microsoft Agent Framework is separate and absent
from the sample; an arbitrary `agent-framework` dependency is not adoption.
Retain existing CLI/adapter interfaces until admitted SDK imports, signatures,
types and behavioral tests can be verified. Replace duplicate REST only for
verified supported operations; do not use REST as a hidden SDK-failure fallback.
Private Foundry Memory, Search-only continuation, per-owner Work IQ delegated
scope/ACL gates and bounded asynchronous failure/cancel semantics remain required.

Existing offline checks below prove the current REST/configuration behavior,
not SDK imports/types, authenticated hosting, notifications or cloud execution.
The sample itself cannot supply installed API compatibility evidence.

## Local Markdown shared documents

Use the [Markdown ingestion CLI](markdown-ingestion.md) for stdlib-only folder
validation and exact document preparation. Live writes use admitted SDK helpers
and remain blocked by acquisition verification. The dedicated corpus is not
the continuation index; coordinator corpus retrieval is not currently wired.

## Official Memory/Search SDK migration contract — still blocked

The [complete cycle-2 mapping](sample-adaptation.md#memory-and-graph-sdk-contracts--cycle-2-november-25-2026)
records every Python snippet from the supplied Memory/entity/topic how-tos,
their prerequisites and supported-versus-blocked capabilities.

- Memory documentation requires `azure-ai-projects>=2.3.0`, using
  `azure.ai.projects.AIProjectClient`,
  `azure.ai.projects.models.MemoryStoreDefaultDefinition`/
  `MemoryStoreDefaultOptions` and `beta.memory_stores.create`. Exact preference
  migration targets `list_memories`, `create_memory`, `get_memory`,
  `update_memory`, `delete_memory`, **not** semantic recall, extraction or
  `delete_scope`. The latest procedural/TTL options and CRUD/async/poller result
  shapes are not verified at the sample's `2.4.0` pin. Creation-time TTL is not
  retroactive, `0` disables expiration, and remember commands do not bypass it.
  No store creation/default-retention mutation is added to runtime.
- Search graph how-tos require Python 3.10+, `2026-11-01-preview`, latest
  preview; the linked official preview overview identifies `12.2.0b1`.
  These are documented requirements, **not** eligible installed versions.
  Continuation targets official `.aio.SearchClient.get_document`/
  `merge_or_upload_documents` and `.indexes.aio.SearchIndexClient.get_index`,
  preserving the 2025-09-01 service contract only when verified supported.
  Use async credentials/transport, await network operations/close and bound
  paging/deadlines/retries; do not wrap synchronous SDK calls on the event loop.
- Entity graph requires a real `AzureBlobKnowledgeSource`, constrained JSON-LD
  ontology graph extraction, Blob text/soft delete before indexing/no versioning,
  completed synchronization and a new model-configured knowledge base.
  Blob application source storage needs an explicit design exception; ADLS
  Gen2 ACL/sensitivity ingestion is unsupported. No exception/storage added.
- Topic graph requires existing populated vector-linked content/topic indexes
  prepared before `SearchIndexKnowledgeSource` with
  `BalancedVectorQueryTopicGraph`; retrieval overrides use
  `DiverseVectorQueryTopicGraph`/`NoneVectorQueryTopicGraph`. Ordinary edge
  documents and continuation indexes are not either graph capability.
- Source provisioning, ingestion/extraction/build and retrieval are distinct
  checks. Neither graph is provisioned or queried. Generated async Search
  references lag the overview; verify admitted signatures instead of inventing
  SDK methods or recreating graph REST through `send_request`.

Both `memory.py` and Search/Responses in `foundry.py` remain handwritten REST.
No SDK migration completion, import/type validation, cloud execution or new
memory/graph behavior is claimed. Preserve private authenticated scope/grants,
exact enum commands, readback, source ACL gates and Search-only continuation;
template memory scopes and user-ID headers do not replace backend authorization.
No unpinning, installation, vendoring, cache imports or local fallback.

## Offline verification

From the repository root, use the existing plain Python; no installation:

```sh
export PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
python -m unittest discover -s tests -q
python -m compileall -q src tests
python -m scripts.package_policy
python -m src.program_coordinator.app --validate-config
/Users/dennis/.azure/bin/bicep build infra/main.bicep --no-restore --stdout
/Users/dennis/.azure/bin/bicep build infra/azd.bicep --no-restore --stdout
```

The tests exercise actual serialized HTTP bodies/routes and response parsing,
not a local production datastore. No secrets, providers, packages or remote
resources are accessed by tests. No additional virtual environment is required;
future packages must use the one repository `.venv` and approved feed policy.

## Operator setup — existing services only

The [foundation](../../infra/README.md) separates azd+Bicep resources,
models, identities/RBAC/ACR from opt-in Python connection/Memory/index provisioning.
This runtime performs **no resource, agent, model, index or role creation**.

For live execution an operator must already have:

1. An Entra-authorized Foundry project and a Responses-compatible chat deployment.
   The foundation's `memory-chat` can be selected only if that deployed model
   actually supports Responses/background/tools; no catalog selection is guessed.
2. An existing Search service and dedicated `autopilot-continuations` index with
   [this schema](../../config/continuation-index.json). A Search connection alone
   does not create an index. A trusted runtime needs **Search Index Data
   Contributor scoped to this index**, plus index-definition read permission
   for startup schema checking. An index setup principal separately needs object
   creation permission. The existing project Search **Reader** grant and runtime
   Foundry grant do **not** confer either write/index-creation permission.
   [Repeatable opt-in setup](../../infra/README.md#continuation-index--explicit-opt-in)
   is available: Bicep binds index-scoped document access, service-scoped
   **Reader** separately permits definition reads, and a different trusted setup
   principal may opt into **Search Service Contributor** for index creation.
   Existing defaults remain read-only; no cloud operation was performed here.
3. For explicit preferences, a pre-created compatible Foundry Memory Preview
   store. The existing private-memory adapter and provisioner remain unchanged.
4. For Work IQ, separately authorized delegated access and tenant availability.

Offline index validation is safe without credentials or environment outputs:

```sh
python -m scripts.provision_search
```

Only an explicitly authorized operator uses `python -m scripts.provision_search --apply`
after the setup/RBAC sequence in the foundation guide. The provisioner captures
a short-lived Search token from the already-authenticated Azure CLI, using
`AZURE_SUBSCRIPTION_ID` and `AZURE_AI_SEARCH_ENDPOINT`. It checks an optional
`AUTOPILOT_STATE_INDEX` against the definition, creates only after 404 using
`If-None-Match: *`, and validates creation plus readback. Existing schema drift
fails without overwriting, deleting or retrying. It neither provisions a Search
service nor grants permissions, writes documents or changes the runtime.

Set values only through a trusted shell or secret manager:

```sh
export PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
export FOUNDRY_PROJECT_ENDPOINT='https://YOUR-RESOURCE.services.ai.azure.com/api/projects/YOUR-PROJECT'
export ModelDeployment='memory-chat'
export AZURE_AI_SEARCH_ENDPOINT='https://YOUR-SEARCH.search.windows.net'
export AUTOPILOT_STATE_INDEX='autopilot-continuations'
export FOUNDRY_MEMORY_STORE_NAME='YOUR-PRECREATED-MEMORY-STORE'
# These commands require an already authenticated, appropriately authorized CLI.
export FOUNDRY_ACCESS_TOKEN="$(az account get-access-token --resource https://ai.azure.com/ --query accessToken -o tsv)"
export SEARCH_ACCESS_TOKEN="$(az account get-access-token --resource https://search.azure.com/ --query accessToken -o tsv)"
python -m src.program_coordinator.app --run \
  --owner owner-atlas --instance atlas-primary --conversation program-review \
  --message 'Help me assess the next rollout wave; ask for any missing task sources.'
```

Do not print/store tokens or copy generated environment files. `.env.example`
documents names/placeholders only; the process never loads `.env`. Tokens are
separate by audience: Foundry `https://ai.azure.com/.default`, Search
`https://search.azure.com/.default`, Work IQ delegated
`api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask`. Static shell tokens are not
renewed automatically. Foundry/Search token providers are called per HTTP request;
the owner-bound delegated Work IQ provider is called when building each turn's tools.
The CLI implements no SDK credential chain, token exchange, interactive consent
or managed identity impersonation. The separate admission-gated host source
uses the sample's awaited `Authorization.exchange_token` for per-turn Work IQ,
with no static-token fallback; installed OBO compatibility remains unverified.
Provider exceptions are sanitized.

The CLI `--owner` is a trusted local operator assertion. It does **not** validate
an Entra JWT, resolve a user from a token or implement OBO. The token holder must
actually be that owner. Never expose this CLI/Turn constructor as an unauthenticated
remote API or distribute privileged project/Search tokens to hosted end users.

## Work IQ and public research

`config/agent.json` has `work_iq=false` and `web_iq=false`. Enable a tool only
after tenant, licensing/billing, consent, data-boundary and scenario review.
Owner ∩ registered-agent ∩ scenario grants must include the tool.

**Work IQ:** enable `work_iq`, then provide `WORK_IQ_ACCESS_TOKEN` from your
existing delegated login for the same owner, audience and `WorkIQAgent.Ask`
scope. No application token or Foundry token substitutes for it. The current
endpoint is `https://workiq.svc.cloud.microsoft/mcp`; only `retrieve` is exposed,
with `require_approval=always` and a **nonempty** `allowed_tools` list.

The agent approves only `retrieve` with a bounded `query` and
`strategy=grounding` (or its documented grounding default); `agentId`, capability overrides, connected-source
strategies and all write/action tools are denied. Foundry discovers MCP tools;
if a returned tool list omits `retrieve`, the workflow blocks. Missing auth or
an unavailable server is never silently omitted. Returned MCP `isError`, failed
status, missing structured payload, incomplete results, and unconfirmed source
`contentProtection` block the answer. Citation references are not authorization.
Live Work IQ still enforces signed-in user access, sensitivity labels and tenant
policy; these local checks cannot substitute for the delegated service gate.

The authoritative retrieval payload is
`structuredContent["application/vnd.ms-workiq.retrieval"].results`, not the
MCP text `content` array. Each result must explicitly have
`contentProtection=allowed`; missing/blocked/unrecognized protection fails closed.
Unknown service shapes require investigation, not compatibility guesses.

**Web IQ:** enable `web_iq`, use a separate public conversation and explicitly
declare public intent:

```sh
python -m src.program_coordinator.app --run \
  --conversation public-research --public-research \
  --message 'Find public research on workplace rollout adoption metrics.'
```

This attaches only native `web_search`, forces its execution and preserves URL
annotations as typed citations. Work IQ/memory tools and notification context
are excluded. Switching an existing private conversation to public mode fails
the continuation policy check. Do not put sensitive content in public requests.
Web IQ can transfer data outside Azure's compliance boundary; operator review is
required. The sample's toolbox Bing web search is **not** Web IQ, so no silent
toolbox/Bing substitute is used. Code interpreter and toolbox creation are deferred.

## Explicit private preferences

```sh
python -m src.program_coordinator.app --run \
  --message 'Remember my briefing format as compact.' --memory remember --value compact
python -m src.program_coordinator.app --run \
  --message 'Recall my briefing format.' --memory recall
python -m src.program_coordinator.app --run \
  --message 'Forget my briefing format.' --memory forget
```

Only `briefing_format=compact|detailed` is supported. Owner intent comes from the
explicit CLI option/typed `MemoryCommand`, not inferred text or model arguments.
A strict function schema exposes exactly that command. A changed operation,
scope/value/key, replayed call or absent execution cannot become success.
No implicit initialization or automatic conversation extraction occurs.
The default private-read flag permits model-directed exact recall, not writes;
false/absent retains explicit-only memory. `remember` may explicitly update;
`forget` deletes matching preference
items and confirms absence, leaving unrelated items untouched.

Memory uses the current documented `api-version=v1` with
`Foundry-Features: MemoryStores=V1Preview`. Direct POST create/update, POST
`items:list` exact-key pagination and DELETE item routes check returned scope,
item/content and write/deletion readback. It does not retry legacy dated-preview
GET-list routes, use semantic ranking for exact recall or expose whole-store purge.
Its scope is `private-v1-` + SHA-256 of `[namespace, registry owner, instance]`.
Project credentials can access other scopes: hashing is not authorization.
TTL, preview quotas/models/regions and backup erasure remain operator/service
constraints; forgetting an item does not purge previously stored model responses
or provider backups. Protected tool turns are never resumed across new requests.

## Lifecycle, continuation, failure and cancellation

`AgentInterface` defines async initialize/process/cleanup. The concrete worker
transitions `new → initializing → ready → running → ready → closing → closed`;
initialization failure becomes `failed`. It rejects concurrent turns instead of
queuing unbounded work. Cleanup cancels and awaits an active turn.

The current REST adapter targets the project Responses route used by the sample's
`AIProjectClient.get_openai_client`; this is wire behavior, not SDK integration:
POST `{project}/openai/v1/responses`, then GET by returned ID while status is
`queued|in_progress`. Each new model request receives current instructions and
approved tool definitions. Defaults: 90-second logical turn deadline, 60 total
polls, 8 model requests, 12 tool attempts, 2000 output tokens. HTTP requests use
remaining-budget socket timeouts; no retries after uncertain writes/calls.
Known pending responses get a separate bounded 5-second cancellation attempt.
Cancellation failure is explicit in metadata, never claimed confirmed.

Ordinary/public conversation pointers persist in Search, keyed by a hash of
namespace/owner/instance/conversation. They contain only scoped response ID and a
policy fingerprint, not user messages or tool results. Index/schema, identity,
scope, policy, per-document indexing status and readback are verified.
Only a document 404 in an initialized index means no pointer; an index/service
404 is a blocker. Write/index errors never cause local persistence.
Search is eventually consistent and this adapter does not retry unconfirmed
readback, offer document CAS or cross-process locks. Serialize a conversation
externally; after an uncertain write, reconcile via an authorized fresh read.

Within a tool turn, Responses ID chaining resumes MCP approvals/functions.
Across requests, Work IQ or private-memory turns report
`continuation=isolated_tool_turn`: they neither load nor write a durable pointer.
Opaque history cannot revalidate revoked source permissions or erased preferences.
Other turns report `durable_search_pointer`; changed effective grants/model/
tool policy block replay. Remote Responses storage is platform conversation state,
not a new application datastore. Stored response retention/erasure is a separate
production gate. No application transcript is written to disk.

`asyncio` cancels polling/awaits, but cannot kill a stdlib HTTP worker thread.
DNS or trickling responses can outlive the logical deadline; a cancelled create
may have an unknown response ID, and a cancelled memory write may finish remotely.
No hard wall-clock network cancellation, rollback or exactly-once guarantee is
claimed. After uncertain mutations inspect live state before retrying.

Errors emit only fixed reason + optional HTTP status. Raw service text, prompts,
source content, owner IDs, tokens and preference values never enter traces.
Owner-facing replies include actual model text, typed citations, response ID,
continuation mode and content-free correlation events.

`--channel teams|email` and `--notification email|word|excel|powerpoint` normalize
incoming context and return **caller-only drafts**, not Activity authentication,
Teams AI citation entities, mail delivery or document posting. The separate
`activity_host` module implements JWT-protected `/api/messages` and a typed
Agent365 email reply path, not an anonymous server or publishing command.
It preserves the outgoing approval blocker while allowing one authenticated
inbound response to its original conversation. SDK admission, identity setup
and live import/auth/email validation are still blocked/unverified; see the
[source mapping](sample-adaptation.md) and [PRD](../02-prd/autopilot-runtime.md).

## Verified official references (25 November 2026)

- [Project Responses REST](https://learn.microsoft.com/rest/api/microsoft-foundry/aiproject#responses),
  [Responses background/chaining/MCP](https://learn.microsoft.com/azure/foundry/openai/how-to/responses).
- [MCP approvals and nonempty tool allowlists](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/model-context-protocol),
  [Work IQ Foundry setup](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/mcp/quickstart/foundry),
  [retrieve wire contract/auth](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve).
- [Agent 365 legacy versus Work IQ](https://learn.microsoft.com/microsoft-agent-365/tooling-servers-overview),
  [Web IQ direct versus toolbox/Bing](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/web-search).
- [Search document get](https://learn.microsoft.com/rest/api/searchservice/documents/get?view=rest-searchservice-2025-09-01),
  [Search indexing](https://learn.microsoft.com/rest/api/searchservice/documents/?view=rest-searchservice-2025-09-01),
  [index-scoped Search RBAC](https://learn.microsoft.com/azure/search/search-security-rbac).
- [Memory current REST](https://ai.azure.com/api-reference/),
  [item list schema](https://ai.azure.com/api-reference/llm/memory-stores/list-memories.md),
  [Memory prerequisites/limits](https://learn.microsoft.com/azure/foundry/agents/how-to/memory-usage).
