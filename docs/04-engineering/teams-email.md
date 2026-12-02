# Teams and email — authenticated Activity host source, admission gated

## Current exhaustive source adaptation

The [full original-file:line matrix](sample-parity.md) supersedes earlier
email-only/REST status descriptions retained below. Genuine `sdk_runtime.py`
adapters now compose the existing single turn engine for both CLI and Activity;
all execution is admission-gated, without a REST/missing-SDK fallback.
The host also registers `/help`, membersAdded, installationUpdate, the sample
`/activity/messages` alias/probe, GET-only health probes, Agent365 wildcard
notifications (still exact-binding filtered), and genuine SDK citation metadata.
Base `agents` lifecycle notifications are bounded generic stateless turns;
calendar has no specialized sample event implementation.

WPX notifications are recognized and return the explicit sanitized
`document_reply_approval_unavailable` HTTP blocker before model/token/send:
the source requires actual document-thread ReplyToComment and suppresses chat,
so neither a draft nor chat response is treated as posting parity. No broad
legacy Word/Excel/PPT write tools or proactive sends were enabled. The actual
sample tooling manifest has six servers and **no PowerPoint server**.
The prior at-most-one FINAL RESPONSE restriction was an assistant design choice,
not a user instruction. Chat acknowledgement, immediate/four-second noncontent
typing and final reply are restored from `host_agent_server.py:409–438`.
Ordinary email/productinfo inference without the canonical
typed email reference cannot mint authority.

The source bot scope is exactly
`5a807f24-c9de-44ee-a3a7-329e88a00ffc/.default` for service/handler configuration;
hosted Work IQ exchange remains the separate delegated WorkIQAgent.Ask scope.
Consistent source `__TYPE` and example `__SETTINGS__TYPE` are accepted; conflicting
values, widened scopes and blueprint substitution fail before SDK construction.
No SDK install/import/type/JWT/OBO or live thread/delivery evidence exists.
No live messages were performed. Earlier sections are historical call-site and
security evidence; current endpoints/statuses are specified above and in matrix.

**NO LIVE MESSAGING was performed.** `activity_host.py` implements the exact
sample SDK hosting composition, authenticated `/api/messages`, a narrow bridge
into the existing Autopilot runtime, and genuine inbound Agent365 email response
Activities. This is implemented source, not an installed/running/authenticated
host or live email proof. There is no admitted SDK, trusted outgoing approval
service, Graph client or proactive sender. Missing prerequisites never switch
to REST, anonymous hosting, cached SDKs or another backend.

## Available operations

| Request | Concrete implementation | Production limit |
| --- | --- | --- |
| `teams/read`, `email/read` | Existing Responses MCP dispatch calls only Work IQ `retrieve`; exact query, `strategy=grounding`, one `TeamsMessages` or `Email` capability; separate read grants | Work IQ is opt-in/off by default. Requires caller-bound delegated token, tenant enablement/consent/billing and actual service schema. Not unrestricted chat/mailbox access; no shared-mailbox overrides, paths or alternate agents |
| `teams/draft`, `email/draft` | `collaboration_message` Foundry function definition and dispatch, exact caller-supplied destination/subject/body binding, typed `AgentReply.draft` with `draft_only`, `delivered=false` | Plain-text caller-facing draft only. Does not create an Outlook draft or post a Teams message |
| Authenticated inbound Teams message | SDK `AgentApplication.activity("message")` → one acknowledgement, immediate/four-second noncontent typing → existing real Autopilot → await timer stop → one final `TurnContext.send_activity(Activity(...))` | Source implemented; admission/auth/live prerequisites unverified. Original context only; independent single-attempt content slots, bounded frames/deadlines |
| Authenticated inbound Agent365 email | SDK typed notification → existing real Autopilot notification lifecycle → `EmailResponse.create_email_response_activity(html)` → current `TurnContext.send_activity` | Source implemented; admission/auth/live prerequisites unverified. Original email/conversation only, never recipient override |
| CLI `reply` | Validated command, separate send grant, hard approval blocker before model/token/adapter/network calls | Unchanged outgoing blocker. CLI `--channel` remains caller-only; it cannot mint inbound reply authority |
| `proactive_send` | Validated command and same fail-closed send boundary | No scheduler, conversation-reference store, proactive bot sender or Agent365 outbound-notification API |
| `delegated_send` | Validated mailbox/chat/channel command and same fail-closed boundary | No Graph SDK adapter/token exchange; no app-only fallback |

One accountable implementation owner: **Agents**. Live inbound validation
requires package admission and independently verified host identity/channel
bindings. Arbitrary outgoing delivery additionally requires trusted approval.

## Exact sample mechanisms and official source evidence

Local paths below are relative to the supplied
`/Users/dennis/hack/foundry-samples/samples/python/foundry-autopilot-agent`;
Python paths start with `src/hello_world_a365_agent/`.

1. **Ordinary Teams Activity response:** `host_agent_server.py:292–332` constructs
   `MsalConnectionManager`, `CloudAdapter`, `Authorization`,
   `AgentApplication[TurnState]`; `:388–437` registers an incoming message handler
   and awaits `context.send_activity(Activity(...))`. `:82–95` builds the message
   and AI metadata. This replies in the current bot conversation, not an arbitrary
   Graph chat/channel. `agent.py:280–330` distinguishes ordinary Teams replies
   from regex-selected outbound requests; regex inference is **not** authorization
   and is not reused.
   [Official Python quickstart](https://learn.microsoft.com/microsoft-365/agents-sdk/quickstart)
   documents authenticated `/api/messages`, `start_agent_process`,
   `jwt_authorization_middleware` and `AgentAuthConfiguration`.
   [Version-specific TurnContext source, v1.9.0](https://github.com/microsoft/Agents-for-python/blob/v1.9.0/libraries/microsoft-agents-hosting-core/microsoft_agents/hosting/core/turn_context.py)
   confirms awaited `send_activity(Activity | str)` and `send_activities` applying
   the incoming conversation reference before adapter delivery.
   [AgentApplication v1.9.0 source](https://github.com/microsoft/Agents-for-python/blob/v1.9.0/libraries/microsoft-agents-hosting-core/microsoft_agents/hosting/core/app/agent_application.py)
   confirms actual constructor/options, required storage and deprecated adapter
   option. These sources are not installed API validation or admitted pins.

2. **Agent365 incoming notification/email response:** sample
   `host_agent_server.py:331`, `:450–496` uses `AgentNotification(agent_app)`,
   `on_agent_notification(ChannelId(channel="agents", sub_channel="*"))`,
   routes an `AgentNotificationActivity`, then creates
   `EmailResponse.create_email_response_activity(response)` and sends it through
   the current `TurnContext`. `agent.py:333–399` interprets email notifications;
   `email_channel_compat.py` additionally handles sample email channel shapes.
   [Notify agents](https://learn.microsoft.com/microsoft-agent-365/developer/notification)
   documents email where the agent is addressed/mentioned, `agents` sub-channel
   `email`, email IDs/references and sender `from_property.aad_object_id`.
   [AgentNotification v0.1.0 source](https://github.com/microsoft/Agent365-python/blob/v0.1.0/libraries/microsoft-agents-a365-notifications/microsoft_agents_a365/notifications/agent_notification.py)
   confirms `AgentNotification(app, known_subchannels=None, known_lifecycle_events=None)`,
   channel routing and handler `(context, state, notification)`; it is an
   **incoming route registrar**, not a proactive mail/Teams sender.
   [EmailResponse v0.1.0 source](https://github.com/microsoft/Agent365-python/blob/v0.1.0/libraries/microsoft-agents-a365-notifications/microsoft_agents_a365/notifications/models/email_response.py)
   confirms a string **HTML body**, message Activity and `emailResponse` entity
   with `html_body`. It has no recipient/sendMail constructor. The sample's
   requirement is `microsoft_agents_a365_notifications>=0.1.0`, not proof of
   compatibility with an arbitrary newer release. The new host renders escaped
   runtime text into HTML and uses this factory; caller-only CLI drafts still
   are not passed to it or treated as delivered responses.

3. **M365 tools are distinct from notification routing:** sample
   `ToolingManifest.json` lists legacy `mcp_MailTools` and `mcp_TeamsServer`,
   `McpServers.Mail.All` / `McpServers.Teams.All`, audience
   `ea9ffc3e-8a23-4a7d-836d-234d7c7565c1`; `agent.py:701–794` injects remote
   tools with exchanged delegated tokens. No actual legacy send tool signature
   is proven by that manifest. We do not invent one or adopt the broad legacy
   scopes. [Official options](https://learn.microsoft.com/microsoft-agent-365/tooling-servers-overview)
   distinguishes legacy testing/backward-compatibility workload servers from
   new Work IQ. [Current Work IQ retrieve contract](https://learn.microsoft.com/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve)
   explicitly documents `Email` and `TeamsMessages` capability allowlists,
   signed-in-user permission trimming, endpoint
   `https://workiq.svc.cloud.microsoft/mcp`, delegated `WorkIQAgent.Ask` and
   `tools/list` schema discovery. This implementation restricts that contract
   further to a single source type with no mailbox/folder/path override.
   It adds no `send_email`, `send_teams_message` or other fictional MCP tool.

4. **Proactive Teams:** [official proactive guidance](https://learn.microsoft.com/microsoftteams/platform/bots/how-to/conversations/send-proactive-messages)
   requires app installation/access, tenant and conversation context; email/UPN
   is not a Teams proactive address. Its current examples target a different
   Teams SDK, so they are not transplanted as M365 Agents Python methods.
   The exact local sample proves an installation acknowledgement, **not**
   a complete proactive send API or durable authenticated reference lifecycle.

5. **Graph alternatives, documented but not implemented:**
   [sendMail v1.0](https://learn.microsoft.com/graph/api/user-sendmail?view=graph-rest-1.0)
   requires delegated `Mail.Send` for `/me/sendMail`, message subject,
   `body.contentType/content`, `toRecipients[].emailAddress.address`; `202`
   means accepted, not delivered. Application `Mail.Send` is not our selected
   identity mode. [Channel/chat message](https://learn.microsoft.com/graph/api/chatmessage-post?view=graph-rest-1.0)
   documents `/teams/{team-id}/channels/{channel-id}/messages` and channel
   delegated `ChannelMessage.Send`.
   [Chat-specific reference](https://learn.microsoft.com/graph/api/chat-post-messages?view=graph-rest-1.0)
   documents `/chats/{chat-id}/messages` and delegated `ChatMessage.Send`
   (the general page's chat table disagrees; use the specific reference and
   verify again before admission). A chat must already exist. Teams application
   migration permissions are **not ordinary proactive sends**.
   No Graph REST, guessed Graph SDK methods, Graph dependencies or Graph
   permissions are added. Mailbox reads through Graph would require separate
   read authorization; Work IQ tokens/scopes are not Graph tokens/scopes.

## Dispatch, identity, approval and retention contracts

`Turn.collaboration` is immutable explicit local operator input, not a model
request or proof of Entra identity. Existing registry validation binds owner,
instance and registered agent. Effective grants remain user ∩ agent ∩ scenario:
`teams_read`, `email_read`, `teams_draft`, `email_draft`, `teams_send`, `email_send`.
Read/draft grants are present by default; send grants are absent. Generic
`work_iq` is the existing broader read grant; an explicit collaboration read
requires **both** that grant and the selected source's read grant. These
operator scopes do not create service-enforced authorization or encryption.

The model cannot change channel, operation, recipient/chat/channel/team,
subject/body, add requester/owner or attach an `approved` boolean. Draft function
schema uses exact enums and rejects extra properties; runtime independently
compares the complete arguments. A unique call ID and one-use command gate
reject replay inside a turn. CLI constructs the explicit command and validates
before constructing the runtime. No token acquisition/import/network occurs for
denied sends. Grants alone never enable delivery; even all send grants produce
`collaboration_trusted_approval_unavailable`. There is no mock delivery backend.

For arbitrary outgoing operations, the required future trusted approval record
must be created in a trusted authenticated
backend, stored only in AI Search, bind tenant, authenticated requester/owner,
instance/agent, action, identity mode, exact destination and content digest,
expiry and one-use action nonce. Verify and atomically consume before **any**
sender adapter/SDK/token/network operation. Revocation, replay across restarts,
concurrency and unknown outcomes must be handled without claiming exactly-once
delivery or retrying uncertain sends. There is **no such service/authentication**
today; this implementation deliberately accepts no caller approval payload/token,
not even a signed-looking string. MCP read approval is not human send approval.

Collaboration read/draft turns, Teams/email channel contexts and incoming email
notification contexts use `store=false`, `background=false`, in-memory
Responses input/output chaining, no `previous_response_id`, and no Search
continuation load/write. Unexpected queued responses fail without polling or
resuming them. Normal sample-style background lifecycle remains unchanged for
other turns. Draft output exists only in the active turn and owner-facing reply;
there is no local persistence/approval log. Traces contain fixed labels only.
Source/messaging content is not stored in Foundry Memory. AI Search remains the
sole application backing, private preference Memory Preview the exception.
`store=false` does not prove absence of platform abuse-monitoring/processing
retention: tenant retention and approved model/MCP data processing still require
operator verification before live use. CLI output/shell history may contain the
explicit draft; use synthetic data and do not redirect it into committed logs.
Draft-only tool results are authoritative; free-form model text is not a receipt.

## Active host, identity and bounded inbound reply policy

`activity_host.py` composes the sample's `MsalConnectionManager`,
`CloudAdapter`, `Authorization`, `AgentApplication[TurnState]` and
`AgentNotification`; `POST /api/messages` and source alias `/activity/messages`
share SDK JWT protection. GET `/activity/messages` is protected too; only GET
root/liveness/readiness/health process probes bypass JWT. Typed email precedes
generic `agents:*` routing, still restricted to exact trusted bindings.
The email route uses `ChannelId(channel="agents", sub_channel="email")`;
generic notifications are stateless, WPX writes explicitly blocked.
An email on the ordinary message path without a typed
`AgentNotificationActivity.email` reference is rejected, not sent with mail tools.

The adapter accepts the SDK-validated `ClaimsIdentity` and issues a task-scoped
entry assertion; middleware requires that **same** identity/context/adapter and
current task. The trusted `config/activity-host.json` registry maps signed
`tid`, `oid`, and `azp` (v2) / `appid` (v1) to one existing owner/instance.
Audience must equal the registered client ID; tenant and exact tenant Entra
issuer must match. Known bot recipient, allowed channel and exact service URL
are checked **before SDK connector/token client creation** and again in
middleware. Missing signed principal bindings fail closed. The signed `oid`
is the incoming authenticated principal, **not automatically the email sender**.
ABS/channel tokens lacking the required signed claims are deliberately refused.
Live deployment must verify the channel/agentic principal really is authorized
for the mapped owner and scoped agent mailbox; it may not blindly map a broad
shared channel service principal to an owner. Do not add payload-sender fallback
to make such tokens pass.

`from_property.id`, sender names/AAD IDs, `caller_id`, payload owner/requester,
recipient overrides and approval booleans cannot authorize owner access.
The authenticated binding supplies the owner/instance; sender and subject/body
are untrusted task data. Model input cannot mint memory commands, outgoing
collaboration commands or public-research authority. When Work IQ is enabled,
the bridge awaits the exact sample `auth.exchange_token(context,
scopes=[WORK_IQ_SCOPE], auth_handler_id=...)`, extracts `token` / `access_token`
and supplies it only to that owner's real runtime turn. There is no hosted
`WORK_IQ_ACCESS_TOKEN` fallback or silent token omission. Actual OBO/agentic
requester identity, consent and supported handler configuration remain unverified.

**Explicit inbound exception:** a normal authenticated Teams chat request has
one acknowledgement slot and one terminal answer/error slot, consumed
independently before their single send attempts. Neither slot is arbitrary
outreach. Email/generic notifications and help/install have just one terminal
content slot, no chat acknowledgement/typing; productinfo-only email and WPX
message entities are rejected before any output.
This policy does not require the unavailable outgoing approval service, does
not enable `collaboration.outbound`, and never authorizes arbitrary destinations.
The transient permit binds identity object/claims, adapter, active task/context,
owner/instance and original channel/activity ID/conversation/service URL/recipient/
sender. It expires on handler exit; content authority is rejected in copied
child contexts and a second dispatch is rejected within the same request.
Reference/identity mutations abort without
sending an error into the new destination. CLI replies, proactive/delegated
sends and all destination overrides retain the original hard approval blocker,
even with send grants. No Graph/sendMail, broad Graph scopes or proactive API.
This transient permit is not cross-request deduplication: repeated authenticated
webhook requests may produce repeated replies; no durable replay/exactly-once
delivery guarantee is claimed.

### Safe sample chat progress lifecycle

`host_agent_server.py:409–438` sends `"Working on your request..."`,
`Activity(type="typing")`, then repeats typing every four seconds while the same
turn engine processes the source request. The bridge preserves these actual SDK
calls, capped at 24 total typing frames and the existing 90-second turn deadline.
Typing Activities contain only type and original `reply_to_id`, never text,
entities, new recipients or constructed destinations. Only the explicitly
registered internal timer task may send them; a copied context alone is not
authority. The SDK's independent timer is forced off through
`AGENTAPPLICATION__STARTTYPINGTIMER=false`; this is not a progress-policy switch.

The timer is cancelled and awaited **before** final/error content (a safety
improvement over the sample's final-send-then-finally-cancel ordering), and again
on failure/cancellation/closure. A typing-send failure interrupts its owning
model turn; no uncertain-send retry or extra terminal message follows.
Every SDK send has a five-second logical timeout. Timeout/cancellation during
send records `activity_delivery_unconfirmed`, not success. Normal request
cancellation is propagated; in-flight typing cancellation surfaces uncertainty.
Runtime cleanup is shielded against repeated request cancellation, with a
35-second aggregate deadline and a further bounded five-second cancellation
wait; shutdown has a 45-second deadline and reports cleanup failures.
These asyncio bounds assume SDK cancellation cooperation, still unverified
until package admission/live testing; no hard remote rollback is claimed.
Logs contain fixed event labels only, never exception/session/source details.

### Exact email subject/body/entity/thread treatment

The exact sample's `agent.py:280–295` reads subject from
`activity.channel_data["subject"]`; `:333–399` treats sender and serialized
notification as model input. The host `:450–496` creates an HTML-only
`EmailResponse` Activity and calls the **current context's** `send_activity`.
Our bridge reads that bounded subject and typed `notification.email.html_body`,
and requires `EmailReference.id` / `conversation_id`. It hashes both reference
IDs plus the original Activity conversation and tenant/channel for the runtime
conversation scope; neither becomes a recipient or authority. It rechecks the
email IDs before response. Runtime text and subject are HTML-escaped; the
subject is an HTML heading, **not an invented Outlook subject API parameter**.
`Activity.text` carries the plain body, `text_format="plain"`, and the SDK
factory supplies `entities=[EmailResponse(type="emailResponse", html_body=...)]`.
No HTML from the model is executed or trusted; no CC/BCC/toRecipients are set.

[EmailResponse v2.0.0](https://github.com/microsoft/Agent365-python/blob/v2.0.0/libraries/microsoft-agents-a365-notifications/microsoft_agents_a365/notifications/models/email_response.py)
and [EmailReference v2.0.0](https://github.com/microsoft/Agent365-python/blob/v2.0.0/libraries/microsoft-agents-a365-notifications/microsoft_agents_a365/notifications/models/email_reference.py)
confirm these exact fields/factory. The
[typed notification wrapper v2.0.0](https://github.com/microsoft/Agent365-python/blob/v2.0.0/libraries/microsoft-agents-a365-notifications/microsoft_agents_a365/notifications/models/agent_notification_activity.py)
wraps the original Activity; malformed/missing email references fail closed.
[Activity v1.9.0](https://github.com/microsoft/Agents-for-python/blob/v1.9.0/libraries/microsoft-agents-activity/microsoft_agents/activity/activity.py)
and TurnContext source confirm original reference application: incoming
`from_property` becomes response recipient, incoming recipient becomes response
sender, conversation/channel/service URL remain original and `reply_to_id`
binds the incoming Activity ID. The
[adapter v1.9.0](https://github.com/microsoft/Agents-for-python/blob/v1.9.0/libraries/microsoft-agents-hosting-core/microsoft_agents/hosting/core/channel_service_adapter.py)
awaits `reply_to_activity(conversation.id, reply_to_id, activity)` and releases
connector/user-token clients with `AsyncExitStack`. Email workload interpretation
of the reference and actual Outlook thread/subject behavior still require live
validation; offline seams do not prove mail transport delivery or reply-all.

Each request creates the existing `FoundryDigitalWorkerAgent`, awaits initialize,
process/notification, and cleanup in `finally`. This reuses the real Responses/
MCP runtime, permission intersection, Search schema checks and private Memory
command interface, not an alternate fake agent or duplicate REST Activity adapter.
Host payloads cannot request preference mutations. Messaging turns retain the
existing `store=false`, `background=false`, no Search continuation writes.
SDK `MemoryStorage` is transient required turn/user-auth state, not application
durable state or private preferences. Shutdown cancels active tasks and waits
for cleanup. Runtime errors emit only a fixed sanitized response; no raw
exception/session/source/token logging. Existing REST cancellation limitations
remain; no exactly-once or hard network-thread cancellation guarantee is added.

## Configuration and deployment prerequisites

Default `config/agent.json` still uses
`"collaboration":{"host":"disabled","outbound":false}`. `host=m365_agents` is now
valid configuration, not blanket rejected as unreachable. The operator CLI
refuses to run it with `activity_host_entrypoint_required`; use the host entrypoint.
Missing/malformed config or outbound enabling still fails closed.

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH PYTHONDONTWRITEBYTECODE=1 \
  python -m src.program_coordinator.activity_host --validate-config
# After trusted registry/auth setup AND SDK admission, NOT currently runnable:
python -m src.program_coordinator.activity_host \
  --config config/agent.json --host-config config/activity-host.json
```

The offline command validates placeholder schema only, reports `sdk_admitted=false`,
and makes no service calls. The launch command rejects disabled hosting, then
invalid auth configuration, then `activity_sdk_not_admitted` **before imports**.
`require_sdk_admission()` deliberately denies: the existing repository verifier
admits no nonempty acquired graph. There is no environment boolean, asserted
JSON receipt or cache that can override it. A future trusted acquisition
verifier is required before opening that gate; an admitted installation missing
SDKs fails `activity_sdk_missing`, never falls back. Existing stdlib CLI works.

Replace config placeholders with operator-verified client/tenant/principal
bindings, registered bot recipient and exact trusted service URLs. Supply the
matching service connection client/tenant/secret, nonempty `AUTH_HANDLER_NAME`
and registered handler type from `.env.example`; no `.env` is loaded. Anonymous/
issuer/auth alias overrides are refused. Additional identity-proxy/AgenticUser-
Authorization settings must be verified at the admitted version; the example
is intentionally not a complete runnable tenant setup. The SDK auth config
forces anonymous off and issuer validation on. The executable binds
`127.0.0.1:8088`; a trusted HTTPS ingress must forward the registered
`/api/messages` path. No arbitrary host/port or unauthenticated wildcard mode.

Separate live prerequisites: register the Entra bot/app/agent identity, correct
audience/tenant/credentials and Agentic authorization handler; configure Teams
channel, tenant consent and bot installation/user access; separately
provision/publish/hire the supported Agent365 identity and email workload.
Verify middleware JWT issuer/audience rejection and channel principal/owner
binding, OBO token scopes/renewal, real SDK imports/types, and authenticated
inbound email threading. Foundry/Search services/tokens/model/schema/grants
remain operator-provided, never exposed to hosted callers. Work IQ requires
tenant enablement/delegated consent/billing and real retrieve schema. Local
Activity hosting is distinct from future hosted Agent Service packaging.
No Agent Service resource, publication, Graph permissions, model or azd+Bicep
resource change is made; connections and agent tooling remain Python-owned.

## Package and verification gates

Strict policy is unchanged: approved metadata **and artifacts**, exact host/path,
non-yanked versions published strictly before `2026-11-19T00:00:00Z`, original
publication/provenance evidence and complete direct/transitive/build graph.
[Existing SDK blocker](package-policy.md#sdk-feed-investigation--november-25-2026)
observed off-feed `ms-feed-25.pkgs.visualstudio.com` artifacts. No package is
installed or selected; source tags/dates are not artifact admission. No
`msgraph-sdk` metadata/artifacts are fetched because Graph is not implemented.
Official SDK source was read as reference, never executed or vendored.
Authenticated SDK imports/types, Activity/email delivery and cloud availability
remain **UNVERIFIED**. Candidate hosting `1.10.0.dev11` has no verified source/
installed contract here (the attempted matching source tag returned 404);
hosting APIs above use the exact sample and official `v1.9.0` source.
Agent365 `2.0.0` source confirms notification/email APIs, not installed
compatibility with that hosting candidate. `azure-ai-projects` `2.11.0` is an
unadmitted candidate; the sample pins `2.4.0`. No compatible graph is asserted.
Tests use explicit composition seams and the actual runtime's test transports,
never fake `sys.modules` SDK packages; they do not validate real SDK/JWT imports,
framework routing precedence or email transport.

Shortest focused verification:

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH PYTHONDONTWRITEBYTECODE=1 \
  python -m unittest discover -s tests -p test_activity_host.py -q
```

Tests cover real Autopilot dispatch, escaped email entity/body/subject and
thread scoping, forged context/task/payload identity, wrong signed claim binding,
unauthorized channel/recipient/service URL, missing typed email, sanitized errors,
one-use/unknown-send behavior, shutdown cancellation and session cleanup,
Work IQ exchange and missing/admission-gated SDK failures. JWT middleware
presence is composition evidence only; no seam pretends to verify signatures.
Exact commands/results and existing infrastructure baseline failure are reported
with the task handoff. All verification is offline; **NO LIVE MESSAGING**,
SDK installation/import validation, provisioning or dependency-policy bypass.

November 25 verification: new host **21 tests**, collaboration **12**, agent
**23**, all passing. Baseline discovery contained **159** tests; new discovery
contains **180**. Full discovery executes **172**, then reports the existing
`CompiledInfrastructureTests.setUpClass` error: Bicep `BCP081` for
`Microsoft.Search/searchServices@2026-09-01-preview`. Its **8** compiled tests
cannot run; infrastructure is untouched. Filtering only that blocked class
executes **172 tests, OK**. Removing the real audience gate temporarily made
the hostile-audience test fail (including unexpected runtime construction);
the gate was reinstated and focused/full verification rerun.
Both offline config validators passed with `cloud_contacted=false`.
`python -m scripts.package_policy` still returns
`reason=zero_dependency_repository`, `install_approved=false`.
