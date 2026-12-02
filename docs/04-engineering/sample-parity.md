# Exhaustive application-source parity audit — November 25, 2026

## Verdict and scope

**Cycle1 inventory retained; safe SDK application source adapted; live execution BLOCKED.
Unrestricted sample behavior is not fully equivalent.** Resumed runtime work
restores source-scoped chat acknowledgement, immediate/four-second typing and
final response. The earlier at-most-one FINAL RESPONSE restriction was an
assistant design choice, **not a user instruction**. The disabled behaviors
below are real source deltas, not deferred successes. All production CLI/Activity
factories now require admission and use the **same** turn engine with official
SDK adapters; they do not fall back to the retained REST test/legacy adapters.
No installation, SDK runtime/type validation, cloud provisioning or live send
was performed. No task scheduler, Graph sender or Agent Framework was invented.

Source prefix **S** below is the exact application subtree:
`/Users/dennis/hack/foundry-samples/samples/python/foundry-autopilot-agent/src/hello_world_a365_agent/`.
Every original reference is `S/<file>:<original lines>`, not local line numbers.
**Cycle2 current evidence:** the exact `host_agent_server.py` was read and its
original physical lines checked with numbered output. It has **673 lines** and
SHA256 `2ac61bf4c47e41759e98d9a68392fb17c9edc371686b4ffdd10c80a5cd916a8f`.
All six fingerprints in [sample-adaptation](sample-adaptation.md) were recomputed
and match; this does not mean every other source file was reread this cycle.
The discrepancies are citation errors, not evidence of a changed host:
POST registration is **639**, GET message probe **640**, health routes **641–644**,
startup/shutdown **650–651**, listener/port shift **653–660**, and run/signals/
KeyboardInterrupt **670–673**. Infra's prior `590–710` read window ended at EOF
673; it is not a competing source revision or an exact behavior mapping.

**Dockerfile correction:** `S/Dockerfile` is absent, but the exact
`S/foundry-infra/Dockerfile` exists and was read during the deployment work.
Earlier subtree-absence claims resulted from an incomplete lookup. It proves
IdentityProxyManager, uppercase SERVICE_CONNECTION, indexed bot connection
scope and space-delimited AGENTIC handler scope. Its public base/pip behavior
was inspected but deliberately not adopted. No `.env` secret values were read.

**Inherited cycle1 evidence, not a new broad inventory:** full reads of eight
Python files, the tool manifest, dependency/ignore files and the environment
variable-name/template contract were previously reported. The corrected nested
Dockerfile is now part of verified deployment source evidence. The original inventory reported no additional
application-owned imports outside this subtree:
the three local helpers are `agent_interface`, `email_channel_compat`,
`request_correlation`; other imports are external SDK/library modules.
No installed/cached SDK source, wheels, personal state or `.env` was read/copied.
The subtree contains no README; earlier broader sample documentation references
in sample-adaptation are historical inspection records, not this audit's scope.

Local paths below are relative to `src/program_coordinator/` unless
prefixed `config/`, `scripts/`, `docs/` or `tests/`.

Statuses: **S** = genuine SDK call/application source, admission/runtime unverified;
**A** = explicit supported adaptation (not identical sample behavior);
**D** = explicitly disabled safety conflict; **B** = unmet external/API/deployment
prerequisite; **N** = absent/unreachable in the sample, no feature invented.
Every S/A execution also requires the package/runtime/live gates below.

## Every reachable endpoint, handler and response path

| Original sample file:lines | Actual behavior | Local implementation/status | Exact remaining blocker or override |
|---|---|---|---|
| `host_agent_server.py:553-596,639` (SDK dispatch `585-587`) | POST `/activity/messages` → SDK `start_agent_process` | **S** `activity_host._build_application.entry_point`; alias to POST `/api/messages` | SDK middleware/imports/channel identity unverified; no handcrafted Activity HTTP implementation |
| `host_agent_server.py:640` | GET `/activity/messages` probe | **S** same module `message_probe` | Remains JWT-protected; sample only bypassed root/health probes |
| `host_agent_server.py:598-608,641-644` | GET `/`, `/liveness`, `/readiness`, `/api/health` | **S/A** `root`, `health`; GET-only probe JWT bypass | Reports application availability/closing, not model/Search/mail health; per-request runtime replaces shared agent singleton |
| `host_agent_server.py:523-544,610-634` | Optional JWT middleware; anonymous fallback when auth incomplete | **S/D** required JWT middleware + `AuthenticatedAdapter` + `IdentityMiddleware` | Anonymous mode intentionally impossible; audience/tenant/issuer/principal binding required before connector construction |
| `host_agent_server.py:358-365` | `/help`, conversationUpdate `membersAdded` greeting | **S/A** `agent_app.message`, `.conversation_update` → `bridge.help` | Original context only; no model call or new owner binding; fixed program-specific greeting |
| `host_agent_server.py:367-385` | installationUpdate add/remove acknowledgements | **S/A** `.activity("installationUpdate")` → `bridge.installation` | Authenticated known Teams route; unknown actions fail; no installation grants, scheduling or deregistration side effects |
| `host_agent_server.py:387-438` (filter `394-396`, model `426-432`); `agent.py:261-318` | Nonempty ordinary message → Responses; `/help` excluded from model | **S/A** `bridge.dispatch` → existing `Turn` engine | Empty message explicit 400 rather than silent return; sender display name is not personalized authority |
| `host_agent_server.py:400-407`; `email_channel_compat.py:16-32,42-106`; `agent.py:280-295` | Ordinary email message prompts model to use mail tools, no host chat result | **D/A** ordinary email route requires typed notification; canonical `agents:email` dispatch below | Legacy `email`/productinfo-only inference cannot mint email authority; no Mail MCP sending |
| `host_agent_server.py:409-438` | Chat acknowledgement + immediate typing + 4-second typing loop + final markdown | **S/A** independent one-attempt acknowledgement/final slots; `Activity(type="typing")` on the authenticated original context | Noncontent typing is not action approval. At most 24 frames, five-second SDK sends; cancel/await timer **before** terminal content, not after as in sample. Failures/unknown delivery interrupt the owner turn, never retry. SDK cancellation/transport still unverified |
| `host_agent_server.py:81-95`; `agent.py:839-867` | Markdown Activity; output_text fallback; client citation metadata | **S/A** `response_format`, `agent._answer`, `activity_host.message_activity` | Typed assistant output required; empty/refusal/malformed output fails instead of unverified “Done.” |
| `agent.py:870-968` | Recursively collect citations, parse JSON output/result, merge raw links, numbered references capped at 20 | **S/A** `annotation_citations`, `append_references`, SDK `ClientCitation`/`ClientCitationAppearance`/`add_ai_metadata` | URL credentials/control chars rejected; bounded depth/JSON; naked URLs are not upgraded to grounded tool evidence; longest-first replacement fixes URL-prefix collisions |
| `host_agent_server.py:451-500`; `agent.py:333-398` | Agent365 wildcard `agents:*` routing; email, WPX, generic fallback | **S/A** typed email route then wildcard `AgentNotification.on_agent_notification` → `bridge.notification` | Trusted binding still restricts exact channel/recipient/service URL; no wildcard owner authority |
| `agent.py:348-374`; `host_agent_server.py:485-490` | Email notification → model → HTML `EmailResponse` Activity | **S/A** typed `.email` IDs/body; escaped subject/text → actual `EmailResponse.create_email_response_activity` | One original Activity/email thread only; no recipients/CC/BCC, arbitrary mail send or reply-all assertion; live workload threading unverified |
| `agent.py:400-497,517-592` | WPX payload aliases; document/comment/parent ID; first attachment URL; Word/Excel/PowerPoint inference; GetDocumentContent then ReplyToComment; suppress chat output | **D** `bridge.notification` explicit `document_reply_approval_unavailable` before model/token/tool/send | No approved exact document-write tool or trusted one-use Search approval; legacy Word/Excel write scopes prohibited. PowerPoint MCP server is **not** in the actual manifest. No chat answer masquerades as comment posting |
| `agent.py:500-530`; `email_channel_compat.py:35-39,75-106` | Typed/fallback WPX detection, entity aliases/casing | **A/D** all four source payload aliases, case-insensitive WPX Activity entities and notification-kind family recognized; posting denied before output | Aliased document extraction/product inference has no authorized write consumer and is not recreated merely to claim parity. Productinfo email is detected only to reject untyped routing, never to grant email authority or send chat progress |
| `agent.py:383-394`; `host_agent_server.py:492-495` | Generic notification text or “Notification received: type”, returned via current context | **S/A** source `notification.text` first, Activity text fallback, bounded `generic` notification turn; exact bound `agents`/subchannel | One content reply, no chat progress; stateless. Payload lifecycle/user metadata cannot change registry, grant permissions, schedule or authorize private memory |
| `host_agent_server.py:451-500` | Wildcard may receive lifecycle/calendar/other agents notifications | **A/N** generic route only; base `agents` supported if registered | No dedicated lifecycle/calendar processing in this sample. Calendar MCP entry is a tool server, not a calendar event handler; SDK convenience decorators not added as fabricated sample behavior |
| `host_agent_server.py:335-347` | Read recipient tenant/agent IDs for logging; missing-agent reply | **A** trusted signed identity registry; per-request runtime construction failure sanitized | Payload recipient IDs are route data only, never owner authority; no identity/source dumps |
| `host_agent_server.py:440-449,496-500`; `agent.py:313-318,395-398` | Error replies include exception/session details | **A** fixed sanitized response/HTTP reason; safe event logging; uncertain consumed sends return `activity_delivery_unconfirmed` (502) | No raw exception, session ID, prompt, token or notification serialization in diagnostics; uncertain sends never retried or reported as successful delivery |

## Tools, authentication, state and lifecycle

| Original sample file:lines | Actual behavior | Local implementation/status | Exact remaining blocker or override |
|---|---|---|---|
| `agent_interface.py:18-50`; `agent.py:245-255`; `host_agent_server.py:246-256,506-517` | ABC inheritance; async initialize/process/cleanup; one shared agent | **S/A** same `AgentInterface`/`FoundryDigitalWorkerAgent`; per-request SDK resources and explicit lifecycle | SDK project/OpenAI/Search/credential objects close in reverse order, including partial initialization. Cleanup errors explicit and bounded; no fake agent implementation |
| `agent.py:148-203` | Project endpoint/model aliases; optional instance managed identity; default credential and constructor-only CLI fallback | **S/A** `sdk_runtime.build_runtime`; official aio project/default/managed identity clients | Endpoint/model aliases preserved; no silent credential fallback. No browser/login/installation attempted; delegated owner identity remains separate from project managed identity |
| `agent.py:170-174,659-699` | `AIProjectClient.get_openai_client`, awaited Responses create, typed model_dump/output_text; APIStatusError | **S/A** `SDKResponses` into existing engine | SDK API source verified, installed compatible versions unavailable; retries disabled, deadline propagated, errors sanitized; no direct REST replacement |
| `agent.py:628-699` | Synchronous-result Responses request with instructions, input, per-turn tools, previous_response_id | **S/A** single existing turn engine; official create/retrieve/cancel | Existing bounded background/poll/cancel is an adaptation, not a sample call. Source verified independently in OpenAI v2.8.1; no parallel CLI/host engines |
| `agent.py:205-239`; `ToolingManifest.json:1-40` | Load six MCP servers; missing/malformed manifest logs/returns empty | **A/D** closed `config/agent.json`, current Work IQ only | No missing-config success; no broad legacy bundle. Actual servers: Word, MailTools, ODSP, Teams, Excel, Calendar. **No PowerPoint, Azure DevOps, Work IQ or native code interpreter entry** in this manifest |
| `ToolingManifest.json:4-37` | Word/Mail/OneDriveSharepoint/Teams/Excel/Calendar `.All` scopes and common audience | **D/A** current Work IQ delegated `retrieve` plus exact read grants | Sample manifest `scope`/`audience` fields are **not used** by `_build_mcp_tools` to narrow tokens; cannot relabel `.All` as read-only permission |
| `agent.py:217-232` | Substitute URL `{organization}` with escaped ADO organization or skip server | **N/A** no ADO server exists in actual manifest; closed configuration accepts no arbitrary server | No enterprise ADO integration claimed; unused template support is not a reachable tool in supplied config |
| `agent.py:53-54,701-794` | Default MCP audience `ea9ffc3e-8a23-4a7d-836d-234d7c7565c1/.default`; per-scope transient token cache; async Authorization.exchange_token | **S/A** host per-owner awaited OBO exchange for `api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask` | Actual requester/agentic identity-proxy semantics/tenant consent unverified; token acquired only when effective grants permit Work IQ; no static hosted-token or anonymous fallback |
| `agent.py:728-750` | MCP headers, descriptions, require_approval=never; missing bearer still exposes server | **D/A** allowed_tools=`["retrieve"]`, require_approval=`always`, current server, exact argument checks | Effective owner∩agent∩scenario grants; discovery must include retrieve; result status/protection/approval pairing checked. Missing token fails before tool exposure |
| `agent.py:296-327` | Regex detects explicit outbound Teams request, ordinary Teams omits Teams server | **A/D** direct current-context answer; explicit caller-bound draft function/read command | Regex is not send authorization. CLI reply/proactive/delegated sends fail before SDK/model/token/network regardless of send grants |
| `agent.py:59-145` | Onboarding/task summaries; standing proactive owner follow-ups/email; task tracker updates | **A/D** program prompt/clarification/evidence summaries preserved; no send/update mandate | Task sources required; silence never completion. Arbitrary follow-ups, tracker edits and sends require unavailable approved action service; owner text cannot grant it |
| `agent.py:177,753-765` | Optional Toolbox MCP, Azure token `https://ai.azure.com/.default`, web search/code interpreter advertised | **D/A** native Web IQ only for explicitly isolated public request | Toolbox/code interpreter not exposed: arbitrary endpoint/tool discovery and egress are outside current grants. No Toolbox, code execution sandbox or scheduling configured |
| `agent.py:180-181,800-832` | Durable home-directory `.a365agent/<base64>.responseid`, load/save warnings | **S/A** official aio `SDKContinuations.get_document`/`merge_or_upload_documents` + schema-read client | Search-only durable application data; owner/instance/conversation/policy hash and readback. No local files/cache/database; no CAS/exactly-once claim |
| `host_agent_server.py:292,298-300,325-330` | SDK MemoryStorage for transient SDK state | **S/A** transient SDK turn/auth MemoryStorage only | Not application sessions, preferences or an alternate durable store |
| No sample Memory/Search client calls | Private preference Memory Preview and Search SDK adaptation required by this architecture | **S/B** `SDKMemory` exact list/create/get/update/delete; `SDKContinuations` | Latest Memory CRUD source verified at projects 2.11.0, not asserted at sample 2.4.0. Explicit enums/private scope and readback preserved; no extraction, purge or local fallback |
| No sample entity/topic graph behavior | Genuine Search graph architecture extensions | **B** existing documented/provisioner gates unchanged | Entity Blob source exception unresolved; topic populated/vector-linked indexes absent; preview source/import/API/admission/build/retrieval unmet. Ordinary edges are not a graph |
| `host_agent_server.py:650-651,670-673`; `agent.py:248-255` | Startup/shutdown, close, KeyboardInterrupt handling | **S/A** SIGINT/SIGTERM aiohttp host; active-turn cancel/await; timer stopped before terminal content/closure; shielded bounded resource cleanup | Repeated request/shutdown cancellation cannot bypass cooperative cleanup. Fixed-port contract; sanitized cleanup/shutdown failures explicit, uncertain outcomes not retried. SDK cancellation cooperation needs admission/live evidence |
| No sample background Responses/poll/timeout limiter | Existing UX bounded polling, tools/requests and cancellation | **S/A** same engine defaults 90s/60 polls/8 requests/12 tool attempts/2000 tokens | No claim of remote rollback, unknown response cancellation or hard exactly-once. Stateless notification/messaging turns must complete synchronously |
| `agent.py:150-187`; `host_agent_server.py:653-660` | Env endpoint/model/instance/host/port; default all interfaces; if port busy choose port+1 | **A/D** same environment aliases, validated loopback:8088 default, explicit 0.0.0.0 container listener | Port-shifting disabled to preserve registered callback/probe contract; invalid HOST/PORT fail before SDK/auth construction, including offline validation; bind failures cannot advertise another endpoint |
| `main.py:16-27`; `__main__.py:5-8` | Package executable launches host | **S/A** `python -m src.program_coordinator`; existing `.app` CLI retained | Both execution factories admission-gated. Offline `--validate-config` is not running/authenticated/cloud evidence |

## Configuration, telemetry and deployment

| Original sample file:lines | Actual behavior | Local implementation/status | Exact remaining blocker or override |
|---|---|---|---|
| `host_agent_server.py:150-169,233` | Optional KeyVaultName/KEY_VAULT_NAME: enumerate every secret, replace `--` with `__`, setdefault env; warn and continue | **D** `create_application`: `key_vault_bulk_loading_disabled` | Bulk secret enumeration/arbitrary auth configuration injection prohibited. Infra must supply explicitly approved secret bindings externally; no vault calls or reads here |
| `host_agent_server.py:172-213,234` | Optional AppInsights aliases, configure_azure_monitor, AIProjectInstrumentor, HTTPXClientInstrumentor; optional project-ID SpanProcessor | **S/A/D** `telemetry.configure`; actual official SDK calls, opt-in | Requires admission; prompt/header capture refused, fixed agent/HTTP status attributes only; no project/resource identity or raw message capture. Exporter/import/delivery unverified |
| `request_correlation.py:29-82,88-137`; `host_agent_server.py:553-596` | Traceparent carried through adapter, HTTP/server + invoke_agent spans, optional model/input/output content | **S/A** context-local request/turn `Telemetry`; fixed error status with record_exception=False | Traceparent-only input; no baggage/token/raw activity/source/model logging. No durable audit; SDK task-propagation/export behavior needs runtime evidence |
| `host_agent_server.py:119-134`; `.env.example` variable-name contract | LOG_LEVEL logging and dedicated SDK console handler | **A/D** fixed-label local diagnostics, no SDK debug dumping | Project console/OpenAI/content logging overrides rejected before client construction. No source/PII dump or duplicate global logging handlers |
| `host_agent_server.py:216-238,281,292-300,315-323,523-544`; `foundry-infra/Dockerfile` | Blueprint → service connection ID; MSAL/Authorization, named handler, exact bot scope | **S/A** trusted late-bound blueprint binding; uppercase IdentityProxyManager/AgenticUserAuthorization and correct string/index scope forms generated and validated | Literal configuration is verified in the nested Dockerfile. Installed SDK/proxy/OBO behavior remains admission-blocked. Instance client and principal IDs are mapped separately through SDK AgentIdentity |
| `pyproject.toml:7-43`; `requirements.txt:1-27` | Unconstrained SDK graph; projects==2.4.0, hatchling build, script | **A/B** required API-source baselines declared in root pyproject; standard-library source packaging implemented, no build backend/install workflow admitted | Compatible direct/transitive/build/artifact graph and original non-yanked publication unverifiable; declarations≠selection≠acquisition≠imports; source tar≠installed wheel |
| `.dockerignore:1-10`; `host_agent_server.py:639-644,650-660,670-673`; `foundry-infra/Dockerfile` | Host/alias/probes/8088, proxy scope and public base/pip source verified | **S/A/B** ACR-only source context plus SDK lifecycle in `scripts/deploy_application.py`; [operator workflow](../../infra/deployment.md) | Public install recipe not adopted. Full environment JSON actually reaches the host without a fictitious mount; image provenance and live build/hosting remain blocked |
| No admin/scheduler/queue endpoints or jobs | No implemented scheduling/background task service or admin API | **N** none added | Only restored bounded source-request typing loop and existing bounded model lifecycle; do not claim recurring monitoring, lifecycle administration or a calendar scheduler |
| `agent.py:971-974`; `host_agent_server.py:98-116` | `_now_epoch`, extra WPX helper defined but not called | **N** no port needed | Unreachable helper definitions are inventoried, not advertised as features |

## Final grouping and explicit source deltas

The exhaustive matrix retains **45 contract rows**, grouped below. Rows may
combine S/A/D/B subcontracts; these are not additive counts of independent
features or runtime successes.

| Group | Audited rows / outcome | Final local contract |
|---|---|---|
| Endpoints, commands, notifications, responses | 18; permitted SDK source S/A, unsafe branches D | `activity_host.py`, `response_format.py`, existing `agent.py` engine; original-context replies only |
| Tools, auth, state, lifecycle | 19; S/A with explicit D/B/N | `sdk_runtime.py` composes the same engine for CLI and Activity; aio SDK Responses/Search/private Memory; Search-only durability |
| Configuration, telemetry, packaging/deployment | 8; S/A/D/B/N | `telemetry.py`; Infra deterministic allowlisted source tar, optional ACR-digest recipe, validated fixed listener; no deployment service |
| Disabled supported sample behavior | **10 policy families**, enumerated below (overlap matrix rows) | Explicit source differences, not “complete parity” or only missing live evidence |
| Genuine SDK runtime and delivery | B; **no admitted/imported/live execution evidence** | Authentic complete dependency graph, actual signatures/interoperability, tenant/JWT/OBO/channel/transport validation required |
| Image, hosting, registration, graphs | B; offline source artifact exists only | Image/runtime provenance/build/push, actual workload/identity/callback/registration API, Search graph prerequisites unresolved |

Disabled supported behavior, counted as nine policy families rather than tool
instances or duplicate matrix mentions:

1. Anonymous/incomplete auth and silent credential fallback
   (`host_agent_server.py:523-544,623-633`; `agent.py:148-203`).
2. Broad legacy/write MCP bundle, `.All`/default tokens, missing-bearer exposure
   and `require_approval=never` (`ToolingManifest.json:1-40`; `agent.py:701-794`).
3. Ordinary-email/productinfo inference and Mail MCP delivery in place of typed
   authorized inbound email (`host_agent_server.py:400-407`; `agent.py:280-295`).
4. WPX GetDocumentContent/ReplyToComment and alias/product-inferred write flow
   (`agent.py:400-592`); denial occurs before model/token/tool/send.
5. Standing proactive owner follow-ups, arbitrary Teams/email sends and tracker
   edits (`agent.py:59-145,296-327`); no scheduler/approval service is fabricated.
6. Optional Toolbox MCP/code interpreter/arbitrary tool endpoint egress
   (`agent.py:177,753-765`); isolated opt-in public Web IQ is an adaptation.
7. Bulk Key Vault enumeration/config injection
   (`host_agent_server.py:150-169,233`); explicit external secret bindings only.
8. Raw request/message/session/config dumps and content-capturing telemetry
   (`host_agent_server.py:172-213,302-323,398,440-449,553-596`);
   sanitized diagnostics/content-free telemetry replace them.
9. Automatic port shift and implicit all-interface binding
    (`host_agent_server.py:653-660`); validated loopback default or explicit
    container `0.0.0.0:8088`, no registration/probe mismatch.

Other **supported adaptations**, not missing sample equivalence hidden by SDK
names: shared singleton → per-request scoped lifecycle; home response-ID files
→ Search/readback; typed bounded responses/citations instead of silent “Done”;
GET-only process probes; bounded Responses poll/cancel instead of sample
create-only; fixed program greeting/instructions; current read/draft contracts
instead of legacy writable tools. Exact private Foundry Memory and entity/topic
graphs are architecture extensions absent from the sample, not sample features
claimed implemented by its transient MemoryStorage.

**Final verdict:** permitted application-source contracts are implemented and
focused-tested; nine supported sample policy families are explicitly disabled;
genuine SDK runtime, delivery and deployment remain live-blocked. Full
unrestricted sample parity is **not** complete.

## SDK API grounding, not admission

The source has **real** SDK API calls. Tests use minimal application composition
seams and typed-result attributes; they never register fake SDK packages or
pretend to execute a JWT validator. No vendored SDK implementation exists.

| Contract | Additional immutable source examined | What is verified / not verified |
|---|---|---|
| Sample aio project/OpenAI construction/create | Original `agent.py:27-35,170-174,659-699` | Original application call sites, not installed types |
| Project client configuration, beta Memory CRUD, MemoryItem datetime/delete result | [Azure SDK projects 2.11.0](https://github.com/Azure/azure-sdk-for-python/tree/azure-ai-projects_2.11.0/sdk/ai/azure-ai-projects/azure/ai/projects), `aio/_patch.py`, `aio/_client.py`, `aio/operations/_operations.py`, `models/_models.py` | get_openai_client kwargs/auth scope, default v1; beta preview does not require allow_preview; awaited CRUD, AsyncItemPaged, aware datetime and result fields. Package publication/admission and compatibility with other SDKs **unverified** |
| Create/retrieve/cancel, per-request timeout/background/store, typed model_dump | [OpenAI v2.8.1 Responses source](https://github.com/openai/openai-python/blob/v2.8.1/src/openai/resources/responses/responses.py) | Actual AsyncResponses signatures; sample itself only calls create. This is an API-source baseline, **not** an age-eligible selected distribution |
| Continuation get/merge/read schema/close | [Search 11.6.0 aio source](https://github.com/Azure/azure-sdk-for-python/tree/azure-search-documents_11.6.0/sdk/search/azure-search-documents/azure/search/documents), `aio/_search_client_async.py`, `indexes/aio/_search_index_client.py` | Genuine get_document/merge_or_upload_documents/get_index/close surfaces. Selected 2025-09-01 service-version/import/field compatibility still unverified; 12.2.0b1 raw source-tag probes returned 404, no guessed graph API used |
| Deployment connection GET/PUT/readback | [Cognitive Services 13.7.0](https://github.com/Azure/azure-sdk-for-python/tree/azure-mgmt-cognitiveservices_13.7.0/sdk/cognitiveservices/azure-mgmt-cognitiveservices/azure/mgmt/cognitiveservices), `aio/operations/_project_connections_operations.py`, `models/_models_py3.py` | Exact scoped `get/create` (PUT create/replacement), update PATCH/list, typed keyless ACR ManagedIdentity and Search AAD models. Source-adopted, not installed/serialized/live-validated. AIProjectClient connections get/list only |
| Deployment Memory store creation/TTL/readback | Projects 2.11.0 `aio/operations/_operations.py`, `operations/_patch.py`, `models/_models.py` | `beta.memory_stores.get/create`, default definition/options, timedelta TTL, aware dates; description/metadata-only update cannot migrate TTL. Admission blocks import/apply |
| Deployment ordinary continuation index | Search 11.6.0 `indexes/aio/_search_index_client.py`, `indexes/models/_index.py`, `indexes/_generated/operations/_indexes_operations.py` | `get_index/create_index`, SearchIndex/SearchField, hidden=False ↔ retrievable=True; actual create-only POST default 2025-09-01, not upsert/conditional PUT. No graph feature inference |
| Deployment scoped authentication/lifecycle | [Identity 1.25.1 aio CLI source](https://github.com/Azure/azure-sdk-for-python/blob/azure-identity_1.25.1/sdk/identity/azure-identity/azure/identity/aio/_credentials/azure_cli.py) | Subscription keyword verified (absent in 1.17.0), no ambient fallback/wildcard tenant, all audiences preacquired, no retry and finite async cleanup/deadline; admission before official imports |
| Host/auth/Activity/citations | Official M365 Agents v1.9.0 source linked in [Teams/email](teams-email.md) plus original host/correlation code | Source contracts only; candidate dev SDK interoperability/authenticated request semantics remain unverified |
| Typed email/WPX/generic notification wrapper | [Agent365 v2.0.0](https://github.com/microsoft/Agent365-python/tree/v2.0.0/libraries/microsoft-agents-a365-notifications/microsoft_agents_a365/notifications), `agent_notification.py`, `models/agent_notification_activity.py` | Original Activity wrapper, email/WPX fields and wildcard routing confirmed; not live notification validation or delivery |

There is no Microsoft Agent Framework import or dependency in the exact sample.
M365 Agents hosting/auth, Agent365 notifications, and direct Foundry Responses
are distinct. Private Memory CRUD and Search continuity are architecture
adaptations, not renamed sample features.

**Dependency decisions:** root `pyproject.toml` requires Python >=3.11 and
declares 16 runtime/deployment requirements, not a selected graph: projects >=2.11.0,
Identity >=1.25.1, management Cognitive Services >=13.7.0, Search >=11.6.0,
OpenAI >=2.8.1, aiohttp >=3.10; the four
M365 hosting/core/MSAL/Activity packages >=1.9.0; Agent365 notifications >=2.0.0;
and five Azure/OpenTelemetry requirements for the opt-in source telemetry
contract. Projects 2.11.0 is the separately examined CRUD API-source baseline,
not proof that the sample's 2.4.0 pin supports it. Search 11.6.0 grounds ordinary
continuation calls, not native graph support (the separate 12.2.0b1 preview
prerequisites remain blocked). `constraints.txt` contains policy only: no
versions/artifacts selected. No hatchling/build backend, wheel install workflow,
new framework or package acquisition was added; stdlib source packaging is not
a substitute for admitting the full runtime/transitive/build graph.

## Application hosting/package/deploy contract — bounded Infra implementation

**Newly complete source behavior:** `scripts.package_application` validates and
emits a deterministic, SHA256-inventoried source tar. Supplying explicit
same-registry ACR runtime-digest/output-tag references additionally emits a
usable container context/Dockerfile with non-root UID, fixed 8088 listener,
readiness probe and the genuine Activity module entrypoint. It never installs
packages, copies a local SDK environment or invokes an image/cloud tool.
Nine new targeted packaging/listener tests pass; no previous baseline repeated.
See [exact commands, evidence and remaining gates](../../infra/application.md).

1. **Local Activity host**: official aiohttp/M365 SDK process listening on
   loopback:8088; canonical `/api/messages` and sample alias `/activity/messages`.
   `HOST=0.0.0.0 PORT=8088` is the explicit container listener contract. No automatic
   port shift. Health routes above are application/process probes only.
2. **M365/Agent365 registration**: separately administered tenant blueprint/
   instance, authenticated callback, route/recipient/principal bindings, agentic
   user OBO/consent, workload enablement and hiring. An Activity process is **not**
   registration/publishing, and a sender payload is not an Entra owner.
3. **Foundry Agent Service execution**: direct SDK Responses requests here do
   **not** create/start hosted agent versions/sessions. The sample's container
   entrypoint alone does not implement that management API. Foundry-hosted
   deployment/Activity Protocol version registration must be verified separately.
4. **Artifact — implemented source contract**: context includes only enumerated
   single-engine application modules, admission checker, validated manifests/
   feed settings and license notice. No unused prompt blueprint or placeholder
   JSON is shipped; Python injects trusted agent/host JSON in hosted environment.
   `.env*`, `.venv`, caches, personal data, histories, logs and fixtures are
   excluded. Source/ancestor symlinks, overwritten/escaping output paths and
   invalid manifest/image references fail closed. The optional sole base/runtime
   is ACR-pinned by digest; planned output is in the same operator-selected ACR.
   Reference syntax is **not** image/dependency provenance. `--build`, `--push`
   and `--deploy` fail before source access or execution. Actual OCI image,
   installed wheel/build graph and SDK/runtime admission remain **B**.
5. **Deployment split**: preserve azd+Bicep model/ACR/Search/identity/RBAC resources.
   `azure.yaml` remains infrastructure-only, with no fake service; only explanatory
   comments changed. Bicep resources, models/budgets, scoped RBAC and identity
   distinctions are unchanged. No paid hosting workload silently added.
   Runtime config/port/probes are in the recipe, not an ARM hosting claim.
   Resumed Infra source now replaces connection/Memory/ordinary Search REST apply
   with actual official async SDKs and typed models, a shared admission-first
   lifecycle, all-audience preauthentication and confirmed readback. Dry-run is
   stdlib; all apply remains admission-blocked before imports/tokens. SDK import/
   serialization/interoperability and live success are unverified.
   Source now implements projects 2.11.0 hosted Activity 2.0.0 versions,
   actual instance/blueprint principal/client mapping, public BotServiceRbac,
   publishing/readback, Graph delegated consent reads and version-bound session
   start/stop. [Deployment](../../infra/deployment.md) records precise contracts.
   These calls are still admission-gated and unvalidated live; no Toolbox is
   fabricated for delegated Work IQ, no tenant hiring API is guessed.
6. **Storage**: application/vector/entity/edge/session data remain Search-owned;
   private Foundry Memory Preview is the only preference exception. Native
   graph prerequisites are unresolved, not replaced with edge documents or Blob
   uploads. SDK transient auth/turn state is not a persistence exception.

Infra inspected the application-owned pyproject, requirements, ignore file and
host tail; Agents reverified the whole host's exact numbered lines this cycle.
The corrected nested `foundry-infra/Dockerfile` is verified source evidence.
The new recipe follows its Activity configuration but rejects public acquisition.
The offline source
package/listener contract is implemented and tested; SDK hosting source is adapted,
actual artifact execution and remote hosting/registration remain blocked.
Deployment SDK **source adoption** is now implemented; its admission/import/
serializer/live validation remains blocked, not an excuse for retaining REST.

Resumed Infra validation: **31 focused deployment tests pass**, no failures or
skips; actual checker confirms valid 16 dependency declarations but denied
installation. Provisioning dry-runs remain stdlib/no-cloud. See
[deployment source, commands, artifact hashes and irreducible gates](../../infra/application.md).
No compiler/graph/Bicep edits or infrastructure baseline reruns were performed
by Infra in this resumed scope.

## Package gate and operator commands

Known prior investigation: all 19 approved Simple metadata endpoints responded
200, but advertised artifacts were off-feed at
`ms-feed-25.pkgs.visualstudio.com`; original publication and full graph were
unverifiable. This audit performed **no repeat feed/artifact requests**.
Only exact `https://packagefeedproxy.microsoft.io/pypi/simple` metadata **and**
artifacts may be admitted, authentic non-yanked publication strictly before
`2026-11-19T00:00:00Z`, including every transitive/build dependency/artifact/hop.

The checker now distinguishes valid **required declarations** from admission:
`dependencies_declared_acquisition_unverified`, exit 1, install_approved=false.
It validates configuration/untrusted graph consistency, not authentic acquisition.
It has no trustworthy acquisition verifier, and no config boolean/receipt can
make a graph admitted. This is an unavailable verification capability, **not**
a policy that prohibits all genuine future SDK graphs forever.

Commands from this checkout; no install, authentication or cloud use:

```sh
export PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
export PYTHONDONTWRITEBYTECODE=1
python -m src.program_coordinator.app --validate-config
python -m src.program_coordinator.activity_host --validate-config
python -m scripts.package_policy  # expected blocked, exit 1
python -m scripts.package_application  # validate source only; does not create/overwrite a tar
tar -tf artifacts/application-source.tar  # existing 19-member source archive
PYTHONPATH=tests python -m unittest test_sdk_runtime test_telemetry test_activity_host test_package_policy test_package_application -q
```

Execution commands **not run**; they currently fail closed, never use REST:

```sh
python -m src.program_coordinator.app --run --message 'Assess the agreed task scope.'
python -m src.program_coordinator  # requires configured M365 host/auth; admission blocked
```

No `pip install`, azd apply/provision, ACR build, live auth/send, framework
installation or Bicep download command is offered as a workaround.

## Verification and remaining deltas

Cycle1 targeted evidence: SDK request/typed-result adapters, Search scoping/schema/
write readback, private Memory CRUD/readback, reverse/partial cleanup, genuine
method timeout/cancel paths, notification/lifecycle/help/install routing,
GET-only health bypass, auth scope/blueprint controls, URL-prefix/nested citations,
source SDK citation interface, content-free tracing and declaration-not-admission.
All sends/auth exchanges in tests are offline application seams, not live SDKs.

Historical cycle1 focused run: **117 passed, 0 failed, 0 skipped**, exit 0, across
`test_sdk_runtime`, `test_telemetry`, `test_activity_host`,
`test_package_policy`, `test_agent`, `test_collaboration`.
Parent-reported integration run after adapter-protocol declarations:
**82 passed**, exit 0. Parent-reported packaging/host handoff run:
**37 passed**, exit 0. These runs overlap (`test_activity_host`); **do not sum them
as unique tests**. Cycle2 combined changed-file command below was executed here:
**91 passed, 0 failed, 0 skipped**, exit 0. No baseline/full suite was rerun.
Two intermediate test expectation/fixture failures were corrected (CLI now
blocks at acquisition; telemetry fixture originally caught an exception before
the request span could see it); neither remains failing.
Cycle1 also reported all 11 application modules compiled in memory; changed JSON/TOML parsed;
`git diff --check` passed. Both offline configuration checks returned success
with cloud_contacted=false; package check returned the expected explicit
declaration/acquisition blocker, exit 1. No installed SDK, static SDK typecheck,
JWT/OBO, exporter, cloud, live email or deployment validation was performed.

The **32 distinct existing** combined Agents+Infra changed/deliverable paths
for this port/handoff (not a
repository-wide dirty-file inventory; unrelated existing work is excluded).
Cycle2 edits only the three evidence documents marked below:

```text
src/program_coordinator/agent.py
src/program_coordinator/activity_host.py
src/program_coordinator/sdk_runtime.py
src/program_coordinator/response_format.py
src/program_coordinator/telemetry.py
src/program_coordinator/__main__.py
tests/test_sdk_runtime.py
tests/test_telemetry.py
tests/test_activity_host.py
tests/test_package_policy.py
tests/test_agent.py
scripts/package_policy.py
scripts/package_application.py
tests/test_package_application.py
artifacts/application-source.tar
infra/application.md
azure.yaml
config/activity-host.json
pyproject.toml
constraints.txt
README.md
PACKAGE_SETUP.md
THIRD_PARTY_NOTICES
.github/copilot-instructions.md
.squad/agents/agents/charter.md
.squad/agents/infra/charter.md
docs/04-engineering/sample-adaptation.md
docs/04-engineering/sample-parity.md
docs/04-engineering/teams-email.md
docs/04-engineering/developer-guide.md
docs/04-engineering/package-policy.md
docs/02-prd/autopilot-runtime.md
```

Cycle2 evidence-document edits: `docs/04-engineering/sample-parity.md`,
`docs/04-engineering/sample-adaptation.md`, `infra/application.md`.
No inbox/log file, commit, branch or cloud artifact was created.

**Historical cycle2 artifact check, before resumed source changes:** the existing
`artifacts/application-source.tar` was verified without extraction
or rewriting: **19 members** (18 allowlisted files plus `SOURCE_MANIFEST.json`),
all manifest hashes matched archive bytes and then-current source. SHA256:
`5a20b2f457aa3a7ba300351efe54014550b17a3025d59f6280226fafccbc3c8a`.
The resumed lifecycle changes make that archive stale. Infra subsequently
created **`artifacts/application-source-resumed-sdk.tar` exclusively**, with the
same 19-member allowlist and all 18 current-source/archive hashes verified.
Original archive retained unchanged; stale members are `pyproject.toml`,
`activity_host.py` and `collaboration.py`. New archive SHA256:
`9c92d23fc568db3f7ae67717c6c0a57eb688b863e651c9cc6d30b8756f1a212d`.
It contains neither Dockerfile nor external config; the optional image-input
context adds generated Dockerfile/ignore members. It is not an installed wheel,
SDK admission receipt, OCI image or deployment.
Cycle2 source-only packaging validation returned `source_validated`, and host
offline validation returned `host_config_validated`, both `cloud_contacted=false`.
The checked-in config returned **host_enabled=false**; an externally supplied
trusted opt-in host config is required as well as admission/auth/registration.
`git diff --check` passed. These checks do not verify genuine SDK imports/runtime.

Shortest combined relevant validation covering changed integration and Infra packaging:

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests python -m unittest test_sdk_runtime test_telemetry test_activity_host test_package_policy test_package_application -q
```

Remaining **source-level deltas**: authorized WPX document read/reply tool and
approval service, legacy write/broad MCP bundle, automatic follow-ups/task edits,
Toolbox/code interpreter and bulk Key Vault
configuration are disabled explicitly. Actual ACR/azd hosted workload and Python
SDK provisioning/registration belong to Infra; genuine entity/topic graphs need
their existing source/index/storage exceptions. There is no fully equivalent
sample behavior or live operational claim.

Remaining **runtime gates**: authentic complete dependency/artifact admission;
installed import/type/interoperability evidence; supported Search service version;
tenant issuer/audience/principal/channel binding; identity-proxy/OBO/permission/
retention validation; real email thread transport; registered hosting and live
probes/cloud execution. Existing full-suite BCP081-related infrastructure failures
were not rerun or suppressed, and user-controlled shellIds 480/481 were untouched.

## Resumed runtime implementation — November 25, 2026

The chat progress suppression was corrected, not reclassified as an unavoidable
SDK/approval blocker. Source calls `host_agent_server.py:409–438` are implemented
with the existing authenticated engine. Acknowledgement/final slots are
independent and single-attempt; typing contains no content/destination and only
the designated timer task is authorized. Identity object/claims, adapter, active
task, tenant/owner/instance and all source reference fields remain bound.
`collaboration.outbound=false` remains correct; fixed lifecycle information is
reported by offline config/capability validation, not enabled by a global flag.
The independent SDK timer is forced off via its existing environment setting.

Timer cancellation/await precedes terminal content; runtime finalization is
shielded against repeated cancellation and bounded to 35 seconds plus a
five-second cancellation wait. Shutdown awaits owned turns with a 45-second
deadline plus a five-second cancellation wait, even when shutdown itself is
cancelled. Five-second SDK send timeout/cancellation records uncertainty;
neither unknown sends nor failure replies are retried. Cooperative SDK
cancellation remains a runtime acceptance gate, not a hard remote-cancel claim.
Email/generic/control routes get no extra progress output. Productinfo-email
inference and all source WPX payload/entity variants fail before output where
the required typed/approved contract is unavailable.

### Individual remaining runtime families

| Family and actual source | Implemented safe portion | Exact genuine blocker |
|---|---|---|
| WPX read (`agent.py:400–497`) | Source aliases/entities recognized; no incorrect chat/email output | `GetDocumentContent` is only an instruction, not a proven tool schema. The manifest supplies Word/Excel `.All`, not an approved read-only workload permission/argument contract. Work IQ caller-trimmed reads remain available separately; no automatic notification attachment fetch or new URL audience is authorized |
| WPX reply (`agent.py:469–479`) | Explicit `document_reply_approval_unavailable`, before token/model/tool/send | No exact supported `ReplyToComment` tool schema, approved narrow write scope, or trusted Search-backed action approval binding document/thread/destination/content/owner/nonce. PowerPoint server is absent. No dummy provider, guessed signature or draft-as-post success |
| Workload tool discovery (`agent.py:205–239,701–750`; `ToolingManifest.json:1–40`) | Closed current Work IQ `retrieve` allowlist, approval/result checks and authenticated caller-only exchange preserved | Manifest is not a tools/list result, `scope`/`audience` are unused by source token narrowing. Broad six-server exposure, arbitrary endpoints, missing-token tools and `require_approval=never` remain disabled |
| Toolbox (`agent.py:177,753–765`) | Isolated opt-in native public Web IQ remains supported, not renamed Toolbox | Source only advertises an arbitrary endpoint plus Azure token and “web search/code interpreter”; no constrained tools/list schema, approved egress, code-execution sandbox or bounded authorization contract. `TOOLBOX_ENDPOINT` is not an active runtime option; no discovery/network/guessed tool call |
| Local cache (`agent.py:180–181,800–832`) | Genuine scoped Search continuation/readback for eligible ordinary turns; messaging/notifications remain stateless | Home-directory response-ID persistence conflicts with Search-only application state. No local cache adaptation, transcript/approval history or extra store is allowed |
| Telemetry/config/auth (`host_agent_server.py:150–238,281–332,523–544`; `agent.py:148–203,767–794`) | Actual optional instrumentors, content-free labels/traceparent, environment aliases, authenticated MSAL/CloudAdapter/Authorization and scoped OBO source; bridge-owned progress timer | Bulk KeyVault/config injection, anonymous fallback, raw identity/session/content logging and independent SDK timers remain disabled. Installed telemetry/auth/OBO interoperability and real channel principal ownership remain admission/live gates, not omitted source functionality |

No deployment script, Bicep, azure.yaml or BCP081-related infrastructure
test/document was changed. Infra API needs are unchanged: package the updated
single engine, provide trusted existing host/auth registry and explicit secret
bindings, and establish supported admitted deployment/registration contracts.
There is no new scheduler, sender, toolbox, storage service or permission demand.

**Focused resumed validation:** 23 distinct new/changed tests passed, no failures
or skips (a 20-test lifecycle/notification run and a four-test email/config/race/
CLI run overlap on one config test; do not sum as 24 unique tests).
Coverage includes ordering/finite content slots, typing cap/failure/timeouts,
model-completion/in-flight-send races, repeated cancellation, cancelled shutdown,
cleanup failure, identity/adapter/source binding, unchanged email threading,
WPX aliases/entities and productinfo-email rejection, source generic text and
offline configuration. These are application seams, not SDK imports/JWT/live
delivery. No full/baseline suite, feed probe, install, cached SDK copy, auth/cloud
send or deployment was performed. `git diff --check` passed.

Exact files changed in this resumed runtime scope:

```text
src/program_coordinator/activity_host.py
src/program_coordinator/collaboration.py
tests/test_activity_host.py
tests/test_agent.py
.squad/agents/agents/charter.md
README.md
docs/02-prd/autopilot-runtime.md
docs/04-engineering/teams-email.md
docs/04-engineering/sample-parity.md
docs/04-engineering/sample-adaptation.md
docs/04-engineering/developer-guide.md
```

Shortest parent validation for this scope (the parent owns combined/full checks):

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests python -m unittest test_activity_host test_agent -q
```
