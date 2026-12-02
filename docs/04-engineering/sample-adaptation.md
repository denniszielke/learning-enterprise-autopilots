# Exact sample adaptation and provenance

## Current exhaustive audit — November 25, 2026

The [complete original-file:line parity matrix](sample-parity.md) is now the
authoritative **current** source/runtime status, covering every reachable
endpoint, command, notification, tool, auth, response, state/lifecycle,
configuration, telemetry and packaging behavior in the exact application subtree.
All six original fingerprints below were recomputed unchanged in cycle2.
The host alone was fully reread for this narrow correction: 673 physical lines,
POST route 639, GET message probe 640, health routes 641–644, startup/shutdown
650–651, listener 653–660 and run/signals/KeyboardInterrupt 670–673.
**The exact application subtree has no Dockerfile.** Prior claims that it was
read, including `Dockerfile:34–59` proxy/auth settings and public-image/pip
behavior, are historical **unverified assertions**, not current source evidence.
No Dockerfile hash, replacement file or verified historical revision is available.
The rest of cycle1's inventory is retained, not broadly reread in cycle2.
The same existing turn
engine now uses genuine SDK source adapters in `sdk_runtime.py` for project/
Responses, Search continuation and exact private Memory CRUD. All production
factories are admission-gated; they never fall back to the retained REST adapters.
CLI flags remain compatible, but live execution is now explicitly blocked until
SDK acquisition/import/runtime gates pass.

Activity source now includes the sample endpoint alias/probes, help/membersAdded/
installation handlers, typed email and generic wildcard notifications, markdown
and SDK citation metadata, scope validation, sanitized diagnostics and opt-in
content-free SDK telemetry. Document posting and other unsafe sample behaviors
are explicitly disabled, not falsely labeled parity. The matrix records exact
blockers and Infra's implemented `scripts/package_application.py`,
`tests/test_package_application.py` and [offline artifact contract](../../infra/application.md).
The existing `artifacts/application-source.tar` has 19 allowlisted/inventory
members, verified against current source; it is not an installed SDK runtime or
image. The optional generated ACR-digest recipe is new local source, not evidence
of the absent sample Dockerfile. `azure.yaml` remains infrastructure-only.
Required dependencies
are declared, **not selected/admitted/installed**; the offline checker reports
`dependencies_declared_acquisition_unverified`, not zero dependencies.

**Verdict: cycle1 source inventory retained and safe source adaptation implemented; full equivalent
behavior and live functioning remain blocked.** No installs, feed re-probes,
cloud/auth/send operations, Bicep resource changes or baseline recovery runs.
Infra's `azure.yaml` changes are explanatory comments, not deployment wiring.
See matrix verification for the new focused test evidence.

## Prior-slice evidence retained

Everything from “Source inspected” through the end of “Required SDK adoption”
below describes earlier slices, including table columns formerly called
“current”. It does **not** describe today's production factories. The following
dated mappings and prior validation results are preserved rather
than erasing earlier work. Their descriptions of “current REST”/zero dependencies
and email-only host refer to **those earlier slices**, not today's runtime.
Their detailed official Memory/entity/topic API and architecture constraints
remain reference evidence; current implementation/status is the matrix above.

## Source inspected

Authoritative prior art supplied by the operator:
`/Users/dennis/hack/foundry-samples/samples/python/foundry-autopilot-agent`.
This was read locally, not replaced with another sample or transmitted externally.
The source-repository `/Users/dennis/hack/foundry-samples/LICENSE` is MIT,
copyright 2025 Microsoft Corporation; the original notice is retained in
[THIRD_PARTY_NOTICES](../../THIRD_PARTY_NOTICES).
No external SDK/helper code is vendored.

The incompatible production synthetic coordinator is retired into
`tests/fixture_runtime.py`; its fixture/permission regressions remain available,
but it is no longer imported by the runtime or exposed as a production CLI.

The earlier SDK-alignment inspection reported reading the entire application
`*.py`, tool manifest, dependency/ignore files and broader readme. Its claimed
Dockerfile inspection cannot currently be verified and is excluded from verified
evidence. Broader readme/deployment paths below are historical records, outside
cycle2's exact-subtree correction. Deployment sources belong to Infra;
deployment configuration is not installed SDK API proof.
Internal helpers are local `agent_interface`, `email_channel_compat` and
`request_correlation`; all were read. Other imports are external SDKs, not
in-repository shared helper implementations. Instructions in sample sources
were treated as source data, never permission to deploy/install/read secrets.
No `.env` values, generated deployment logs/state, personal conversation state,
cache/compiled source or external customer data were read/copied.

Exact source fingerprints at prior inspection, recomputed unchanged in cycle2
(SHA-256; byte identity does not validate every historical line citation):

| Source, relative to sample root | SHA-256 |
|---|---|
| `src/hello_world_a365_agent/agent.py` | `b1b2f3e2e400b79ee2c9a3206a412be093ecdd4ad8b7ec282e7a7589105e5118` |
| `src/hello_world_a365_agent/agent_interface.py` | `22ff6d58d53461ace4e792dec0c03393faebe5fc9f2b821e60170c6b9286f70f` |
| `src/hello_world_a365_agent/host_agent_server.py` | `2ac61bf4c47e41759e98d9a68392fb17c9edc371686b4ffdd10c80a5cd916a8f` |
| `src/hello_world_a365_agent/ToolingManifest.json` | `3736505e6d11b48f5d838c899792872ffea4396e345ebc054e60868a53be485d` |
| `src/hello_world_a365_agent/email_channel_compat.py` | `d0e321df5f45ec79b4f6b0aedcfc6cf58ec52a17dab8562dd810ad9bba507af3` |
| `src/hello_world_a365_agent/request_correlation.py` | `358347e8a24f362ffa2dcc6ca9fb0de19a88c1ba486e406414d4cbfb1043f089` |

## Reused behavior versus deliberately changed interfaces

All `agent.py` references below mean the **sample's** file.

| Exact source reference | Reused concept | Local adaptation / reason |
|---|---|---|
| `agent_interface.py:18–41`; `agent.py:248–259` | Async initialize/process/cleanup | Typed `AgentInterface`/`Turn`/`AgentReply`; explicit states and active-turn cleanup; no SDK types without provenance |
| `agent.py:170–174`, `629–699` | Project client, deployment/instructions, actual Responses invocation | `foundry.ResponsesClient`: project `/openai/v1/responses` REST, **not SDK adoption**; async facade, configured deployment, bounded background polling, sanitized errors |
| `agent.py:701–794` | Rebuild MCP tools each turn; separate delegated versus Foundry audiences | `agent._tools`: current Work IQ delegated `retrieve`, exact endpoint/scope, explicit read approvals; no missing-token omission or anonymous fallback |
| `ToolingManifest.json`; `agent.py:194–242` | Operator-selected tool manifest | Closed Python-validated `config/agent.json`; owner ∩ agent ∩ scenario tools, Work IQ/Web IQ off by default |
| `agent.py:280–310`, `333–399`; `host_agent_server.py:405–496`; `email_channel_compat.py` | Channel/notification routing; ordinary Teams answer stays in current Activity | CLI remains caller-only; new admission-gated SDK host bridges ordinary messages and typed inbound email into real runtime, responding only in original context; no regex/outgoing authorization |
| `agent.py:800–832` | Conversation-scoped durable `previous_response_id` | `SearchContinuations`, hash-bound owner/instance/conversation, verified writes and policy fingerprint; no home-directory response-ID files |
| `agent.py:839–974`; `host_agent_server.py:82–95` | Parse output messages and service URL citations | Typed owner-facing citations from annotations/checked Work IQ metadata; do not label arbitrary plain URLs as tool evidence; no fabricated Teams citation entities |
| `request_correlation.py:88–137` | Correlated turn/result telemetry | Bounded fixed-label UUID/event/outcome traces only; no raw incoming activities, tokens, source text or model message capture |
| `readme.md:58–96`; `agent.py:59–155` | Task onboarding, missing-source clarification, grounded task summaries | Program coordination instructions; email follow-up mandate intentionally removed because send is not approved |
| `toolbox.yaml`, `scripts/setup-toolbox.ps1`, `agent.py:753–765` | Optional managed tool bundle | Native opt-in Web IQ REST tool instead of sample toolbox's Bing grounding; no automatic toolbox creation or code interpreter |
| Historical broader paths: `scripts/agent-creation-script.ps1`, `publish-digital-worker.ps1`, `post-provision.ps1`, `stop-agent-sessions.ps1`; `main.py`; Dockerfile assertion **unverified/absent** | Earlier hosting/identity/publishing interpretation, not current registration API proof | Earlier slice deferred packaging/provisioning. Current offline source packaging is implemented; identity/blueprint publishing and genuine hosted-agent API remain blocked as documented in the parity matrix. |
| `infra/main.bicep`, `modules/{project,public-account,monitoring}.bicep`, networking modules/guides | Foundry/ACR/model/identity foundation and split concerns | Existing modular azd+Bicep preserved; connections and runtime tool configuration stay Python-owned. No speculative resources, model selection, networking or broad grants |

## Required SDK adoption — historical slice, not current runtime status

The [explicit Teams/email capability implementation](teams-email.md) now adds
reachable source-scoped Work IQ reads and caller-only draft functions, plus a
hard pre-network outgoing send blocker. It also records official version-specific
`TurnContext`/`AgentApplication` and Agent365 `AgentNotification`/`EmailResponse`
source evidence. `activity_host.py` now implements the exact sample's SDK host
composition and typed inbound email response source, plus the narrow existing
runtime bridge and explicit finite source-request reply exception (chat
acknowledgement plus final content, separate noncontent typing). It does not add
installed SDK validation, a live running host or arbitrary outgoing delivery.
Agent365 notifications are incoming routing/email-response Activities, not a
general proactive send SDK.

**Installed/admitted SDK adoption in that earlier slice: none.** Foundry/Memory/Search
execution remains stdlib REST-based; M365/Agent365 host source exists behind the
package admission gate.
Authentic SDK execution is mandatory; the existing REST workflow is retained
to avoid breaking entrypoints while package admission is blocked, not accepted
as an SDK substitute. No SDK imports, signatures or type compatibility have
been validated against an admitted installation. The unchanged fingerprints
above identify the exact local application source re-inspected for this mapping.

Source paths in this table are relative to the supplied sample's
`src/hello_world_a365_agent/`; target paths are relative to this repository's
`src/program_coordinator/`. Entries distinguish implemented host source from remaining integration
boundaries; none are installed SDK compatibility evidence.

| SDK family / actual source APIs | Prior sample evidence (host corrections noted) | Historical runtime boundary and blocked verification |
|---|---|---|
| Foundry/Azure SDK: async `AIProjectClient(endpoint=..., credential=...)`, `get_openai_client()` returning `AsyncOpenAI` | `agent.py:27–35`, `170–174`; `requirements.txt:11` pins `azure-ai-projects==2.4.0` | `foundry.py:111–130` `ResponsesClient` is REST; `agent.py:229–244` constructs it. Verify admitted project/OpenAI client imports and supported async contract before replacement. The sample imports OpenAI but does not list it directly; its resolved graph is unverified. |
| Azure Identity: async `ManagedIdentityCredential`, `DefaultAzureCredential`, `AzureCliCredential`; `get_token`; async client/credential `close()` | `agent.py:28–32`, `179–192`, `251–257`, `754–763` | `agent.py:229–244` uses environment token providers, not an SDK credential chain. Verify credential selection, token audience/renewal and closing without widening caller rights; do not copy silent auth fallback. |
| OpenAI Responses: awaited `responses.create(**request_args)`, `APIStatusError.status_code`, `model_dump(mode="json")`, `output_text` | `agent.py:659–699` | `agent.py:384–560` passes dictionaries to REST and parses output. Verify typed-to-dictionary conversion, MCP approvals/functions, retry/timeouts and sanitized errors. The sample does **not** call `responses.retrieve` or `responses.cancel`; support for our background polling/cancel must be independently verified in the selected SDK. |
| M365 Agents SDK hosting: `AgentApplication[TurnState]`, `CloudAdapter`, `TurnContext`, `start_agent_process`; `activity`/`message` handler decorators | Current host anchors corrected: `host_agent_server.py:40–53`, `292–332`, `358–438`, `585–587,639`; other prior anchors: `request_correlation.py:14–16`, `62–85`; `main.py:12–19` | `activity_host._build_application` implements sample constructors/decorators and authenticated `/api/messages`. `AutopilotActivityBridge` adapts sample `(message, auth, handler, context) → str` to existing `Turn → AgentReply` via genuine initialize/process/cleanup. `app.py` preserves CLI semantics; SDK admission/import/live validation remain blocked. |
| M365 Agents SDK Activity/citations: `Activity`, `ClientCitation`, `ClientCitationAppearance`, `Activity.add_ai_metadata`, `TurnContext.send_activity` | Current host anchors: `host_agent_server.py:33–38`, `81–95`, `409–438` | Earlier host used plain Activity output without SDK citation conversion. Current markdown/citation source is implemented in the parity matrix; a CLI channel label is still not authenticated delivery. |
| M365 Agents SDK auth: `load_configuration_from_env`, `MsalConnectionManager`, `Authorization`, `auth.exchange_token(context, scopes=[scope], auth_handler_id=...)`, `AgentAuthConfiguration`, `jwt_authorization_middleware` | Current host anchors corrected: `host_agent_server.py:33–53`, `238`, `292–300`, `523–544`, `610–634`; prior `agent.py:768–794`. Absent `Dockerfile:34–59` proxy/handler name assertion **unverified** | Earlier host source wired JWT middleware, registered auth handler and awaited Work IQ exchange. SDK/identity-proxy configuration and actual token/requester semantics remain unverified. Today's production SDK factories no longer use the earlier static-token/REST path. Reject sample anonymous fallback, payload sender authority and missing-token omission. |
| Agent365 SDK notifications: `AgentNotification(agent_app)`, `on_agent_notification`, `AgentNotificationActivity`, `ChannelId`, `NotificationTypes`, `EmailResponse.create_email_response_activity` | Current host anchors corrected: `host_agent_server.py:54–59`, `331`, `451–500`; prior `agent.py:39–42`, `333–399` | Earlier host registered only typed email. Today's source includes typed email and generic wildcard routing as recorded in the parity matrix. Notifications have one source-bound content reply without chat progress; ordinary Teams chat preserves acknowledgement/typing/final (`host_agent_server.py:409–438`). Outgoing/Office writes remain denied. CLI notifications still caller-only. |
| Microsoft Agent Framework | No `agent_framework` import or `agent-framework` dependency in application sources, `requirements.txt` or `pyproject.toml` | **Not adopted or arbitrarily required.** It is distinct from M365 Agents SDK (hosting/auth/Activity) and Agent365 SDK (notifications); adding a framework package does not implement either. |

The sample uses `MemoryStorage()` for host state (`host_agent_server.py:292`);
it is **not Foundry Memory** and must not become application persistence or an
owner-preference fallback. The sample has no Foundry Memory or Search SDK API
calls. Those service adapters require separate supported-contract verification
before any SDK replacement; Search remains the sole continuation backing and
explicit private preferences remain in Foundry Memory Preview.

Host source is now testable without executing SDKs: explicit composition seams
exercise our callbacks/middleware and actual runtime HTTP transports; no
`sys.modules` stubs imply SDK compatibility. The exact local host/agent hashes
above were rechecked unchanged on November 25, 2026. Additional version-specific
official source evidence and full sender/recipient/thread treatment are in
[Teams/email](teams-email.md#exact-email-subjectbodyentitythread-treatment).
Official hosting `v1.9.0` confirms `ClaimsIdentity` properties, `TurnContext.identity`,
`ChannelServiceAdapter.process_activity` and async client/turn cleanup.
Candidate hosting `1.10.0.dev11` is not verified (matching source-tag URL returned
404); Agent365 `v2.0.0` confirms typed notification/EmailResponse fields, not
compatibility with that candidate. `azure-ai-projects` `2.11.0` remains a candidate
while the sample pins `2.4.0`; neither is admitted/installed here.

Unblock order: obtain approved-feed artifact/core metadata and trustworthy
publication evidence; resolve and admit the complete direct/transitive/build
graph; verify actual SDK imports/types/APIs and behavior; replace only supported
duplicate REST operations without breaking CLI, memory or continuation entrypoints;
then perform separately authorized authenticated hosting validation. In
particular, the sample's hatchling build backend (`pyproject.toml:38–40`) is not
admitted by the 18 runtime-baseline metadata observations.

The sample **does not implement Foundry Memory**. This adaptation integrates the
repository's existing private Memory Preview adapter as an exact explicit
owner-authorized function, not a claimed sample Memory API. Automatic extraction,
unconstrained memories and local fallbacks are not added.

Unlike the sample's unrestricted cross-turn tool context, work/private-memory
turns chain **within the current request only** and report isolation across
requests. Opaque response history cannot establish live revocation or erased
preference access; ordinary/public conversation pointers remain durable in Search.

## Official-version reconciliation

Verified public Microsoft documentation on 25 November 2026:

- [Project Responses v1 REST](https://learn.microsoft.com/rest/api/microsoft-foundry/aiproject#responses)
  is the documented equivalent of the sample's `azure-ai-projects==2.4.0`
  Responses calls; direct model requests do not create agents or use the
  Microsoft Copilot prompt-agent harness. `previous_response_id` chaining
  therefore follows the direct Responses API, not the harness's conversation-only contract.
- [Agent 365 options](https://learn.microsoft.com/microsoft-agent-365/tooling-servers-overview)
  says legacy workload-specific Microsoft 365 MCP servers are for backward
  compatibility/testing and **must not replace Work IQ in new projects**.
  The sample's Word/Mail/ODSP/Teams/Excel/Calendar bundle is not relabeled Work IQ.
- [Work IQ retrieve](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve)
  verifies the remote endpoint, delegated `WorkIQAgent.Ask`, `query/strategy`,
  current structured payload, source protection and failure behavior.
  A Foundry managed connection is not required for the sample-style bearer-header
  MCP request; this does not provision a connection or implement consent/OBO.
- [Web search](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/web-search)
  distinguishes native Responses **Web IQ** from toolbox **Bing grounding**;
  changing to native direct search is explicit.
- [Responses background and cancellation](https://learn.microsoft.com/azure/foundry/openai/how-to/responses)
  supports create/retrieve/cancel; attempts and elapsed time are bounded locally.
- Search pins documented **2025-09-01** document get/index operations. The index
  schema is a real operator setup contract, not auto-created runtime scaffolding.
- Private Memory retains the existing **v1 + MemoryStores=V1Preview** REST
  item contract. The newly supplied Memory how-to documents Python SDK operations
  and a different dated-preview REST example; neither proves compatibility with
  the current adapter or the sample pin. See the reconciliation below.

## Memory and graph SDK contracts — cycle 2, November 25, 2026

All three operator-supplied how-tos were read through their final sections,
including every Python snippet and paginated retrieval/query examples:

- [Entity graph](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-entity-graph?tabs=python).
- [Topic graph](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-topic-graph?tabs=python).
- [Foundry Memory](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/memory-usage?pivots=python).

These are **documented supported APIs, not installed/import/type evidence**.
No runtime replacement, graph resources, source uploads or SDK acquisition was
performed. `memory.py` and both Responses/Search adapters in `foundry.py` remain
handwritten REST. The following mapping is a concrete migration contract, not
a declaration of completed adoption.

### Version and asynchronous prerequisites

Both graph how-tos require Python **3.10+** and Search service contract
**2026-11-01-preview**. Their linked
[knowledge-base prerequisites](https://learn.microsoft.com/en-us/azure/search/agentic-retrieval-how-to-create-knowledge-base#prerequisites)
say **latest preview**, without a numeric minimum. The linked official
[Python preview library overview](https://learn.microsoft.com/en-us/python/api/overview/azure/search-documents-readme?view=azure-python-preview)
identifies **azure-search-documents 12.2.0b1**, with that service version as
default. This is the documented preview baseline to investigate, not proof
that an earlier release supports these APIs or that every later release does.
It is not an admitted constraint: publication dates, non-yanked artifacts,
core metadata and the complete compatible dependency/build graph still require
Tester validation through the exact approved feed. Public install commands in
Learn are reference text, not repository-authorized installation instructions.

The overview documents a complete async API requiring an admitted async
transport such as `aiohttp`, and `SearchClient.graph` in sync and async clients.
Continuation migration uses `azure.search.documents.aio.SearchClient`,
`azure.search.documents.indexes.aio.SearchIndexClient` and
`azure.identity.aio.DefaultAzureCredential` (or the explicitly selected async
credential). Await network methods and `close()`, use `async with`, and consume
paged results asynchronously, rather than running synchronous SDK network work
on the event loop. Sync how-to imports below are not themselves async evidence.

Generated [async SearchClient](https://learn.microsoft.com/en-us/python/api/azure-search-documents/azure.search.documents.aio.searchclient?view=azure-python-preview)
and [async SearchIndexClient](https://learn.microsoft.com/en-us/python/api/azure-search-documents/azure.search.documents.indexes.aio.searchindexclient?view=azure-python-preview)
references lag the overview: they still show `2026-08-01-preview` defaults, and
the former omits `graph` from its method table. Do not reconcile that discrepancy
by guessing signatures or using `send_request` to recreate graph REST. Verify
each capability against the admitted version and explicitly select supported
service versions. Keep continuation on its existing **2025-09-01** contract
until compatibility is verified; graph preview does not require upgrading
ordinary continuation operations.

Memory's supplied Python prerequisite is **azure-ai-projects>=2.3.0**.
The example uses synchronous `azure.ai.projects.AIProjectClient` with
`azure.identity.DefaultAzureCredential`; the exact sample uses the **aio**
project client pinned to **2.4.0**. Neither the lower bound nor that pin proves
support for the latest item CRUD, procedural memory, TTL or poller fields.
Verify their actual imports, serialization and async counterparts separately.
Do not unpin to latest, install an unvalidated release, or silently substitute
REST if a future SDK operation fails.

### Exact Memory API mapping and bounded applicability

Unless stated otherwise, every method below is on
`project_client.beta.memory_stores`. Model imports are from
`azure.ai.projects.models`. They are the supplied Python examples, not
invented methods or a claim that the sample implements Memory.

| Capability | Documented Python imports / calls / result | Required local behavior and present status |
|---|---|---|
| Store creation | `MemoryStoreDefaultDefinition(chat_model=..., embedding_model=..., options=...)`; `MemoryStoreDefaultOptions(chat_summary_enabled=True, user_profile_enabled=True, procedural_memory_enabled=True, default_ttl_seconds=timedelta(days=30), user_profile_details=...)`; `create(name=..., definition=..., description=...)` | Provisioning is not a runtime side effect. Separate configured chat/embedding deployments and Foundry project authorization are required. Latest option serialization/version support is **unverified**. |
| Store administration | `update(name=..., description=...)`; iterate `list()`; `delete(memory_store_name)` returns `.deleted` | Not exposed by the preference CLI. Description/metadata updates do not prove default-option mutation. Whole-store deletion is destructive, affects all scopes/dependent agents and requires separate authorization. |
| Exact item create | `create_memory(name=..., scope=..., content=..., kind="user_profile")` returns `.memory_id`, `.content`, `.kind` | Candidate replacement for `remember` creation only with exact enum JSON, private derived scope and readback. **SDK blocked**; existing REST remains. |
| Exact item recall/list | `list_memories(name=..., scope=...)` is iterated; `get_memory(name=..., memory_id=...)` returns an item | Candidate paginated exact recall. Verify bounded full paging, duplicate/corrupt item detection, returned scope and timestamps. ID-only get has no scope argument in the example: never accept a caller-supplied foreign ID. |
| Exact item update/delete | `update_memory(name=..., memory_id=..., content=...)`; `delete_memory(name=..., memory_id=...)` | Operate only on IDs obtained from the authorized scope; preserve matching-ID/content/kind checks and subsequent scoped absence/write confirmation. Example print statements are not confirmation or SDK result-type evidence. |
| Extract/consolidate conversations | `begin_update_memories(name=..., scope=..., items=[{"role":"user","content":...,"type":"message"}], update_delay=0)`; poller `.result()`; `.update_id` feeds `previous_update_id` on a chained update | Documented long-running extraction, potentially about one minute. `.memory_operations` entries have `.kind` and `.memory_item.memory_id/content`. **Out of current enum-only model**; no automatic extraction, fire-and-forget success, blocking `.result()` on the async loop or unbounded polling. Verify async poller/deadline/error behavior before any approved expansion. |
| Semantic/static/contextual search | `MemorySearchOptions(max_memories=5)`; `search_memories(name=..., scope=..., items=[...], options=...)` returns `.memories`, each `.memory_item.memory_id/content` | Omitting both `items` and `previous_search_id` returns static profile memory; latest items retrieve contextual profile/chat summaries. Semantic ranking is **not exact preference recall**. Current runtime adds neither search nor automatic injection. Latest output is `memories`, not legacy `results`. |
| Agent memory tool | `MemorySearchPreviewTool(memory_store_name=..., scope=..., update_delay=1)`; `PromptAgentDefinition(model=..., instructions=..., tools=[tool])`; `project_client.agents.create_version(agent_name=..., definition=...)` | Creates an agent version, unlike the current direct Responses worker. Example delay 1 second is illustrative; documented default 300 seconds. Updates are debounced after inactivity, not confirmed by an agent response. Automatic tool access/extraction is not approved here. |
| Conversations/commands | `project_client.get_openai_client()`; `conversations.create()`; `responses.create(input=..., conversation=..., extra_body={"agent_reference":{"name":...,"type":"agent_reference"}}, extra_headers={"x-memory-user-id":...})`; direct `responses.create(model=..., tools=[{"type":"memory_search_preview","memory_store_name":...,"scope":...}], input=...)` | Remember/forget tool commands return `memory_command_call` output with `.arguments` action/content and `.status`. They are documented synchronized commands but not the current exact `MemoryCommand` authorization gate. Do not infer owner intent from unrestricted text or weaken enum/function/readback constraints. |
| Scope purge | `delete_scope(name=..., scope=...)` | Deletes every item in that scope. Current `forget` deletes **only briefing_format**, preserving unrelated items; never replace it with a scope/store purge. |

Low-level APIs require an explicitly supplied stable scope; they do **not**
resolve `{{$userId}}` automatically. In the agent tool only, that template
resolves from `x-memory-user-id` first, otherwise caller Entra `{tid}_{oid}`.
A trusted backend must bind that header to authenticated end-user claims, not
forward arbitrary client input. Current private scope remains SHA-256 of
`[namespace, registry owner, instance]` with `private-v1-` prefix. Project
credentials can access other scopes: partitioning and hashed IDs are not ACLs.
Preserve registry/grant checks, service RBAC, audience separation and private
memory versus Search continuation separation; no local fallback.

The how-to requires configured project permissions and chat/embedding models;
its RBAC setup enables the project's managed identity and assigns **Foundry
User** on its parent resource. A store is dedicated per agent. Retention defaults
are creation-time options in the latest preview; TTL only applies to stores
created after TTL support, `0` means no expiration, and consolidation/update
resets last-updated time. TTL covers extraction, direct commands and item CRUD;
remember does not override expiration. Existing store updates must not be
claimed to enable TTL/procedural options retroactively. The runtime does not
set/verify TTL, recreate stores, purge provider Responses or erase backups.

### Entity graph: source, extraction, build and retrieval are distinct

The entity how-to defines a managed **graph-enabled Azure Blob knowledge
source**, not an ordinary Search document collection with `source/target` edges.
Its Python imports/calls are:

| Stage | Exact module / types / calls |
|---|---|
| Source and ontology | `azure.search.documents.indexes.SearchIndexClient`; from `.indexes.models`: `AzureBlobKnowledgeSource`, `AzureBlobKnowledgeSourceParameters`, `KnowledgeSourceContentExtractionMode`, `KnowledgeSourceGraphExtractionParameters`, `KnowledgeSourceGraphOntology` |
| Ingestion models | From `.indexes.models`: `AzureOpenAIVectorizerParameters`, `KnowledgeBaseAzureOpenAIModel`; from `.knowledgebases.models`: `KnowledgeSourceIngestionParameters`, `KnowledgeSourceAzureOpenAIVectorizer` |
| New knowledge base | From `.indexes.models`: `KnowledgeBase`, `KnowledgeSourceReference` and the model types above; from `.knowledgebases.models`: `KnowledgeRetrievalLowReasoningEffort`, `KnowledgeRetrievalOutputMode.EXTRACTIVE_DATA`; `SearchIndexClient.create_or_update_knowledge_base(...)` |
| Natural-language retrieve | `azure.search.documents.knowledgebases.KnowledgeBaseRetrievalClient`; from `.knowledgebases.models`: `AzureBlobKnowledgeSourceParams`, `AgentRuntimeGraphParams`, `AgentRuntimeGraphProvenanceParams`, `AgentRuntimeGraphHydrateDocumentsParams`, `KnowledgeBaseMessage`, `KnowledgeBaseMessageTextContent`, `KnowledgeBaseRetrievalRequest`; `retrieve(request)` |
| Direct GQL | `azure.search.documents.SearchClient`; from `.models`: `GraphQueryProvenanceParameters`, `GraphQueryProvenanceHydrateDocumentsParameters`; `SearchClient.graph(gql=..., include_statistics=True, include_diagnostics=True, provenance=...)` against returned managed graph index |

`KnowledgeSourceGraphOntology(kind="inline", name=..., value=...)` contains a
constrained JSON-LD ontology serialized as a JSON **string**, including entity
classes and relationship domain/range. It belongs in
`KnowledgeSourceGraphExtractionParameters(graph_name=...,
page_degree_of_parallelism=2, ontology=...)`, then
`AzureBlobKnowledgeSourceParameters(connection_string="ResourceId=...",
container_name=..., ingestion_parameters=..., graph_extraction=...)`.
`AzureBlobKnowledgeSource(..., results_processing="none",
azure_blob_parameters=...)` is provisioned with
`SearchIndexClient.create_or_update_knowledge_source(...)`.
Ingestion uses `content_extraction_mode=KnowledgeSourceContentExtractionMode.MINIMAL`,
`disable_image_verbalization=True`, explicitly configured chat and embedding
models, `AzureOpenAIVectorizerParameters(resource_url=..., deployment_name=...,
model_name=...)`. The example chooses `gpt-5.6-luna` and
`text-embedding-3-small`; these are documented examples, not new local selections.

Creation starts ingestion/extraction; it does **not** prove the graph built.
Read the source until `azureBlobParameters.createdResources.graphIndex` exists;
`createdResources.index` is the generated chunk index. These are read-only
source-owned resources, alongside its data source/indexer/skillset.
`SearchIndexClient.get_knowledge_source(...)` and
`get_knowledge_source_status(...)` are documented service-client boundaries
(the entity walkthrough shows REST for these checks). Verify completed
synchronization: last `endTime` exists, current state is empty and
`itemsUpdatesFailed=0`; inspect errors/indexer status on failure.
`synchronizationStatus="active"` means available, not complete;
`graphStatistics.triplesWritten` is synchronization writes, not total graph size.
No homemade REST provisioning, status or `search.graph` routes are added.

**Unmet design prerequisite:** text content must be in a Blob container.
Native Blob soft delete must precede the first indexing run; versioning must
be disabled. This workflow does not support ADLS Gen2, ACL ingestion or
sensitivity-label ingestion. Adding a Blob application source corpus conflicts
with the current Search-only application source-storage boundary and needs an
explicit Lead/operator design exception and separate data-access approval.
None is granted here; no storage/container/uploads/cache are added.
Entity retrieval also requires a **new knowledge base** (not enabling an
existing one), its own explicit query model separate from ingestion, regional/
billing/model authorization and resource create/delete permissions. With no
ingestion cache, ontology changes are unsupported; reprocessing-enabled cache
must be configured at creation for updates and cannot be added later, nor can
an attached ontology be removed.

Natural-language requests use a user `KnowledgeBaseMessage` with text content,
`include_activity=True`, `output_mode="extractiveData"`,
`max_runtime_in_seconds=60`, and `AzureBlobKnowledgeSourceParams` with
references/source data, `fail_on_error=True` and
`AgentRuntimeGraphParams(include_query=True,
provenance=AgentRuntimeGraphProvenanceParams(kind="hydrate",
hydrate_documents=AgentRuntimeGraphHydrateDocumentsParams(select=..., top=10)))`.
The new base uses low reasoning and instructions to use `graph_search`.
Graph references identify `graphIndexName`/`activitySource`; hydrated `sourceData`
contains chunk `uid`, `snippet_parent_id`, `blob_url`.
Knowledge-base provenance defaults to `none`; hydration `top` bounds source
documents independently of graph rows.

Direct `graph(gql=...)` supplies the traversal itself; optional `search` is
full-text only, not a substitute for GQL. Direct provenance
`kind="hydrate", max_evidence_per_row=10` can select chunk fields but has **no
hydration `top`**. `kind="ids"` omits hydration. Per-row
`@search.graphProvenance` edge/chunk/parent IDs and shared
`@search.graphProvenanceDocuments` support tracing; `evidenceCount.relation`
distinguishes `exact` from bounded `lowerBound`. Empty rows do not establish
extraction success; query-model throttling is not an extraction failure.
Delete only task-owned base then source; source deletion removes generated
Search resources, **not blobs**. No live verification/cleanup was performed.

### Topic graph: prebuilt hierarchy plus request-specific sampling

Topic graphs represent related-content communities/hierarchy, not extracted
entity relationships. The required topic and content indexes must already be
populated on the same Search service; the topic index is prepared by the
Foundry IQ skills plugin. This how-to **does not build or populate either
index**. `SearchIndexClient.get_index(...)` inspects both definitions; do not
replace them. The searched vector field's `topicGraphProfile` must link to
`vectorSearch.topicGraphProfiles[name].indexName` for the topic index, plus
a compatible vector search profile and string-input vectorizer.

| Stage | Exact module / types / calls |
|---|---|
| Source provisioning | From `azure.search.documents.indexes.models`: `SearchIndexFieldReference`, `SearchIndexKnowledgeSource`, `SearchIndexKnowledgeSourceParameters`; from `azure.search.documents.models`: `BalancedVectorQueryTopicGraph`; `SearchIndexClient.create_or_update_knowledge_source(...)`, then `get_knowledge_source(...)` |
| Base provisioning | From `.indexes.models`: `KnowledgeBase`, `KnowledgeSourceReference`; from `.knowledgebases.models`: `KnowledgeRetrievalMinimalReasoningEffort`, `KnowledgeRetrievalOutputMode.EXTRACTIVE_DATA`; `create_or_update_knowledge_base(...)` |
| Stored/default retrieval | `azure.search.documents.knowledgebases.KnowledgeBaseRetrievalClient.retrieve(...)`; from `.knowledgebases.models`: `KnowledgeBaseRetrievalRequest`, `KnowledgeRetrievalSemanticIntent`, `SearchIndexKnowledgeSourceParams`, plus effort/output models above |
| Per-request overrides | From `azure.search.documents.models`: `DiverseVectorQueryTopicGraph`, `NoneVectorQueryTopicGraph`; pass as `SearchIndexKnowledgeSourceParams(topic_graph=...)` in `knowledge_source_params` |

Source parameters use `search_index_name=...`, explicit vector `search_fields`
and returned text `source_data_fields` as `SearchIndexFieldReference(name=...)`,
and `BalancedVectorQueryTopicGraph(min_diversity_pool_size=1000)`.
`SearchIndexKnowledgeSource(results_processing="none",
search_index_parameters=...)` is a real `searchIndex` knowledge source.
The base references it with minimal effort and extractive output; for this
combination no query model or retrieval/answer instructions are required.
Requests use `intents=[KnowledgeRetrievalSemanticIntent(search=...)]`,
minimal effort/extractive output, `include_activity=True`, and source params
with `include_references=True`, `include_reference_source_data=True`.

Omitting the request topic override uses stored settings. For a broad diverse
query explicitly pass `DiverseVectorQueryTopicGraph(diversity_factor=0.1,
min_diversity_pool_size=1000)`; preview does **not** automatically detect such
queries. `NoneVectorQueryTopicGraph()` disables topic sampling for one request,
not the source or ordinary vector retrieval. Valid kinds are `none`, `balanced`,
`diverse`. Balanced uses fixed factor **0.2**, with no `diversity_factor`;
diverse factor is **0..1** inclusive, default profile factor or **0.2**.
Pool size is **250..10000** inclusive for balanced/diverse, default profile
minimum or **1000**. None accepts neither diversity setting.

No graph source/base/index/profile is configured here. Ordinary continuation
documents or manually stored edge documents fulfill **neither** entity
extraction nor topic hierarchy prerequisites. Source creation, ingestion,
graph build, knowledge-base attachment and retrieval require separate evidence.

### Supported versus blocked capability summary

| Capability | Official support | Repository state / blocker |
|---|---|---|
| SDK project/Responses, credentials, hosting and notifications | Exact sample mapping above | REST/local CLI retained; approved artifact/dependency graph and installed contracts absent |
| SDK exact private preference CRUD | Memory Python item methods above | REST retained; selected-version CRUD/paging/async/results/TTL compatibility unverified |
| Store TTL/procedural options, extraction/search/tool commands, scope/store purge | Latest Memory how-to | Not implemented or authorized by current enum-only memory model; latest fields cannot be assumed at sample pin |
| SDK continuation | `SearchIndexClient.get_index`; `SearchClient.get_document(key=...)`, `merge_or_upload_documents(documents=[...])`; aio counterparts and `.models.IndexingResult` | REST retained; verify typed schema, `.key/.succeeded/.status_code`, document 404 versus index errors, scope/policy/readback and supported 2025-09-01 selection before replacing |
| Entity graph source/extraction/GQL/retrieve | Preview types/methods above | SDK admission/API evidence absent **and** Blob exception/new base/models/soft-delete/source-access prerequisites unmet |
| Topic graph source/retrieve/overrides | Preview types/methods above | SDK admission/API evidence absent **and** prebuilt populated indexes/vector-topic binding unmet |

Search continuation writes must preserve the four fields and no transcripts,
private scope/policy validation, separate schema-read and index-scoped write
permissions, eventual-consistency readback and external serialization (no CAS).
The async SDK does not prove rollback, remote cancellation or exactly-once.
Bound credential refresh, transport retries/timeouts, total deadlines and close;
sanitize exceptions and disable content/unredacted SDK logging. Do not enable
elevated reads, widen ACLs or introduce handwritten graph REST via SDK escape
hatches. Existing REST tests and module imports are **not** SDK compatibility
evidence. Package-policy report/manifest/constraints remain Tester-owned.

## Packages and live/hosted status

The sample requires Microsoft Agents hosting/auth/Activity/notification SDKs,
Azure SDKs, aiohttp, OpenAI and telemetry packages. No selected direct/transitive
SDK set has policy-proven approved-feed publication/artifact provenance here.
The existing checker fails closed for nonempty installation requests. None of
these packages was installed, fetched from another feed or vendored.

The [metadata-only feed investigation](package-policy.md#sdk-feed-investigation--november-25-2026)
records HTTP 200 JSON/HTML for all 18 sample baselines, but **all 15,195 artifact
URLs** point to `ms-feed-25.pkgs.visualstudio.com`, outside the exact approved
`https://packagefeedproxy.microsoft.io/pypi/simple` boundary. No eligible compatible
selection exists. PEP 700 upload dates, false yanked assertions and hashes do not
repair off-feed provenance or establish original publication/full compatibility.
Core-metadata sidecars/transitive requirements and selected SDK contracts remain
unverified. No package acquisition or installation was made for this alignment.
Cycle 2 retrieved only official Learn documentation and linked API prerequisites;
it did not retrieve public package metadata or artifacts.

Existing REST makes a **local model/tool workflow** available when an operator
supplies services; it does not fulfill the required SDK integration. Blocked
components include SDK project/Responses execution and Azure credentials as well
as JWT/identity-proxy configuration, OAuth/OBO, Teams Activity citation entities,
Agent365 notification routing/delivery and deployment/publishing/tenant hiring.
ACR, model, Search and identity infrastructure is not proof of SDK or hosted
execution. No speculative imports, vendoring or unverified REST removal was used
to disguise this blocker.

No cloud validation or mutations were performed. A configured project/model,
auth, Memory preview, delegated Work IQ and pre-created Search index/write/read
permissions are required for operator live validation.

The concrete continuation deployment dependency now has separate
[opt-in infrastructure RBAC and Python index setup](../../infra/README.md#continuation-index--explicit-opt-in).
This does not change the sample-derived runtime, provision hosting, or increase
default project privileges. The Search definition remains
`config/continuation-index.json`; offline validation is the provisioner's default.

## SDK-alignment verification — November 25, 2026

Documentation/Agents charter only changed; runtime, runtime tests, manifests and
constraints were preserved. The focused agent/runtime/memory suite passed
**59 tests**; all five runtime modules compiled in memory and imported without
SDK acquisition. Offline config validation passed; the package checker reported
`zero_dependency_repository` with `install_approved=false`. SDK imports, SDK/static
type compatibility, authenticated hosting and live cloud behavior were **not
verified**. Existing tests exercise REST contracts, not admitted SDK APIs.

Focused parent validation from the repository root (no installation):

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH PYTHONPATH=tests python -m unittest test_agent test_runtime test_memory -q
```

Cycle 2 repeated that targeted suite: **59 passed**, exit 0. Offline
`app --validate-config` returned `config_validated`, `cloud_contacted=false`.
All five existing runtime modules compiled in memory and imported successfully
with bytecode writing disabled; no SDK was imported or tested. Changes are
limited to README, runtime PRD, developer guide, this mapping and Agents charter.
Runtime/tests/configs and package-policy-owned files were not changed. The
previous package-checker result above belongs to cycle 1; no new package
admission, graph build, Memory SDK behavior or cloud validation is claimed.
