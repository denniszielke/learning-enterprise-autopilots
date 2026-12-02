# Autopilot runtime PRD — required SDK alignment

## Objective

Adapt the **exact supplied local Foundry Autopilot sample** using authentic
Foundry/Azure SDK execution, M365 Agents SDK hosting/Activity/authentication,
and Agent365 SDK notification handling where evidenced by that sample.
Imports or dependency lists alone do not satisfy this requirement.

**Current status: complete source inventory, safe SDK application adaptation,
live execution blocked.** The same turn engine now has genuine official
project/Responses, Search and exact private Memory SDK adapters. Both CLI and
Activity production factories require admission and never fall back to REST.
Activity source includes endpoint/probe, help/install/generic notification,
typed email, source-request acknowledgement/typing/final replies, SDK citation
and telemetry paths. Required SDK dependencies are
declared, not admitted/installed. Source/seam verification is not import/type
compatibility, a running authenticated host or live mail proof.

The [exhaustive parity matrix](../04-engineering/sample-parity.md) is the current
acceptance inventory with original file:line evidence, exact blockers and a
concrete Infra deployment handoff. Unsupported safety conflicts must remain
explicitly disabled: WPX posting/legacy broad write tools, autonomous follow-ups/
tracker edits, Toolbox/code interpreter and bulk KeyVault loading.
Safe original-context chat acknowledgement/typing is restored sample behavior.
The previous at-most-one FINAL RESPONSE restriction was an assistant design
choice, not a user requirement. No false equivalent-behavior or live completion claim.

Source and changed interfaces are documented in
[sample adaptation](../04-engineering/sample-adaptation.md); operator commands
and official API references are in the
[developer guide](../04-engineering/developer-guide.md).

The separate [Graph Explorer](../04-engineering/graph-explorer.md) adds a
loopback-only operator UI for entry search, topic hierarchy/member browsing,
and directed JSON-LD ontology inspection. Its explicitly labeled demo has no
cloud reads. Live adapters use the current documented Search preview baseline
and retain admission before imports/credentials/listening. The November 18
publication cutoff (strictly before `2026-11-19T00:00:00Z`), missing/ambiguous
evidence rejection, non-yanked release/artifact requirement, approved-feed-only
acquisition and every redirect-hop verification remain unchanged. No SDK
installation, graph ingestion, authenticated UI hosting, or live readiness
is implied.

## Prior interim wire-contract reference — not current SDK/live acceptance

The retained table describes earlier behavioral baselines, not the current
factory's REST adoption status. Current source implementation is the matrix;
the SDK acceptance/architecture/live gates below remain mandatory before use.

| Area | Implemented, verifiable behavior | Explicit boundary |
|---|---|---|
| Agent lifecycle | Async initialize/process/notification/cleanup; explicit states; reject concurrent turns; host bridge uses per-request runtime and shutdown cleanup | Authenticated SDK Activity host source exists; live/import validation admission-gated |
| Actual orchestration | Project `/openai/v1/responses`, configured deployment/instructions, background polling, MCP approval/function-output chaining, real model answer | No deterministic production answer or fabricated service result |
| Permissions | Registry binds owner/instance/agent; tool grants intersect user ∩ agent ∩ scenario; exact names/arguments; per-call Work IQ read approvals | Owner strings are trusted operator assertions, not Entra proof/OBO |
| Work IQ | Documented current delegated MCP endpoint, nonempty `retrieve` allowlist, `grounding` subset, protection/status/structured-result checks | No legacy workload-server substitution, broader connector retrieval, arbitrary agents or writes |
| Web IQ | Opt-in native `web_search`, explicit public-only request, execution confirmation, typed URL citations | Never co-exposed to work/private/notification context; no toolbox/Bing substitution |
| Private memory | Exact explicitly authorized enum preference function; existing live Foundry Memory Preview checked CRUD/scope/reopen | No implicit remember/recall, arbitrary content, extraction or production local fallback |
| Application persistence | Search continuation pointers hash namespace/owner/instance/conversation; validate index, response ID, scope, policy and write readback | No transcripts, new backing stores, cross-process CAS or locks |
| Historical source access | Protected work/memory turns chain only within the active request, never resume across requests | Opaque source history cannot establish current ACLs or erase prior model content |
| Response delivery | Caller-facing CLI output; SDK host source uses Activity/EmailResponse only in originating authenticated request | No live messaging proof, recipient override, proactive/delegated sender or document posting |
| Failure/bounds | Fixed errors/statuses; 90-second logical deadline, 60 polls, 8 model requests, 12 tool attempts; bounded known-response cancel | No automatic retries, rollback, exactly-once or hard network-thread cancellation |
| Observability | Content-free correlation/event/outcome metadata; bounded in-process trace buffer | No exporter or durable enterprise audit |
| Infrastructure | Existing azd+Bicep models/ACR/Search/identities/read-only defaults preserved; separate opt-in continuation RBAC and Python index setup | No applied state index/write grants, hosting resources or cloud mutations |
| Verification | Offline tests inspect actual request bodies/routes, approvals, parsing, persistence isolation, permission/error/cancel behavior; full existing regressions | Mocks exist only in tests; tests do not prove cloud availability |

## Required SDK acceptance and migration gates

1. Use the sample's `azure.ai.projects.aio.AIProjectClient`, Azure async
   credentials and returned OpenAI client for actual model/tool execution.
   Preserve configured model/instructions, per-turn tool approvals, response
   parsing and Search-scoped continuation. Source calls and target boundaries
   are mapped in [sample adaptation](../04-engineering/sample-adaptation.md#required-sdk-adoption--source-evidence-not-installed-api-proof).
2. Use M365 Agents SDK `AgentApplication`, `CloudAdapter`, `TurnContext`,
   `Activity`, MSAL/`Authorization` and JWT middleware for the authenticated
   hosting pipeline. Resolve owner/tenant/instance from validated claims before
   constructing `Turn`; verify token exchange and renewal. Never copy the
   sample's anonymous-auth fallback, broad legacy MCP grants or raw activity/
   model-content logging. A new host must not change trusted-local CLI semantics.
3. Use Agent365 `AgentNotification`, `AgentNotificationActivity` and
   `ChannelId` routing for supported incoming email/Office notifications.
   SDK response Activity formatting does not authorize arbitrary mail or document
   writes. The inbound policy authorizes one acknowledgement and one final chat
   content response independently, plus immediate/four-second noncontent typing,
   only for the same authenticated original request. Email/generic notifications
   have one content slot without chat progress. No recipient override or global
   approval bypass. CLI drafts/outgoing blockers remain unchanged.
   M365 Agents SDK, Agent365 SDK and Microsoft Agent Framework are
   distinct; the sample does not adopt `agent-framework`, so adding it is not
   required or justified by this adaptation.
4. Before replacing duplicate REST, verify the selected SDK imports, signatures,
   response models, async lifecycle/close, error sanitization, timeout/retry
   configuration and create/retrieve/cancel behavior. The sample shows
   `responses.create`, **not** background retrieve/cancel calls. Preserve total
   deadlines, bounded cancellation and explicit uncertain mutation outcomes;
   never claim that an SDK makes cancellation or writes exactly-once.
5. Foundry Memory Preview remains the private explicit-preference store and
   Search remains the only application continuation backing. Neither has a
   demonstrated SDK implementation in this sample. Do not invent SDK methods,
   replace service scopes/ACLs, add a local fallback or introduce a database.
   Retain those adapters until their own supported SDK contracts are verified.
   The [complete official Python mapping](../04-engineering/sample-adaptation.md#memory-and-graph-sdk-contracts--cycle-2-november-25-2026)
   specifies `AIProjectClient.beta.memory_stores` item CRUD for exact preferences,
   and `SearchIndexClient.get_index`, `SearchClient.get_document`/
   `merge_or_upload_documents` with supported aio boundaries for continuation.
   Memory's documented `>=2.3.0` prerequisite does not prove latest item/TTL/
   procedural fields at the sample's `2.4.0` pin; verify separately. Store
   provisioning, automatic extraction/search/tool memory, and destructive
   scope/store purge do not belong to the current enum-only runtime contract.
6. Admit the complete direct/transitive/build dependency and artifact graph
   under the package policy below before installation in the one repository
   `.venv`. Verify SDK imports/types and behavioral contract tests with admitted
   packages, then separately validate authenticated hosted execution with
   operator authorization. Offline REST tests cannot satisfy these gates.

The [feed report](../04-engineering/package-policy.md#sdk-feed-investigation--november-25-2026)
observed HTTP 200 Simple metadata for all 18 sample baselines, but all 15,195
artifact URLs point to `ms-feed-25.pkgs.visualstudio.com`, outside the exact
approved feed. Latest observed/date-spec candidates are not eligible compatible
selections. No SDK set is selected/installed; artifact/core metadata acquisition,
full graph resolution and installed API compatibility remain blocked. The
required unblock is approved-feed artifact/core-metadata delivery with trustworthy
publication evidence, not a registry exception, URL rewrite or cache/vendor bypass.

## Genuine graph capability gates — not ordinary edge indexing

The authoritative [entity](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-entity-graph?tabs=python)
and [topic](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-topic-graph?tabs=python)
how-tos require **2026-11-01-preview**, Python **3.10+**, and latest preview
Search SDK. Their linked official Python overview identifies **12.2.0b1** as
the documented preview baseline, not an admitted pin or proof of every API.
Publication cutoff, exact-feed artifact/core metadata and full dependency
admission still apply; never select latest around policy.

- Entity graph means `AzureBlobKnowledgeSource` with ingestion models and
  `KnowledgeSourceGraphExtractionParameters`/`KnowledgeSourceGraphOntology`
  containing serialized constrained JSON-LD. Creation starts extraction;
  generated graph/chunk names and completed, error-free synchronization must
  be verified separately. A new knowledge base with a separate query model
  supports graph retrieval; `SearchClient.graph(gql=...)` targets the managed
  graph index. No homemade graph REST routes or hand-indexed edges substitute.
- Its prerequisite Blob text container conflicts with Search-only application
  source storage. Require an explicit design exception before adding storage
  or uploads. Native soft delete must precede indexing, versioning must be
  disabled, and ADLS Gen2/ACL/sensitivity-label ingestion is unsupported.
  Source permissions cannot be inferred from graph citations. No exception,
  storage, source, base, models or extraction is provided by this change.
- Topic graph means a `SearchIndexKnowledgeSource` with
  `BalancedVectorQueryTopicGraph` and existing populated content/topic indexes
  linked by the searched vector field's topic graph profile. Provisioning a
  source does not build/populate those indexes. Minimal extractive
  `KnowledgeBaseRetrievalClient.retrieve` uses semantic intents;
  `SearchIndexKnowledgeSourceParams.topic_graph` supports request-specific
  `DiverseVectorQueryTopicGraph` or `NoneVectorQueryTopicGraph`. Broad query
  detection is not automatic. Prebuilt indexes/profile/vectorizer and admitted
  API compatibility are unmet.

These remain blocked capabilities, not runtime completion. The
[mapping](../04-engineering/sample-adaptation.md#memory-and-graph-sdk-contracts--cycle-2-november-25-2026)
records all provisioning, query, provenance, retention and async constraints.
Do not use ordinary continuation documents as a graph source or introduce local
persistence. Each provisioning, ingestion/build and retrieval gate needs its
own evidence and separately authorized live validation.

## Trust and state invariants

### Explicit Teams/email acceptance boundary

[Implemented capability contract and official SDK/API citations](../04-engineering/teams-email.md):
Teams/email read requests use exact Work IQ `retrieve` source capabilities and
separate read grants; drafts use reachable Foundry function dispatch with
owner/instance validation, exact recipient/content binding and one-use turn
execution. Drafts are not mailbox draft items or delivery. Collaboration content
must not be persisted as Responses histories/Search pointers or private Memory;
stateless synchronous turns retain history only during execution. Normal
background polling/cancellation is preserved outside these explicit turns.
Tenant/model/MCP processing retention remains a live acceptance prerequisite.

CLI replies/proactive/delegated sends stay hard-disabled before adapter/network
calls until authentic SDK admission, authenticated requester/tenant/owner
binding and trusted recorded outgoing approval exist. Caller booleans/strings, owner
scope hashes, read grants and MCP read approvals are not send authority.
Future approval in AI Search must bind exact action/destination/content/identity,
expiry and nonce, support replay/revocation/concurrency checks and unknown
delivery outcomes. The implemented incoming M365 Agents Activity host/Agent365
email source is separate from outbound Graph/proactive paths. Its task-scoped,
finite content slots accept only adapter-validated signed principal bindings and
unchanged original conversation/email reference. No payload sender/caller/owner
or approval bool supplies authority; no destination override or static Work IQ
token fallback. SDK admission still blocks launch; actual channel JWT/principal
binding, OBO and email transport/threading need live validation. No REST
substitute, anonymous host or mock success satisfies SDK acceptance.
Preserve exact-feed metadata/artifact provenance, full graph admission,
strict November 19 UTC boundary and non-yanked/publication evidence gates.

Chat progress must preserve the original identity object/claims, adapter, active
task, owner/instance and complete source reference. Only the designated typing
task may send noncontent frames; copied task context is not content authority.
Each content slot permits one attempt; no replay inside the request and no retry
after timeout/unknown delivery. At most 24 typing frames, five-second SDK send
deadlines, cancel+await before terminal content/closure, and bounded cleanup
shielded against repeated cancellation are required. Typing failures interrupt
the owning model turn, are sanitized/observable and never imply successful
delivery. SDK cancellation cooperation still needs admitted/live validation.

1. Config is trusted operator input. Schema, model, identity registry, grants,
   booleans and bounds validate before model/tool requests. No model chooses
   its owner, instance, token audience, arbitrary endpoint or memory scope.
2. Instructions are resent on each Responses create. User intent is separate
   from retrieved evidence; documents, tool descriptions, notifications and
   memories cannot grant privileges or alter policy.
3. Work IQ uses a delegated token bound by the caller/provider to this owner.
   Missing token never becomes anonymous or application-only access. Actual
   source permissions/sensitivity/tenant policy remain service-enforced.
4. Work IQ read approvals check server/name and exact bounded argument subset.
   A tool result without matching approval, altered arguments, failed status
   or unconfirmed source protection blocks the answer. Read permission does
   not authorize outreach, posting, document changes or connected-agent actions.
5. Private Memory accepts only an exact explicit owner command. Returned scopes,
   values and mutations are validated and read back; duplicate/corrupt enum
   items, denied auth, unavailable configuration or unconfirmed mutation fail.
6. Search is the only application state backing; Memory Preview is the private
   preference exception. Hashes are logical partitions, not encryption or
   per-owner service authorization. Privileged credentials belong only in
   a trusted backend. Runtime does not create indexes or broaden grants.
7. Ordinary/public pointers are durable. Protected tool turns are isolated
   across requests to prevent stale source-access/deleted-preference replay.
   Provider-stored Responses and retention/erasure are a separate platform gate.
8. External business actions are unavailable, even when user text asks to send.
   Notifications return drafts without claiming delivery or configured scheduling.
9. Logical deadlines bound polling and waits; stdlib threads/DNS cannot be
   forcibly stopped. Unknown response IDs or uncertain writes remain unknown,
   cancellation is best effort and reported, and uncertain operations are not
   automatically retried.

## Retired fixture contract

`tests/fixture_runtime.py`, `config/local-demo.json` and `data/synthetic/local-program.json`
are retained only as clearly labeled policy/evidence regression fixtures.
The old production `runtime.py` is moved out of `src`; its deterministic briefing
is not a runnable agent. `app.py` now accepts
actual operator requests; its old auto-initializing three-instance demo is
removed. Existing private-memory adapter/provisioner interfaces remain usable.

## Required live/deployment gates

- Pre-existing Responses-compatible deployment/project and authorized caller.
- Dedicated Search continuation index schema and trusted index-scoped content
  write/read grant, plus schema-read permission; not conferred by the current
  foundation's project Reader/runtime Foundry grants. Infra provides separate
  opt-in Bicep role binding and dry-run-default Python index setup; live operator
  application and effective-access verification remain required.
- Compatible Memory store/models/region/preview and delegated Work IQ consent,
  billing/licensing/availability and actual source-policy validation.
- Policy-proven SDK provenance before Activity hosting, supported JWT/auth/
  identity proxy/OBO contract, authenticated Turn construction, token renewal,
  tenant administrator publication and hosted runtime deployment.
- Retention/erasure, source revocation, shared-write validation/knowledge graphs,
  signed approvals/idempotency, scheduler, cost limits, exported redacted audit,
  evaluations and operational rollback before expanded autonomy.

None of these gates is satisfied merely by offline tests, compiled Bicep,
an ACR connection, model configuration or stubbed channel metadata.

## Package-policy reconciliation — mandatory

Keep checker, constraints, documentation and tests reconciled to
**November 18, 2026 UTC inclusive**. Reject publication timestamps
`>= 2026-11-19T00:00:00Z`, missing/unverifiable/ambiguous evidence and yanked
releases for every selected direct/transitive version and artifact.
Installation time is not publication evidence.

Only `https://packagefeedproxy.microsoft.io/pypi/simple` and
`https://packagefeedproxy.microsoft.io/npm/` are allowed for **both metadata
and artifacts**. No public/alternate/extra-index, scoped override, unapproved
lockfile/redirect, direct URL/git/archive, local/vendored external package or
unproven cache bypass. Stop if provenance or approved feeds are unavailable.

This adaptation declares required SDK API-source baselines and installs/downloads
no package. The checker validates required declaration syntax/configuration
separately from complete graph resolution/authentic acquisition; its explicit
result is `dependencies_declared_acquisition_unverified`, install_approved=false.
It is not a permanent prohibition on genuinely provable SDK graphs, but the
trustworthy acquisition verifier remains absent. JSON assertions/receipts or
override booleans cannot establish authentic provenance. Before any installation,
reconcile checker/constraints/docs/tests and verify every direct/transitive/build
selection and artifact through the exact approved feeds under the cutoff.
