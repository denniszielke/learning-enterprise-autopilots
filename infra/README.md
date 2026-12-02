# Modular Foundry foundation

For the opt-in graph-compatible Search composition and the integrated, currently
blocked SDK knowledge phase, see [knowledge deployment](knowledge.md).
Ordinary Search remains the default; graph compatibility is not graph creation.

This is a **local-runtime foundation**, not a hosted-agent deployment. ARM
creates a dedicated Foundry account/project, two explicitly selected model
deployments, Azure AI Search and Azure Container Registry services with project
identities, resource-scoped RBAC, and monitoring resources through **azd+Bicep**.
Python exclusively creates/checks the ACR and Search **project connections**
through authenticated ARM APIs and initializes **private Foundry Memory Preview**
through its data plane. `azd provision` does not run this remote Python phase.
The operator must explicitly run `azd exec python -m scripts.configure_project -- --apply`.
There is no automatic apply hook, hosted service or `azd deploy` workload.

The [application packaging contract](application.md) now provides an allowlisted,
reproducible source artifact and an optional ACR-only container recipe. It has no
install/download steps and refuses image build/push/deploy requests. Source
packaging is complete; SDK/runtime-image admission, actual images, M365
registration and Foundry-hosted management remain separate unresolved gates.

AI Search is the intended application data, vector, document, entity, edge and topic
knowledge layer. Private memory is the explicit Foundry Memory Preview
exception. No other application persistence fallback is introduced. The runnable runtime now uses actual Foundry Responses, optional delegated Work IQ
and direct Web IQ tools; see the [sample adaptation](../docs/04-engineering/sample-adaptation.md).
Its ordinary conversation pointers use a pre-created Search continuation index.
The foundation retains read-only defaults. Separate
[opt-in continuation setup](#continuation-index--explicit-opt-in) provides index
RBAC and Python index creation; those are explicit live prerequisites in the
[runtime guide](../docs/04-engineering/developer-guide.md), never automatic writes.
The synthetic evidence reader is retained only for regression fixtures.
Creating Search does **not**
implement ingestion, an index, entity extraction, graph traversal, source ACL
enforcement, Foundry IQ knowledge bases, or a shared-write service.

## Files and resource ownership

```text
infra/
├── main.bicep                         # resource-group composition and outputs
├── main.parameters.json               # standalone resource-group example
├── azd.bicep                          # subscription/RG wrapper of main
├── azd.parameters.json                # azd environment mapping
├── continuation-access.bicep          # opt-in RBAC; existing-service entry
├── README.md
├── core/
│   ├── ai/
│   │   ├── account.bicep               # AIServices account; Entra only
│   │   ├── project.bicep               # child project; system identity
│   │   └── model-deployment.bicep      # reused for chat and embedding
│   ├── search/service.bicep            # Search ARM service only
│   ├── host/
│   │   ├── identity.bicep              # reserved runtime user-assigned identity
│   │   └── acr.bicep                   # container image artifacts, no admin login
│   ├── security/
│   │   ├── account-memory-access.bicep # project identity → dedicated account
│   │   ├── project-memory-access.bicep # trusted caller → single project
│   │   ├── search-reader-access.bicep  # project identity → read-only Search
│   │   ├── search-index-data-access.json # one index-scoped data role; no ARM index
│   │   ├── search-object-access.bicep  # separate schema read / setup role
│   │   └── registry-image-access.bicep # scoped AcrPull / optional AcrPush
│   └── monitor/
│       ├── loganalytics.bicep          # 30-day workspace
│       └── applicationinsights.bicep  # workspace-based component
└── data-plane/memory-store.json        # supported Memory store request body
scripts/provision_memory.py             # SDK check/create/readback; stdlib dry-run
scripts/provision_search.py             # continuation index check/create/readback, opt-in
scripts/provision_connections.py        # typed management SDK GET/PUT/GET, opt-in
scripts/configure_project.py            # explicit postprovision phase, opt-in
scripts/deployment_auth.py              # admission-gated Azure Identity token helper
scripts/deployment_sdk.py               # shared deadline/auth/cleanup, no REST
scripts/deployment_preflight.py         # offline preprovision gate, no installs
config/connections.json                 # closed API/tool selection, initially empty
azure.yaml                              # Bicep workflow; no hosted services
tests/test_infra.py                     # compiled artifact/wiring contracts
tests/test_provision_memory.py          # offline data-plane behavior contracts
tests/test_provision_search.py          # serialized Search setup/error/readback contracts
```

The organization was informed by the **actual files** fetched with `gh api`
from [foundry-performance/infra](https://github.com/denniszielke/foundry-performance/tree/baaa39817a68b5fb3a77512026cb1f89d0008848/infra):
`main.bicep`, `main.parameters.json`, `abbreviations.json`,
`core/ai/{ai-project,connection}.bicep`,
`core/host/{identity,acr,container-apps-environment,vnet}.bicep`,
`core/monitor/{applicationinsights,loganalytics}.bicep`,
`core/network/private-endpoints.bicep`, `core/storage/storage.bicep`, and its
root `azure.yaml`. Only the organizational pattern is reused. This foundation
splits resources the reference combines; it does not copy its workloads,
always-on storage, broad resource-group grants, warning suppressions or
postdeployment environment-file copying. With only a few fixed prefixes, a
separate abbreviations catalog would add indirection without value.

## Parameters and outputs

`main.bicep` targets a resource group. azd uses `azd.bicep`, which creates/updates
the explicitly named resource group and composes `main.bicep`. Landing-zone
policy and deployment-principal privileges remain operator-owned.
`azd.parameters.json` maps environment variables; `main.parameters.json` remains
an illustrative standalone composition input, not the azd parameter file.

| Input | Contract |
| --- | --- |
| `location` | Required public Azure region with Memory Preview **and** the selected models, versions, SKUs and quota. Example: `swedencentral`; not an availability guarantee. |
| `accountName` | Required globally unique lowercase letters/digits/hyphens, 2–64 characters. Also the custom subdomain; avoid leading/trailing hyphens. |
| `projectName` | Default `program-coordinator`, 2–64 letters/digits/underscore/hyphen. The runtime does not accept dots or other ARM-supported characters. |
| `searchServiceName` | Required globally unique lowercase letters/digits/hyphens, 2–60 characters; no leading/trailing or consecutive hyphens. |
| `containerRegistryName` | Globally unique 5–50 letters/digits, no hyphens. Default is deterministic from the resource group and Foundry account. Replace the sample name. |
| `containerRegistrySku` | `Basic` (default), `Standard`, or `Premium`. Public, authenticated endpoint; no private networking is configured. |
| `registryPublisherPrincipalId`, `registryPublisherPrincipalType` | Optional image publisher Entra **object ID** and `User`, `Group`, or `ServicePrincipal` type. Empty ID (default) creates no publishing grant. Independent of local Memory access. |
| `chatModel`, `embeddingModel` | Required typed objects: `name`, pinned `version`, `sku` (`Standard`, `GlobalStandard`, `DataZoneStandard`), positive `capacity`. Azure must support that exact combination. Chat and embedding deployment operations are serialized. |
| `searchSku` | Ordinary mode: `basic` (default) or `standard`; one replica/partition, semantic search disabled. No production availability claim. |
| `knowledgeSearch` | Defaults to `{"mode":"disabled"}`. Explicit `native` configuration selects the alternative graph-compatible Search module, fixed `westcentralus`, `2026-09-01-preview`, an approved SKU and paid `standard` Knowledge Retrieval with explicit budget consent. It replaces, never adds to, ordinary Search. See [constraints and blockers](knowledge.md). |
| `knowledgeSetupPrincipalId`, `knowledgeSetupPrincipalType` | Optional knowledge definition setup object ID/type. Native mode only, service-scoped Search Service Contributor; no runtime or snapshot document-write grant. |
| `memoryStoreName` | Intended data-plane name, default `program-coordinator-private`. 1–128 letters/digits/underscore/hyphen. Match the JSON definition; ARM does not create it. |
| `localPrincipalId`, `localPrincipalType` | Optional trusted caller Entra **object ID**, not client/application ID; `User`, `Group`, or `ServicePrincipal`. Empty ID (default) creates no local grant. |
| `tags` | Optional object; never put sensitive content in tags. |

Replace sample resource names. Sample `gpt-4.1-mini` version `2025-04-14` and
`text-embedding-3-small` version `1` are illustrative Azure OpenAI selections,
not a tested recommendation or a promise of Memory/region/quota compatibility.
Confirm the current catalog, retirement status, model versions, SKU availability,
capacity units, residency rules and approved budget before deployment.
`NoAutoUpgrade` prevents silent model replacement; the operator must handle
retirement explicitly.

| Output | Consumer |
| --- | --- |
| `FOUNDRY_PROJECT_ENDPOINT` | Existing runtime and Memory provisioner; public Azure project HTTPS URL. |
| `FOUNDRY_MEMORY_STORE_NAME` | Runtime setting **after** data-plane provisioning; output alone is not evidence the store exists. |
| `MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME`, `MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME` | `memory-chat`, `memory-embedding`; match the JSON definition's deployment names, not catalog model names. |
| `AZURE_AI_SEARCH_ENDPOINT`, `AZURE_AI_SEARCH_CONNECTION_NAME`, `AZURE_AI_SEARCH_CONNECTION_ID` | Python connections and future shared-knowledge adapter, not read by the current runtime. |
| `AZURE_CONTAINER_REGISTRY_NAME`, `AZURE_CONTAINER_REGISTRY_ENDPOINT`, `AZURE_CONTAINER_REGISTRY_RESOURCE_ID` | Registry name, actual login server and ARM ID for future image publishing/hosting. No images are built or pushed. |
| `AZURE_CONTAINER_REGISTRY_CONNECTION_NAME`, `AZURE_CONTAINER_REGISTRY_CONNECTION_ID` | Project-scoped `acr-connection` name and ARM ID for future hosted-agent deployment. |
| `AZURE_CLIENT_ID`, `runtimeIdentityResourceId`, `runtimeIdentityPrincipalId` | Reserved user-assigned identity for a later trusted host. No identity is attached to a host here. Local Python does not impersonate it. |
| `foundryAccountId`, `foundryProjectId`, `searchServiceId` | Python connection plan validates scope and target mappings; operator inspection. |
| `applicationInsightsResourceId`, `logAnalyticsWorkspaceId` | Monitoring foundation only; current traces remain local. |

No token, account key, workspace key, or credential is a parameter/output.
Connection names/IDs are **intent only** until Python readback succeeds.
azd captures Bicep outputs in its environment; `azd exec` injects these into
Python without scripts loading `.env` files. Never store access tokens with
`azd env set`, copy environment files or commit generated `.azure` state.
Application Insights and Log Analytics disable local authentication. There is
no telemetry exporter, ingestion grant, diagnostic setting, alerting or
Foundry monitoring connection in this increment; resources alone cannot export
runtime traces or establish an enterprise audit trail.

## Least-privilege boundaries

Assignments use `guid(resource scope ID, principal ID, role definition ID)`,
explicit principal types, and subscription-qualified built-in definitions.
There are no resource-group/subscription-wide access grants, bypass/skip-RBAC
flags or application deployment privileges. Search document writes remain
disabled by default and require the separate explicit continuation caller input.

| Principal | Scope | Role and reason |
| --- | --- | --- |
| Project system-assigned identity | Dedicated Foundry **account** | Foundry User, `53ca6127-db72-4b80-b1b0-d745d6d5456d`: the documented Memory Preview model-processing prerequisite. |
| Reserved runtime user-assigned identity | Single **project** | Foundry User: trusted future backend memory access, not an authorization proof or hosted execution. |
| Optional trusted local operator | Single **project** | Foundry User: explicit local data-plane setup/calls. Default has no local grant. |
| Project system-assigned identity | Dedicated **Search service** | Search Index Data Reader, `1407120a-92aa-4202-b7e9-c0e197c71c8f`: read-only project connection; no content or index creation permissions. |
| Project system-assigned identity | Dedicated **container registry** | AcrPull, `7f951dda-4ed3-4680-a7ca-43fe172d538d`: image pulls only. The per-agent runtime identity is not the image-pull identity. |
| Optional image publisher | Dedicated **container registry** | AcrPush, `8311e382-0749-4cb8-b61a-304f252e45ec`: explicit local image publishing; no registry administration or ACR Tasks remote-build privileges. |

### Container registry boundary

ACR stores deployable container artifacts, not application documents, memory,
vectors or entity graphs. It is created even before hosted execution exists.
The registry disables admin credentials and anonymous pulls; its public endpoint
still requires Entra authentication. Registry permissions use
`LegacyRegistryPermissions`, matching the scoped AcrPull/AcrPush grants; changing
to ABAC mode requires different roles and a separate access design.

The Python-managed Foundry connection uses the project managed identity, without
credential parameters or outputs. Run it only after azd completes the Bicep
project registry pull and Search reader grants. Those grants remain in Bicep;
removing connection ARM modules does not remove their scoped identity bindings.
Permission propagation and an actual image pull must be checked during a later
authorized deployment; successful compilation does not prove hosted readiness.
Only set publisher parameters for a trusted image-building principal. A local
Memory grant does not implicitly authorize image publishing.

The resource and permission contracts are grounded in the official
[registry ARM schema](https://learn.microsoft.com/en-us/azure/templates/microsoft.containerregistry/2025-11-01/registries),
[project connection schema](https://learn.microsoft.com/en-us/azure/templates/microsoft.cognitiveservices/2025-06-01/accounts/projects/connections),
[container role definitions](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/containers),
and [Foundry ACR workflow](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent-private-azure-container-registry).

**Important:** Foundry User is the least-privileged documented built-in for
this Memory setup, **not** a memory-only/custom CRUD role. Its definition
includes broad Cognitive Services data actions and some management actions.
Account scope for the project identity is an explicit documented prerequisite,
not a grant to the runtime/operator. Keep this account dedicated; verify actual
effective permissions and tenant policy before use. No narrower undocumented
permission names, role GUIDs, or per-owner role enforcement are invented.
Search Index Data Reader covers all indexes in this dedicated service; the
continuation grant below instead limits document access to one index.

## Continuation index — explicit opt-in

This resolves only the local runtime's concrete Search continuation dependency.
It adds no hosted resources, ingestion, vectors, graph, transcript store or
private-memory extraction. `config/continuation-index.json` remains the closed
four-string-field contract (`id` key, `scope`, `response_id`, `policy`; retrievable,
not searchable). The runtime is unchanged and still requires a pre-created index.

### Resource and permission ownership

- `infra/continuation-access.bicep`: existing-service, resource-group **RBAC-only**
  composition, reusable standalone or via `main.bicep`/`azd.bicep`.
- `infra/core/security/search-index-data-access.json`: **one role assignment**,
  index-scoped Search Index Data Contributor
  `8ebe5a00-799e-43f5-93ac-243d3dce84a7`. Its scope is the documented
  `Microsoft.Search/searchServices/{service}/indexes/{index}`. JSON is a supported
  Bicep module format and permits a string extension-resource scope; there is
  **no fabricated `Microsoft.Search/searchServices/indexes` ARM resource**.
  Document access is not broadened to the service.
- `infra/core/security/search-object-access.bicep`: **one role assignment** per
  invocation, service-scoped **Reader** `acdd72a7-3385-48ef-bd42-f606fba81ae7`
  for runtime definition GET, or separately opted-in **Search Service Contributor**
  `7ca78c08-252a-4471-8644-bb5ff32d4ba0` for a trusted index setup operator.
  Data Contributor does **not** read schemas or create indexes. Reader can view
  all service object definitions but cannot modify objects/read documents/keys.
  The setup role can manage the service and all search objects and retrieve admin
  keys: it is the documented built-in for index creation, **not runtime permission**.
  Use a dedicated service and a distinct time-bounded setup operator; local auth
  remains disabled. No custom/guessed action or role is introduced.
- `scripts/provision_search.py`: official SDK get/create-only POST/readback,
  independent of connections/Memory. It does not assign RBAC or load documents.
  Stdlib dry-run is preserved; apply refuses before official imports/credentials
  until complete authentic package admission. See [versioned source and SDK
  limitations](application.md#infrastructure-and-sdk-operation-ownership).

Inputs on both foundation entry points and the standalone composition:

| Input | Default / effect |
| --- | --- |
| `continuationIndexName` | `autopilot-continuations`; match JSON and runtime `AUTOPILOT_STATE_INDEX`. |
| `continuationPrincipalId`, `continuationPrincipalType` | Empty ID / `User`: no runtime grants. Explicit Entra **object** ID gets index document read/write plus separate service Reader. |
| `continuationSetupPrincipalId`, `continuationSetupPrincipalType` | Empty ID / `User`: no setup grant. Explicit trusted object ID gets service object-management access only. |

Types are `User`, `Group` or `ServicePrincipal`. No local Memory, project identity,
reserved runtime identity or registry-publisher permission is implicitly reused.
An existing deployment's local caller can supply its actual object ID explicitly;
the standalone entry avoids redeploying models/services. All assignment names
bind the full resource/index ID, principal ID and subscription-qualified role
definition with deterministic `guid`. Existing external grants are additive;
equivalent differently named grants may need operator reconciliation. Emptying
an input in incremental ARM does **not** revoke a previous grant: a privileged
operator must explicitly review/remove it when setup access is no longer needed.

`AUTOPILOT_STATE_INDEX` is exported by main/azd as **intent only**, not creation
evidence. Existing environments may set it in their trusted shell. Defaults in
both parameter JSON files leave principal IDs empty. For an authorized azd setup,
edit those explicit parameter values (IDs/types) before provisioning; optional
RBAC is not guessed from the signed-in user or read from secret files.

### Operator sequence (not executed during implementation)

First validate offline; no token acquisition, endpoint reads or network transport:

```sh
python -m scripts.provision_search
/Users/dennis/.azure/bin/bicep build infra/continuation-access.bicep --no-restore --stdout
```

The dry-run emits `applied=false` and the actual create-only POST path/body. It is
not an existence, authentication or effective-RBAC check.

For an **existing Search service**, an already privileged deployment operator may
review and apply setup access. These commands are explicitly cloud-authorized
actions; `what-if` itself is a cloud operation, not offline validation:

```sh
# Review only; requires an authorized Azure CLI session and deployment privilege.
az deployment group what-if --resource-group YOUR-APPROVED-RG \
  --template-file infra/continuation-access.bicep \
  --parameters searchServiceName=YOUR-SEARCH \
  continuationSetupPrincipalId=YOUR-SETUP-OBJECT-UUID continuationSetupPrincipalType=User
# OPT-IN APPLY: creates only the chosen setup role assignment.
az deployment group create --resource-group YOUR-APPROVED-RG \
  --template-file infra/continuation-access.bicep \
  --parameters searchServiceName=YOUR-SEARCH \
  continuationSetupPrincipalId=YOUR-SETUP-OBJECT-UUID continuationSetupPrincipalType=User
```

Use the **setup principal's** already-authenticated CLI session for index setup.
Tokens are captured in memory, never printed, persisted or placed in arguments;
no package/CLI/extension/compiler acquisition is authorized:

```sh
export AZURE_SUBSCRIPTION_ID='YOUR-APPROVED-SUBSCRIPTION-UUID'
export AZURE_AI_SEARCH_ENDPOINT='https://YOUR-SEARCH.search.windows.net'
export AUTOPILOT_STATE_INDEX='autopilot-continuations'
python -m scripts.provision_search
# Future OPT-IN APPLY: SDK read, create-only POST, schema readback; admission blocked.
python -m scripts.provision_search --apply
# Equivalently, with existing azd outputs:
# azd exec python -m scripts.provision_search -- --apply
```

The Search audience is `https://search.azure.com/`, distinct from ARM/Foundry.
Only admitted `--apply` uses the subscription-scoped official AzureCliCredential
and checks token expiry >120 seconds. Currently admission blocks before imports
or token acquisition.
Endpoint/subscription/index-name consistency validates before authentication.
Only a 404 permits SDK `create_index` (create-only POST, never upsert); its typed
response and get_index readback must match. Matching existing indexes are read-only.
Schema drift, auth 401/403, service absence, malformed results, redirects,
throttling, race 409/412 or uncertain writes fail with fixed reasons/statuses.
No update, delete, retry, rollback or index downtime is requested.
The official async client uses a 30-second overall deadline and disabled SDK
retries. Cancellation and cleanup are bounded in application code; actual SDK
transport/identity cooperation remains unverified. No custom transport,
redirect/proxy/response-size guarantee is claimed for unexecuted SDKs.
After uncertain creation, inspect readback explicitly before resuming.

After confirmed index creation, the **deployment operator**, not the runtime,
can grant the runtime caller document access and definition read:

```sh
# Review before explicit application. Index must already exist.
az deployment group what-if --resource-group YOUR-APPROVED-RG \
  --template-file infra/continuation-access.bicep \
  --parameters searchServiceName=YOUR-SEARCH \
  continuationPrincipalId=YOUR-RUNTIME-OBJECT-UUID continuationPrincipalType=User
# OPT-IN APPLY: index data role and separate service Reader only.
az deployment group create --resource-group YOUR-APPROVED-RG \
  --template-file infra/continuation-access.bicep \
  --parameters searchServiceName=YOUR-SEARCH \
  continuationPrincipalId=YOUR-RUNTIME-OBJECT-UUID continuationPrincipalType=User
```

Replace all placeholders; use `ServicePrincipal` for managed identities. Never
give the setup role to hosted users or a runtime just to bypass schema checking.
Verify propagation/effective positive and negative access with the actual caller
before billed runtime execution. Tests/builds prove request and template wiring,
not live acceptance, permissions, service existence or owner authorization.

Official evidence verified 25 November 2026:
[Search index scopes, role GUIDs and separate schema/object permissions](https://learn.microsoft.com/en-us/azure/search/search-security-rbac),
[ARM extension-resource string scope](https://learn.microsoft.com/en-us/azure/azure-resource-manager/templates/scope-extension-resources),
[Bicep JSON modules](https://learn.microsoft.com/en-us/azure/azure-resource-manager/bicep/modules),
[role assignments 2022-04-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.authorization/2022-04-01/roleassignments),
[Search index GET 2025-09-01](https://learn.microsoft.com/en-us/rest/api/searchservice/indexes/get?view=rest-searchservice-2025-09-01),
[conditional index PUT and 200/201 response](https://learn.microsoft.com/en-us/rest/api/searchservice/indexes/create-or-update?view=rest-searchservice-2025-09-01).

The deployment principal separately needs resource creation and role-assignment
write permissions at the relevant scopes. It is never granted these by the
template. Existing external role assignments are additive and not removed.
Assignments are deterministic across reruns; a pre-existing equivalent grant
with a different GUID may conflict and requires operator reconciliation, not a
skip flag. RBAC propagation can delay data-plane access after ARM completion.

## Sequence — no cloud actions performed by this implementation

### 1. Offline validation

From the repository root:

```sh
export PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
python -m unittest discover -s tests
python -m scripts.provision_memory
python -m scripts.provision_connections --validate-config
bicep build infra/main.bicep --no-restore --stdout
bicep build infra/azd.bicep --no-restore --stdout
```

The provisioner defaults to `{"status":"validated","applied":false}`. It only
reads the request JSON; it does **not** inspect Foundry environment variables,
import an official SDK, instantiate its client, authenticate or provision a service. An
existing standalone `bicep` or cached `$HOME/.azure/bin/bicep` is used by tests.
If neither exists, compiled-artifact tests explicitly skip; stdlib provisioning
and JSON checks still run. Do not install/download a compiler to hide that
limitation. No remote Bicep modules or restores are used.

### 2. Operator-authorized azd infrastructure/model provisioning

Only after subscription, budget, preview support, model/version/SKU/quota
compatibility and privileged deployment approval are confirmed, use the
**already-installed** azd, Azure CLI, Bicep and plain Python. No package,
extension or compiler install/download is part of this contract.

```sh
export PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
export AZD_BICEP_TOOL_PATH=/Users/dennis/.azure/bin/bicep
azd auth login
az login
azd env new YOUR-ENVIRONMENT
azd env set AZURE_SUBSCRIPTION_ID YOUR-SUBSCRIPTION-UUID
azd env set AZURE_LOCATION YOUR-VERIFIED-REGION
azd env set AZURE_RESOURCE_GROUP YOUR-APPROVED-RG
azd env set FOUNDRY_ACCOUNT_NAME YOUR-UNIQUE-FOUNDRY-NAME
azd env set AZURE_AI_SEARCH_NAME YOUR-UNIQUE-SEARCH-NAME
azd env set AZURE_CONTAINER_REGISTRY_NAME YOURUNIQUEREGISTRYNAME
azd env set CHAT_MODEL_NAME YOUR-VERIFIED-CHAT-MODEL
azd env set CHAT_MODEL_VERSION YOUR-PINNED-CHAT-VERSION
azd env set CHAT_MODEL_SKU YOUR-VERIFIED-CHAT-SKU
azd env set EMBEDDING_MODEL_NAME YOUR-VERIFIED-EMBEDDING-MODEL
azd env set EMBEDDING_MODEL_VERSION YOUR-PINNED-EMBEDDING-VERSION
azd env set EMBEDDING_MODEL_SKU YOUR-VERIFIED-EMBEDDING-SKU
azd provision --preview
# Explicit cost-incurring resource/model operation:
azd provision
```

The preprovision hook runs `scripts.deployment_preflight`: required inputs,
subscription UUID, installed compiler override and azd presence. It fails
before deployment if setup is absent; it does not log in, install, query Azure,
read secrets or prove model availability. `AZD_BICEP_TOOL_PATH` selects the
existing executable instead of azd-managed compiler acquisition
([Azure CLI maintainers' guidance](https://github.com/Azure/azure-dev/issues/2984)).
Stop if any CLI/required capability is absent; do not auto-update tools.

The mapping uses model capacity **1** for each deployment, not an automatic quota
choice. Review/edit these integer values in `infra/azd.parameters.json` when
authorized. For other optional inputs (local caller, publisher, project/store
name or SKU), add parameter entries there or change wrapper defaults explicitly.
In particular, the default grants no local Memory caller. Set `localPrincipalId`
and `localPrincipalType` in the azd mapping for a trusted setup caller, or use an
already-authorized project principal; these are not hosted-user permissions.
The setup caller separately needs project-scoped connection read/write (for
example Foundry Project Manager), Memory permissions and deployment privileges.
Azure CLI and azd must be authenticated to the same approved tenant/subscription.
`--preview` performs cloud what-if, not offline validation or live schema proof.

### 3. Explicit Python project/tool connection and Memory phase

```sh
# Dry-run validates actual azd outputs, connection config and Memory definition.
azd exec python -m scripts.configure_project
# Explicit authorization for connection GET/PUT/readback and Memory GET/POST:
azd exec python -m scripts.configure_project -- --apply
```

Standalone connection phase: `azd exec python -m scripts.provision_connections`
(add `-- --apply` only when authorized). Missing outputs or authentication fail.
The unified SDK lifecycle obtains both short-lived tokens before writes through
official subscription-scoped AzureCliCredential: management resource
`https://management.azure.com/` for connections; Foundry resource
`https://ai.azure.com/` for Memory. Tokens are not sent to tool targets and never
written to files. Acquisition requires a non-expired token with >120 seconds
remaining. There is no auth fallback or manually exported access token.
Package admission precedes official SDK imports/client/token construction and
currently blocks apply. Runtime uses its separately configured SDK credentials.

Python owns exactly two canonical ARM connections, API **2025-06-01**:
`acr-connection` (`ContainerRegistry`, `ManagedIdentity`) and
`shared-knowledge-search` (`CognitiveSearch`, `AAD`). Both are project-private,
use the project identity and have no credentials. It confirms the project first,
then GETs each exact connection ID. Only 404 permits creation. Matching records
are reused; drift is PUT to the same ID, followed by exact response/readback
validation. Existing resources from an earlier Bicep deployment are adopted,
not duplicated or deleted. Both tools share deterministic names/IDs exported by
Bicep. Removing connection modules does not delete previous Azure resources.

The documented PUT returns synchronous **200**. No guessed async route,
202-as-success, credential listing endpoint or arbitrary pagination URL is used.
There is no listing operation, so pagination is not needed. All operations have
a shared 30-second total configuration deadline, no retries/polling: throttling,
unexpected responses, auth failures and readback mismatches fail visibly, with
fixed reasons/status only. After an uncertain write, rerun explicitly to
reconcile via GET. The unified workflow is not transactional: a Memory failure
can follow successful connections; no automatic rollback deletes resources.

#### Supported tools and explicit registration gaps

`config/connections.json` is a closed, secret-free configuration with
`api_version=2025-06-01`, initially `tools=[]`. Empty config reports
**`tool_connections_applied=0`**, not tool deployment success. It may select the
already-supported Search knowledge connection for the planned Enterprise Memory
adapter, without creating another resource:

```json
{"api_version":"2025-06-01","tools":[
  {"adapter":"enterprise_memory","type":"azure_ai_search",
   "connection_name":"shared-knowledge-search"}
]}
```

This selection reuses the confirmed Search connection only. It does not create
an index, implement Enterprise Memory, register tools on an agent or create a
toolbox. `tool_connection_mode=reuse_confirmed_search`, `toolbox_created=false`
and `agent_tools_registered=false` make that boundary explicit.

- **Work IQ remains required by the vision**, not replaced by arbitrary remote
  MCP tools. Official Work IQ APIs require delegated user/OBO Entra auth;
  application-only/project MI is unsupported. Its local MCP (`workiq mcp`) is
  not a Foundry connection. The current v1 connection reference documents reads,
  not a verified create/update wire schema for UserEntraToken. The selected
  2025-06-01 ARM schema lacks RemoteTool/UserEntraToken. Newer ARM schemas show
  RemoteTool but do not establish Work IQ delegated registration semantics.
  Therefore nonempty Work IQ configs fail `tool_connection_unsupported` until
  its exact provisioning/auth/consent contract is verified. No endpoints,
  credentials, consent, registrations or live tool calls are guessed.
- **Web IQ** is the recommended direct Foundry `web_search` tool and needs no
  separate project connection. The sample-adapted runtime now attaches it to
  actual Responses requests only for opt-in, isolated public-research turns.
  This connection provisioner does not attach runtime tools. The toolbox web-search
  path uses Bing grounding, not Web IQ; do not silently switch between them.
  No artificial Bing or anonymous MCP connection is substituted.
- Toolbox creation/versioning (v1, `Toolboxes=V1Preview`) and agent-tool
  registration are distinct from storing a project connection. Managed toolbox
  and agent registration remain deferred, as do Work IQ app registration/admin
  consent and hosted runtime delegation. The local runtime can use the documented
  Work IQ MCP bearer-header path with an already authorized delegated user token;
  it does not fabricate a managed connection or consent flow.
  Fabric IQ is out of scope. Unsupported adapters/types/versions,
  extra fields, credentials and unsafe IDs/endpoints are rejected.

Grounding: [ARM create/update schema and route](https://learn.microsoft.com/en-us/rest/api/microsoftfoundry/accountmanagement/project-connections/create?view=rest-microsoftfoundry-accountmanagement-2025-06-01),
[ARM read](https://learn.microsoft.com/en-us/rest/api/microsoftfoundry/accountmanagement/project-connections/get?view=rest-microsoftfoundry-accountmanagement-2025-06-01),
[v1 connection reference](https://ai.azure.com/api-reference/connections/),
[Work IQ protocols and delegated-only auth](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/api-overview),
[Work IQ MCP](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/overview),
[MCP connections versus toolbox/registration](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/model-context-protocol),
[Web IQ direct web search](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/web-search),
[azd schema](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/azd-schema)
and [azd parameter/output/environment mapping](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/manage-environment-variables).

### Memory-only operation and schema

Review `infra/data-plane/memory-store.json`. This is the provisioner's supported
closed configuration subset, converted to source-verified official SDK models:

- `name`; `definition.kind=default`.
- `definition.chat_model=memory-chat` and
  `definition.embedding_model=memory-embedding`.
- `options.user_profile_enabled=true`, `chat_summary_enabled=false`,
  `procedural_memory_enabled=false`, `default_ttl_seconds=2592000` (30 days).
- TTL may be changed to an integer 0–2147483647; **0 means no expiration**.
  TTL can expire direct preference items. It is not an owner lifecycle policy
  or verified backup purge. Unsupported fields/options fail before networking.

The provisioner does not create the model deployments or enable extraction
jobs/tools. User profiles remain supported for the runtime's explicit
`user_profile` item CRUD; no automatic conversation processing is attached.
Change JSON deployment names/store name if you intentionally change those
contracts. The provisioner reads the JSON store name, **not** the environment
store name: ensure it equals the intended Bicep output and runtime setting.

In a trusted shell, set `FOUNDRY_PROJECT_ENDPOINT` to the actual output and the
approved subscription UUID. The source-verified subscription-scoped SDK
credential uses `https://ai.azure.com/.default`; no access-token export is used:

```sh
export FOUNDRY_PROJECT_ENDPOINT='https://YOUR-ACCOUNT.services.ai.azure.com/api/projects/program-coordinator'
export AZURE_SUBSCRIPTION_ID='YOUR-APPROVED-SUBSCRIPTION-UUID'
python -m scripts.provision_memory
# Future separately authorized SDK operation; package admission currently refuses.
python -m scripts.provision_memory --apply
```

After authentic package admission, `--apply` uses the official SDK:

1. `AIProjectClient.beta.memory_stores.get(name)`.
2. Only a real 404 permits `create(name=..., definition=MemoryStoreDefaultDefinition(...))`.
3. Typed options include timedelta TTL; confirm typed creation and get readback.
4. A matching existing store returns `existing` without a write. Configuration
   drift fails; there is no automatic update, delete, rollback or retry.

The SDK beta proxy supplies `Foundry-Features: MemoryStores=V1Preview` and SDK
identity supplies Entra bearer authentication. A malformed/null result is never
treated as missing. Auth failures, conflicts, throttling, redirects, uncertain
creation and failed readback stop with fixed reasons and optional HTTP status,
never raw service text, tokens or memory content. A finite 30-second async
deadline, disabled retries and reverse-order bounded cleanup cover application
operations. SDK imports/serialization/transport cancellation and live behavior
remain unverified. No guessed transport guarantees or credential fallback.

### 4. Run the sample-adapted local application

After confirmed store creation, set `FOUNDRY_MEMORY_STORE_NAME` to that JSON
name/output. Also provide a Responses-compatible `ModelDeployment`, pre-created
Search continuation index and appropriately scoped Search token/permissions;
the current foundation's read-only project grant does not authorize state writes.
Follow the runtime guide before running:

```sh
export FOUNDRY_MEMORY_STORE_NAME='program-coordinator-private'
python -m src.program_coordinator.app --run \
  --message 'Help me assess the next rollout wave.'
```

The runtime continues to use `api-version=v1`, the same preview header, the
environment-variable mapping in `config/agent.json`, and its
namespace/owner/instance-derived logical scope. It never provisions resources.
Its requester strings are not Entra identity proof. Project credentials can
access other scopes; scopes are **not service-enforced owner authorization**.
Do not distribute these credentials or project grants to hosted end users.
Token refresh, owner authentication/OBO and trusted backend enforcement remain
required before hosting. See the [runtime guide](../docs/04-engineering/developer-guide.md).

## Deferred, deliberately absent

- **Actual hosted deployment:** Python Activity hosting and hosted version/
  session/identity/registration automation are now source-implemented; see
  [deployment](deployment.md). No image or SDK is admitted, and no live
  deployment/registration/channel delivery has been validated. Container Apps
  is not introduced. The infrastructure alone remains only the foundation.
- **Hosted build/deploy:** `azure.yaml` contains infrastructure and an offline
  preflight hook only. Use `azd provision`, then explicit `azd exec` Python.
  `azd deploy`/`azd up` must not imply a nonexistent hosted service is deployed.
- **Networking:** these are explicitly public, Entra-authenticated endpoints.
  Memory currently has no VNet integration. No misleading secure/private
  toggle, partial endpoint, DNS zone, network injection or egress claim exists.
  Private endpoint/DNS design requires a separately compatible architecture.
- **Search knowledge indexes/graphs:** only the separate continuation index has
  opt-in definition/setup tooling. Knowledge index definitions, vector dimensions/algorithms, ACL/provenance fields, ingestion,
  graph representations, source revocation and contribution validation must
  be separately modeled and tested on Search's data plane before integration.
- **Operations:** exporter/diagnostics, retention compliance, lifecycle purge,
  alerts, availability/SLA, production authorization and preview adoption gates
  are not established by this foundation.

No dependencies were added. Future tooling must use exactly one `.venv`, plain
`python`, approved-feed-only metadata **and artifacts**, the package release
cutoff `<2026-11-19T00:00:00Z`, verified non-yanked releases and complete
direct/transitive provenance. This change neither retrieves packages nor
relaxes [package policy](../docs/04-engineering/package-policy.md).

## Official schema evidence (verified November 25, 2026)

Versions are deliberately pinned to verified schemas, not guessed from a
latest-version listing. The account was also checked with Azure MCP
`bicepschema_get` for `Microsoft.CognitiveServices/accounts`.

| Module/resource | Official version reference |
| --- | --- |
| azd subscription wrapper resource group | [resourceGroups 2025-04-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.resources/2025-04-01/resourcegroups) |
| Foundry account | [accounts 2025-06-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.cognitiveservices/2025-06-01/accounts) |
| Foundry project | [accounts/projects 2025-06-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.cognitiveservices/2025-06-01/accounts/projects) |
| Chat/embedding deployment | [accounts/deployments 2025-06-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.cognitiveservices/2025-06-01/accounts/deployments) |
| Python Search/ACR project connections | [accounts/projects/connections 2025-06-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.cognitiveservices/2025-06-01/accounts/projects/connections) |
| Search service | [searchServices 2025-05-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.search/2025-05-01/searchservices) |
| User-assigned identity | [userAssignedIdentities 2023-01-31](https://learn.microsoft.com/en-us/azure/templates/microsoft.managedidentity/2023-01-31/userassignedidentities) |
| All role assignments | [roleAssignments 2022-04-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.authorization/2022-04-01/roleassignments) |
| Log Analytics workspace | [workspaces 2023-09-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.operationalinsights/2023-09-01/workspaces) |
| Application Insights | [components 2020-02-02](https://learn.microsoft.com/en-us/azure/templates/microsoft.insights/2020-02-02/components) |
| Compiler-generated nested modules | [deployments 2025-04-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.resources/2025-04-01/deployments) |

Additional official contracts:

- [Built-in Foundry User and Search Reader definitions](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/ai-machine-learning),
  [Memory identity prerequisite](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/memory-usage#authorization-and-permissions),
  [Search RBAC scope/permissions](https://learn.microsoft.com/en-us/azure/search/search-security-rbac).
- [Current REST base/version/auth](https://ai.azure.com/api-reference/),
  [create-store schema](https://ai.azure.com/api-reference/llm/memory-stores/create-memory-store.md),
  [get-store schema](https://ai.azure.com/api-reference/llm/memory-stores/get-memory-store.md).
  The older how-to's dated API examples are not a compatibility fallback.
- [Memory regions, VNet restriction, quotas and billing](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/what-is-memory#limitations-and-quotas),
  [Azure model catalog](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure).
- [Azure CLI compiler configuration](https://learn.microsoft.com/en-us/cli/azure/bicep),
  [standalone build/no-restore](https://learn.microsoft.com/en-us/azure/azure-resource-manager/bicep/bicep-cli).

Compilation, emitted-template tests and offline HTTP contracts validate syntax,
typed properties and request/permission wiring. They do **not** prove live ARM
acceptance, regional/model capacity, preview enrollment, AAD connection
behavior, effective RBAC or live store creation. No cloud deployment, model
creation, store creation, container build, install or credentials read was performed
during implementation.

Continuation increment validation: **131 stdlib tests passed**, including
serialized GET/conditional PUT/GET, idempotent reuse, runtime schema acceptance,
auth/errors/drift/race rejection, offline defaults and an in-memory mutation
that broadens the actual compiled content grant to service scope (correctly
rejected by the contract assertion). Installed Bicep **0.49.2** compiled
`main.bicep`, `azd.bicep` and `continuation-access.bicep` with `--no-restore --stdout`,
zero warnings/errors. Search dry-run and unchanged package gate passed;
`install_approved=false`. No apply, install, secret read or cloud validation ran.

### Offline validation contract

Tests inspect the actual compiled foundation and azd wrapper: models, registry,
grants, output forwarding and absence of connection resources. Offline HTTP
fixtures exercise create/update/reuse/readback, malformed results, auth/error
redaction, exact schemas, output mismatch and fail-closed unsupported tools.
No production request is redirected to fixtures. No live readiness is claimed.
Verified November 25, 2026: **96 stdlib tests passed**; installed Bicep **0.49.2**
compiled both entry points with `--no-restore`, zero warnings/errors. An
in-memory mutation inserting a connection type into the actual compiled
registry module was rejected by the resource-inventory test; restoring the
artifact passed. Config-only/Memory dry-runs and bytecode compilation passed.
The package checker returned `install_approved=false` for the unchanged
zero-dependency policy; no packages were retrieved.

Installed azd **1.39.1** help verified `provision --preview`, `exec`,
`auth`, environment and hook syntax. `azd hooks run nonexistent-validation-hook
--no-prompt` parsed this manifest and found no matching hooks, so no defined
hook or cloud operation ran. The local environment state it generated was
removed without reading credential files.
The installed CLI has no dedicated offline manifest-validation command;
running a nonexistent hook can parse the manifest without executing defined
hooks, but azd may create local environment state. Do not use `show`,
`provision --preview` or actual hooks as an offline/live-free validator.

Shortest complete parent validation command (from repository root):

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH python -m unittest discover -s tests
```

