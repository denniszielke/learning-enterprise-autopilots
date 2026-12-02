# Activity / Teams / email deployment

Current implementation: `scripts.deploy_application` validates a complete
operator intent and implements genuine SDK call sites for image build/push,
hosted versions, identity discovery, monitoring connections, BotServiceRbac,
Microsoft 365 publishing, read-only delegated consent, and session start/stop.
This is **source adoption and offline testing**, not an executed deployment.
All SDK execution is admission-blocked. **Image build/create have a remaining
code implementation gap**, not solely missing external proof: the image
artifact-admission verifier is absent. Those source-backed SDK call sites are
not yet an executable end-to-end production path even if someone supplies
external provenance. There is no receipt/boolean override; a digest or source
tar is not evidence. Plans expose `implementation_gaps` and
`runtime_image_admission_not_implemented` explicitly.

## Inputs and opt-in

Start from `config/deployment.example.json`. Its IDs, digest, vault version and
developer URLs are synthetic examples, not valid deployment selections.
Replace them using your own infrastructure outputs and administrator-verified
bindings. Keep real user bindings/recovery config outside Git and image layers.
The shipped file explicitly sets `offline_example=true`: this selects isolated
synthetic infrastructure outputs and never consumes the ambient tenant or azd
environment. It **always refuses --apply**. For real operator configuration,
remove this field and replace the examples; do not promote synthetic IDs.

This exact command is independently runnable without azd/environment setup:

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH PYTHONDONTWRITEBYTECODE=1 python -m scripts.deploy_application --config config/deployment.example.json --stage plan
```

It returns `status=planned`, all twelve ordered stages, disabled channels/Work IQ/
outbound, `configuration.mode=offline_example`, and the explicit image-admission
implementation gap. The real CLI integration test executes this command rather
than constructing a fixture payload.

- `images`: same-ACR pinned sole runtime/base and output repository:tag.
  `image_digest` is the actual application digest returned after build/readback,
  not the base digest. An empty digest allows planning/build intent only.
- `channels`: default `[]`; explicitly select `msteams` and/or `agents:email`.
  Every binding must have a signed tenant/object/caller application tuple,
  existing agent owner/instance, registered recipient and trusted HTTPS service
  URL. Selecting a channel does not authorize arbitrary outgoing sends.
- `runtime_sources`: trusted per-instance `{program, shared_owner, corpora}`
  plus root `ontology`. Include every configured agent instance; the shared owner
  must equal that instance's authenticated owner. Tenant comes only from
  `AZURE_TENANT_ID` and must equal deployment `tenant_id`. Replace synthetic
  owners/programs together with the agent template and verified host bindings.
  `scripts.project_config` derives a dedicated `shared-documents-<boundary-hash>`
  index from tenant/owner/program. Same boundary shares one index, while different
  owners/programs get distinct indexes; corpora remain mandatory filter scopes.
  Conflicting nonempty agent `read_sources` are rejected, not silently replaced.
  User, registered-agent and scenario read grants must all intersect.
  `private_memory_read_default` defaults true in new composition; explicit false
  is preserved. This does not authorize writes or shared/group private recall.
- `work_iq`: default false. If enabled, supply the tenant-resolved
  `work_iq_resource_app_id` exposing `api://workiq.svc.cloud.microsoft` and the
  enabled delegated `WorkIQAgent.Ask` scope. It is **not** the six legacy
  `McpServers.*.All` permissions. Runtime Work IQ uses the existing awaited
  Authorization OBO exchange, and Teams/email reads retain their narrow
  capability selectors. It does not need an app-only Foundry connection or a
  fabricated Toolbox. Search is the genuine keyless project connection.
- `auth_secret`: exactly one externally administered blueprint auth secret in
  an existing dedicated **RBAC** vault in the deployment resource group, pinned
  by 32-hex version. The app fetches that one version using its actual instance
  managed identity into process memory. It never lists secrets, writes secrets,
  copies them into JSON/image layers, or accepts bulk Key Vault configuration.
  Creating/rotating the blueprint credential is an external admin action.
- `publish`: explicit Personal/Shared/Tenant selection, version, descriptions,
  publisher, privacy and terms URLs. Replace `example.invalid`/REPLACE.
  Publication can never prove tenant consent, catalog approval, hiring or delivery.
- `recovery.version`: exact service-returned version. A create retry without
  this selection refuses an existing name. Matching intent reuses the selected
  latest version; changed intent creates a new immutable version only when the
  selected predecessor remains latest. After an unknown write, read current
  service state first; never blindly replay a create/publish/build.
- `recovery.session_id`: operator-selected stable session ID; no automatic
  duplicate sessions on restart. Existing session must match the selected version.

The deploy script reads no `.env`, runs no configured commands/subprocesses and
does not print bindings, secret references or runtime environment values.
Real operator planning consumes only process environment plus JSON; the explicit
offline example uses its synthetic environment. Neither contacts cloud,
SDK import, credentials or files written. The standalone example requires
the existing `configure_project` connection outputs plus `AZURE_TENANT_ID`,
`applicationInsightsResourceId`, `AUTOPILOT_STATE_INDEX`, memory/model names.

## Day-one memory and source wiring

Both `configure_project` and hosted `deploy_application` use the **same**
`scripts.project_config` composition. `config/connections.json` selects the
supported keyless Search connection. `infra/data-plane/memory-store.json`
supplies validated creation-time options; setup replaces its example name/chat/
embedding selections with actual Bicep outputs. No model is deployed by Python.
The process receives:

```json
{
  "FOUNDRY_PROJECT_ENDPOINT": "<exact FOUNDRY_PROJECT_ENDPOINT output>",
  "FOUNDRY_MEMORY_STORE_NAME": "<exact FOUNDRY_MEMORY_STORE_NAME output>",
  "AZURE_AI_SEARCH_ENDPOINT": "<exact AZURE_AI_SEARCH_ENDPOINT output>",
  "AUTOPILOT_STATE_INDEX": "<continuation-only index output>",
  "ModelDeployment": "<MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME output>",
  "AUTOPILOT_AGENT_CONFIG_JSON": "<serialized composed AgentSettings JSON>"
}
```

Inside that serialized config, `private_memory.endpoint_env` is
`FOUNDRY_PROJECT_ENDPOINT`, `store_env` is `FOUNDRY_MEMORY_STORE_NAME`, and
`read_sources.instances[instance]` contains `{tenant, program, shared:
{index, owner, corpora}, topic, entity}`. Shared and ontology are configured
by default. With `knowledge.mode=disabled`, topic/entity are **null**, with
explicit `unavailable_sources` reasons. Topic additionally needs validated
knowledge index schema exports plus that instance's explicit `topic_fields`
mapping (id/title/description/parent/level/size); names/profile bindings come
from the configured knowledge definitions, not invented resources. Current
snapshot/live-entity modes lack complete supported entity source/created-graph
definitions, so entity remains null. Cross-owner/program graph resource reuse
is rejected. No paid/native mode, region, model or Blob exception is enabled.

After actual azd provisioning and operator configuration, use the **same
external deployment/agent/knowledge files** for initialization, ingestion and
hosted planning:

```sh
azd exec python -m scripts.configure_project -- --deployment-config /trusted/deployment.json --agent-config /trusted/agent.json --knowledge-config /trusted/knowledge.json
azd exec python -m scripts.provision_search
azd exec python -m scripts.deploy_application -- --config /trusted/deployment.json --agent-config /trusted/agent.json --knowledge-config /trusted/knowledge.json --stage plan
```

The shipped `offline_example=true` template only plans synthetic outputs;
setup, like hosted deployment, refuses to apply it. Remove that field only
after replacing its examples with verified inputs.

After complete SDK admission and separately authorized `--apply`, setup
prevalidates **all** sources/knowledge/Memory/outputs before auth, acquires
management/Foundry/Search audiences before any write, then reads existing
Memory and **all** shared index schemas before connection mutations.
It configures connections, creates/checks the selected Memory store, and
creates missing empty eleven-field shared indexes with readback. Incompatible
existing store parameters/index schemas fail without overwrite/delete.
The continuation index is initialized separately with `provision_search`.
Ingestion then populates the exact configured shared corpus. No graph extraction
or source population is implied by store/index creation.

For local use, `configure_project --emit-runtime-env` emits only the composed
environment object. Treat this explicit output as trusted/private configuration:
it contains owner/program bindings, never credentials, and is not printed by
ordinary planning. An operator launcher must load that JSON into the process
environment. The local CLI actually consumes `AUTOPILOT_AGENT_CONFIG_JSON`
when `--config` is absent; explicit `--config` overrides it. Hosted composition
passes the same JSON to the actual version's `environment_variables`; no image
config mount or placeholder agent JSON is required.

Setup's `required_read_access` lists **exact index-scoped** Search Index Data
Reader role requirements. Existing continuation roles do **not** grant shared
document reads; existing project MI reader access does not cover a different
local/hosted runtime identity. The existing Bicep index-RBAC module now supports
Reader or Contributor (continuation keeps its Contributor default).
`readIndexNamesJson` drives exact index-scoped Reader assignments for the explicit
local principal and service-returned hosted `principal_id`; schema Reader is
service-scoped and conveys no document access. Hosted configure/start verifies
the re-provisioned principal/vault/index binding and every exact role, and stops
when they differ or are missing. No Search/storage/service resources or
resource-group-wide grants are added. The setup operator needs the existing explicit
Search Service Contributor definition-management grant; ingestion needs its
own scoped document-write grant. Neither is silently granted to runtime.

### Executable identity → RBAC re-provision → readiness handoff

The [documented single-index role scope](https://learn.microsoft.com/en-us/azure/search/search-security-rbac#grant-read-only-permissions)
supports `Microsoft.Search/searchServices/<service>/indexes/<index>` and
Search Index Data Reader `1407120a-92aa-4202-b7e9-c0e197c71c8f`. The existing
ARM module uses precisely this scope and deterministic index/principal/role
assignment names; it does not create a fictitious ARM index resource.

For a **new** azd environment only, initialize the optional bindings before
initial provision (never reset an existing hosted identity):

```sh
azd env set HOSTED_RUNTIME_PRINCIPAL_ID ""
azd env set HOSTED_AUTH_VAULT_NAME ""
azd env set AUTOPILOT_READ_INDEX_NAMES_JSON "[]"
azd env set LOCAL_RUNTIME_PRINCIPAL_ID ""
azd env set LOCAL_RUNTIME_PRINCIPAL_TYPE User
```

`infra/azd.parameters.json` substitutes those **string** variables into existing
deployment parameters. `readIndexNamesJson` is a JSON-array string, parsed by
Bicep, not an unverified azd string-to-array coercion. Empty identity/index
inputs create no read assignments. The preprovision hook validates names,
duplicates, JSON shape and principal IDs before invoking the compiler.

After admitted/authorized store/index setup and hosted version creation, select
its returned `recovery.version`. This command reads that **actual** version's
identity with `--apply` and passes only its validated non-secret RBAC inputs to
azd; a blocked identity result performs no environment update:

```sh
azd exec python -m scripts.deploy_application -- --config /trusted/deployment.json --agent-config /trusted/agent.json --knowledge-config /trusted/knowledge.json --stage identity --apply |
  python -c 'import json,sys,subprocess; r=json.load(sys.stdin); assert r["status"]=="identity_confirmed"; e=r["azd_environment"]; assert e["HOSTED_RUNTIME_PRINCIPAL_ID"]==r["identity"]["runtime_principal_id"]; [subprocess.run(["azd","env","set",k,v],check=True) for k,v in e.items()]'
azd provision --preview
# Separate explicit IAM-operator authorization is required for this write:
azd provision --no-state
azd exec python -m scripts.deploy_application -- --config /trusted/deployment.json --agent-config /trusted/agent.json --knowledge-config /trusted/knowledge.json --stage configure --apply
```

Identity output contains both `deployment_parameters` for standalone ARM
parameter-file merging and `azd_environment` for the actual azd consumer:
`HOSTED_RUNTIME_PRINCIPAL_ID`, `HOSTED_AUTH_VAULT_NAME`, and
`AUTOPILOT_READ_INDEX_NAMES_JSON`. Index names come from the composed
`required_read_access`, never from client IDs, Activity payloads or guesses.
Re-provision outputs echo these inputs; runtime readiness compares those echoes
with the current version identity/config, then confirms the role assignments
against Azure. A changed instance/config requires another bind/re-provision
before readiness. Old grants are not automatically revoked or deleted.

For local execution, configure the authenticated operator's verified **object**
ID/type in `LOCAL_RUNTIME_PRINCIPAL_ID`/`LOCAL_RUNTIME_PRINCIPAL_TYPE`, then pass
the shared source composition into the same azd parameter workflow:

```sh
azd exec python -m scripts.configure_project -- --deployment-config /trusted/deployment.json --agent-config /trusted/agent.json --knowledge-config /trusted/knowledge.json |
  python -c 'import json,sys,subprocess; r=json.load(sys.stdin); assert r["status"] in ("planned","confirmed"); [subprocess.run(["azd","env","set",k,v],check=True) for k,v in r["azd_environment"].items()]'
azd provision --preview
# Separately authorized role assignment:
azd provision --no-state
```

These are operator commands, not automatic cloud hooks or consent grants.
They remain SDK/image-admission gated where applicable; no deployment has run.

`source_configured_not_live_verified` is intentional: source configuration,
SDK/image admission, authorization, index population, graph extraction and
representative retrieval are separate readiness gates. SDK acquisition and
hosted image admission remain blocked; nothing here claims cloud execution.
The November 18-inclusive cutoff remains strictly before
`2026-11-19T00:00:00Z`, with missing/ambiguous publication or yanked evidence
failing closed.

## Operator order (not executed)

Use installed tools only; package policy must first admit the complete original
non-yanked pre-cutoff graph and actual exact-approved-feed bytes. None are
admitted today, including the newly declared SDK requirements. Do **not** run
pip/public-image/sample-venv recipes to work around this.

1. Configure explicit region, models/version/SKU/capacity and unique names in
   `infra/azd.parameters.json` / azd environment. Set deployment setup OBJECT ID,
   Search setup OBJECT ID, and optional independent registry publisher/build
   OBJECT IDs in the parameters. Leave hosted principal/vault empty initially.
   The azd hook checks configuration and installed compiler only.
2. `azd provision`: azd+Bicep own resources/models/identities/RBAC. This does not
   configure connections, initialize indexes/Memory, build or publish an agent.
3. Plan Python initialization and the **whole** deployment before any Python
   writes:

   ```sh
   azd exec python -m scripts.configure_project -- --deployment-config /trusted/deployment.json --agent-config /trusted/agent.json --knowledge-config /trusted/knowledge.json
   azd exec python -m scripts.provision_search
   azd exec python -m scripts.deploy_application --config /trusted/deployment.json
   ```

   Every stage without `--apply` remains offline. Stop on any invalid input.
   The installed `azd exec --help` documents `[command] [args...] [-- script-args...]`;
   the delimiter below belongs to **azd**, not to the Python module's argparse.
   After admission, implementation of the image verifier below, and separately
   authorized writes:

   ```sh
   azd exec python -m scripts.configure_project -- --deployment-config /trusted/deployment.json --agent-config /trusted/agent.json --knowledge-config /trusted/knowledge.json --apply
   azd exec python -m scripts.provision_search -- --apply
   azd exec python -m scripts.deploy_application -- --config /trusted/deployment.json --stage build --apply
   ```

4. Build uses the packaging allowlist and identical pinned no-RUN ACR recipe,
   ACR SDK `get_build_source_upload_url` / `DockerBuildRequest` /
   `begin_schedule_run`, SDK Blob upload of the **platform-only** ephemeral
   source context, and ACR manifest digest readback. No application Blob store
   or graph-source exception is introduced. The 120-second overall deadline is
   intentionally finite; a long/unknown build requires independent ACR run/tag
   inspection before choosing another source tag, never an automatic retry.
   Update `image_digest` from confirmed immutable output, not an arbitrary tag.
5. `--stage create --apply` creates the Activity 2.0.0 hosted version with
   CPU/memory, immutable image, `acr-connection`, complete environment and
   `digital_worker_type="m365"`. It returns the version after control-plane
   readback **without waiting on workload startup**. This avoids waiting for a
   probe that cannot succeed until the new runtime identity gets RBAC/secret.
   Select this `recovery.version`, then:

   ```sh
   azd exec python -m scripts.deploy_application -- --config /trusted/deployment.json --stage identity --apply
   ```

   Identity is read-only, bounded and uses service-returned `principal_id` and
   `client_id` separately for instance and blueprint. Never run RBAC with a
   client ID or assume failed `az ad sp show --id` resolves it.
6. Consume the identity result's `azd_environment` using the handoff above.
   It sets discovered **instance principal_id**, external vault name and exact
   composed read-index names. Preview and explicitly rerun **azd provision
   --no-state** to compose `infra/hosted-access.bicep` and index Reader roles.
   A separately authorized IAM operator is required.
   Admin provisions the exact versioned blueprint secret selected in the
   intent. If this changes intent, select the current predecessor and create a
   new version; never pretend a metadata patch mutates container environment.
7. `--stage configure --apply` checks actual instance RBAC, reads the AppInsights
   component via SDK, creates/reuses the Python AppInsights AAD connection, checks
   the immutable version's injected connection string, and patches/readbacks
   the public Activity endpoint with **only BotServiceRbac**. It never grants
   roles, consent or selects broad BotServiceTenant/anonymous ingress.
8. Administrator adds the exact Work IQ delegated permission to the blueprint
   application and consents according to organizational policy. Graph read
   access (`Application.Read.All` and `DelegatedPermissionGrant.Read.All`) for
   the audit operator is external; this application never grants it. Run
   `--stage verify-consent --apply`: Graph SDK resolves the resource service
   principal and reads grants for the **blueprint object ID**, matching scope,
   resource and either the bound user's Principal grant or AllPrincipals.
   Missing/denied/truncated/ambiguous grant results block, never imply consent.
9. `--stage publish --apply` requests only WorkIQAgent.Ask when opted in,
   disables response-without-mention, and confirms persisted publisher/version/
   registration identity/title/Teams app metadata through SDK publish defaults.
   A matching previous publication is not republished. Review the generated
   app permissions, catalog approval and workload enablement independently.
   Admin/user **hiring/installation and channel delivery validation are external**;
   no source-established SDK hiring contract is claimed.
10. Set a stable `recovery.session_id`. `--stage start --apply` verifies actual
    runtime RBAC/consent/endpoint, creates or reuses that version-bound SDK
    session, and polls compute state. `--stage stop --apply` stops/readbacks it.
    `compute_active` is not delivery readiness. Missing catalog/hiring evidence
    is not silently promoted to readiness; reports always retain `ready=false`.

## Scoped access

| Identity | Scope | Access |
|---|---|---|
| Foundry project MI | same ACR | AcrPull only |
| Independent publisher (opt-in) | same ACR | AcrPush |
| Independent builder (separate opt-in) | same ACR | Container Registry Tasks Contributor; privileged task execution can access registry data |
| Setup operator (opt-in) | Foundry project | Contributor for connection control plane + Foundry User for Memory/data plane |
| Search setup operator (opt-in) | Search service | Search Service Contributor; not runtime |
| Setup operator | AppInsights + selected external vault | Reader for configuration/RBAC readback, not ingestion/secret content |
| Actual hosted instance **principal_id** | Foundry project | Foundry User |
| Actual hosted instance **principal_id** | continuation index | Search Index Data Contributor |
| Actual hosted instance **principal_id** | Search service | Reader for schema checks |
| Actual emitting instance **principal_id** | AppInsights | Monitoring Metrics Publisher; not Log Analytics Reader/Privileged Monitoring Data Reader |
| Actual hosted instance **principal_id** | dedicated external vault | Key Vault Secrets User; application fetches one named version only |

The reserved UAMI gets the same Search/ingestion roles for local MI operation,
but those grants do not substitute for the hosted instance. The telemetry
exporter explicitly uses the instance `ManagedIdentityCredential`; disabled
local AppInsights auth is never worked around with an instrumentation key.

## Evidence and limits

### Remaining image-admission CODE gap

`require_image_admission` currently calls the unchanged package admission gate,
then refuses with `runtime_image_admission_not_implemented`. It cannot accept an
external evidence file. Missing implementation is a verifier that binds the
actual immutable OCI runtime contents to the complete installed direct/transitive/
native/build graph, authentic artifact/core-metadata/feed-hop origins, original
non-yanked publication before the cutoff, and verified acquisition hashes.
It must also bind the produced application image to the exact source context and
admitted base. ACR manifest digest/readback proves content identity, not package
origin or historical publication. No authoritative image-to-approved-feed
attestation trust-root/schema/verification contract is established here.

Therefore **external evidence alone cannot currently unblock build/create**:
both the verifier contract and its implementation/wiring are required. This is
not classified as an external-only prerequisite or completed automation.
Inventing an operator `verified` flag, trusting an arbitrary signed receipt
without established signer authority, or bypassing `require_admission` would
not close it safely. The SDK build/create request code and source-level tests
remain useful, but no production executable/admitted image claim is made.

- Exact sample `src/hello_world_a365_agent/foundry-infra/Dockerfile` **exists**.
  It establishes uppercase SERVICE_CONNECTION, IdentityProxyManager, indexed
  connection bot scope, space-delimited AGENTIC handler scopes, port/probe.
  Its public base/pip recipe and broad MCP permissions were **not** adopted.
- [Hosted runtime contract](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agent-contract):
  8088, readiness, Activity `/activity/messages`, environment and protocol 2.0.0.
- [Projects 2.11.0 exact source](https://github.com/Azure/azure-sdk-for-python/tree/azure-ai-projects_2.11.0/sdk/ai/azure-ai-projects/azure/ai/projects):
  typed HostedAgentDefinition/ContainerConfiguration/ProtocolVersionRecord;
  AgentIdentity principal/client distinction; `create_version`, `get_version`,
  `update_details`, BotServiceRbac, `publish_to_microsoft365`,
  `get_microsoft365_publish_defaults`, VersionRefIndicator and
  `create_session/get_session/stop_session`. Legacy PS REST bodies were not copied.
- [ACR management 10.3.0 source](https://github.com/Azure/azure-sdk-for-python/tree/azure-mgmt-containerregistry_10.3.0/sdk/containerregistry/azure-mgmt-containerregistry/azure/mgmt/containerregistry/v2019_06_01_preview):
  upload source, quick build, platform and run models. Exact declaration is not
  an admitted selection. Blob upload and manifest properties use genuine SDKs.
- [Graph generated SDK](https://github.com/microsoftgraph/msgraph-sdk-python/tree/main/msgraph):
  read-only servicePrincipals and oauth2PermissionGrants builders, official
  GraphRequestAdapter with owned no-retry HTTP client. Current source evidence
  is not version-pinned compatibility or admitted package evidence.
- [Official ACR role definitions](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/containers):
  Tasks Contributor `fb382eab-e894-4461-af04-94435c366c3f`.

Offline tests check actual generated payloads/config ingestion, distinct object/
client IDs, missing or wrong-user consent, immutable definition readback,
admission before imports, no retry after unknown writes, explicit telemetry
credential and same-ACR no-installer context. They are **not** SDK serializer,
live M365 login/OBO/email, package/image admission or tenant-deployment validation.
AI Search remains sole durable application/vector/entity/session backing;
private Foundry Memory Preview is the only explicit application-store exception.
