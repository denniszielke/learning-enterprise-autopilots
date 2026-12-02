# Application source packaging and hosting boundary

**Current deployment authority:** [Activity deployment workflow](deployment.md).
It documents the newly source-implemented Python hosted lifecycle, scoped actual
instance RBAC, monitoring, registration, read-only consent and external blockers.
Historical archive/test observations below are snapshots, not current source or
live deployment evidence. Existing archives predate the latest manifest/auth/
telemetry changes and the flat `src/program_coordinator/` layout and must not
be distributed as current runtime contexts. Regenerate a new, exclusively
created archive from the current packaging allowlist; historical archives are
not rewritten by source relocation.

`scripts.package_application` now produces a real, deterministic application
source tar using only the standard library. With explicit image references it
also produces a container build context with a usable Dockerfile, not an azd
service placeholder. Neither result is an installed Python distribution, an
image, a registered M365 application or a Foundry-hosted agent.

## Default runtime configuration is external, not an image mount

The [day-one setup sequence](deployment.md#day-one-memory-and-source-wiring)
uses `scripts.project_config` in both project setup and hosted deployment.
`configure_project --emit-runtime-env` emits a trusted environment JSON object
for an operator launcher; its `AUTOPILOT_AGENT_CONFIG_JSON` is consumed by the
local CLI when no explicit `--config` is passed. Hosted version creation uses
the same composed config in actual `environment_variables`. It is never copied
into the source archive or container image.

Private-memory read defaults true for new composition, while explicit false is
preserved. The one actual project endpoint/store and shared Search endpoint are
copied from validated Bicep outputs. Shared-document indexes are distinct from
continuation storage and scoped by configured tenant/owner/program/corpora.
Ontology is local scenario context, not deployed graph evidence. Disabled or
incomplete graph definitions remain null with reasons. Source configuration is
not SDK admission, identity authorization, populated data, graph extraction,
or hosted execution. Exact index-scoped runtime reader grants are wired through
the emitted identity/composition parameters and existing Bicep RBAC modules.
The operator explicitly binds → re-provisions RBAC → checks readiness; hosted
validates the returned deployment binding and every role before configuration/start.

## Offline operator commands

From the repository root:

```sh
export PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
export PYTHONDONTWRITEBYTECODE=1
python -m scripts.package_application
mkdir -p artifacts
python -m scripts.package_application --output artifacts/application-source.tar # first creation only
tar -tf artifacts/application-source.tar
PYTHONPATH=tests python -m unittest test_package_application -q
```

The output is exclusive-create: no existing file is overwritten. Output must
be repository-relative, with an existing parent and no symlink ancestors.
`artifacts/application-source.tar` already exists and is **stale** after resumed
runtime/manifest edits: do not overwrite it. Its 19 members (18 enumerated source
files plus `SOURCE_MANIFEST.json`) matched then-current source in Agents' cycle2
handoff, not today's source. Historical archive SHA256:
`5a20b2f457aa3a7ba300351efe54014550b17a3025d59f6280226fafccbc3c8a`.
Resumed verification found **three stale members**: `pyproject.toml`,
`activity_host.py` and `collaboration.py`; the original archive's internal
manifest still matches its own bytes. The exclusively created replacement is
`artifacts/application-source-resumed-sdk.tar`, **19 members**, all 18
allowlisted content hashes verified against both archive bytes and current
source, with 16 required runtime/deployment declarations. SHA256:
`9c92d23fc568db3f7ae67717c6c0a57eb688b863e651c9cc6d30b8756f1a212d`.
It includes resumed acknowledgement/final-request/noncontent typing behavior,
not the stale lifecycle. The unchanged allowlist packages application runtime,
not deployment scripts; the new script SDK source is in the repository.
For a future source change, select another new repository-relative output:

```sh
python -m scripts.package_application --output artifacts/application-source-NEXT-UNIQUE.tar
tar -tf artifacts/application-source-resumed-sdk.tar
```
The source archive can be inspected/extracted offline; it has no Dockerfile
unless all three image inputs below are supplied. It includes the actual single
engine/Activity modules, the runtime's admission checker, dependency declarations,
feed configuration and MIT notice. `SOURCE_MANIFEST.json` records SHA256 content
hashes, entrypoint routes, external configuration paths and explicit non-admission.
This manifest is a source inventory, **not** an acquisition/provenance receipt.

Only enumerated files enter the artifact. No `.env*` (including examples),
`.venv`, caches, fixtures, histories, logs, personal datasets, prompt blueprints,
repository metadata, deployment credentials or placeholder agent/host JSON are
shipped. Python source syntax, dependency declarations and exact feed settings
are validated before output; this is not a general source-content/PII scanner.
Operator review of the allowlisted application source is still required.

## Container recipe, without unauthorized acquisition

After an operator identifies an approved ACR registry and a separately verified
runtime-image digest, a source build context can be generated **offline**:

```sh
python -m scripts.package_application \
  --registry "$AZURE_CONTAINER_REGISTRY_ENDPOINT" \
  --runtime-image "$APP_RUNTIME_IMAGE" \
  --output-image "$APP_OUTPUT_IMAGE" \
  --output artifacts/application-context.tar
```

`APP_RUNTIME_IMAGE` must be
`<same-acr-login-server>/<repository>@sha256:<64-lowercase-hex-digest>`;
`APP_OUTPUT_IMAGE` must be `<same-acr-login-server>/<repository>:<tag>`.
Public hosts, cross-registry references, unpinned runtimes, URLs, query strings
and injection characters are rejected. The registry input is an explicit
operator selection, not an automatic approved-registry discovery mechanism.
ACR location and digest syntax do **not** establish image provenance.
The output tag is publishing intent; an actual resulting OCI digest/readback
must be recorded after a separately authorized future build/push.

The generated recipe uses the pinned ACR runtime directly as its sole base,
without a public builder/base, `RUN`, pip, downloads, wheelhouse or copied local
environment. It copies only the packaged source, runs UID/GID 10001, exposes
8088 and probes `/readiness` with standard-library Python. The runtime must
independently provide a working plain `python` on PATH, Python >=3.11, compatible
SDKs and native dependencies, non-root support and verified original provenance
for the complete graph. Its image layers/caches must not hide public/off-feed
package acquisition. No such runtime is currently admitted.

`--build`, `--push` and `--deploy` are explicit **blocked** requests, exit 1,
before any source reads, writes, credentials or subprocesses. There is no
currently authorized Docker/ACR execution command. No input boolean, source
manifest, digest or existing SDK installation bypasses admission. Even a
syntactically valid context reports `image_build_approved=false`.

## Actual process contract

- Local: `python -m src.program_coordinator.activity_host` defaults to
  `127.0.0.1:8088`. `HOST` accepts only `127.0.0.1` or explicit `0.0.0.0`;
  `PORT` accepts a decimal port 1–65535. Invalid listeners fail before SDK/auth
  construction, including offline config validation. There is no port shifting.
- Container: fixed `HOST=0.0.0.0 PORT=8088`; do not override the container port,
  because the recipe's exposed port/probe are fixed at 8088.
- Both POST `/api/messages` and `/activity/messages` use the genuine SDK
  authenticated adapter, not a second engine. GET `/`, `/liveness`,
  `/readiness`, `/api/health` are unauthenticated process probes;
  `/readiness` and `/api/health` return 503 on shutdown. These do not verify
  remote services, model readiness, tenant registration or live messaging.
- Python setup supplies trusted `AUTOPILOT_AGENT_CONFIG_JSON` and
  `AUTOPILOT_HOST_CONFIG_JSON` through the hosted definition's environment.
  There is no fabricated `/run/autopilot` mount. Local mode may still use explicit
  read-only file paths. Configure `collaboration.host=m365_agents` and replace the
  registered principal/recipient/service bindings outside the source artifact.
  Auth secrets/environment come from an authorized external mechanism; no
  `.env` loading or Key Vault bulk enumeration is introduced.
- Runtime SDK acquisition remains blocked by the packaged real admission
  checker before official SDK imports. Extracted source can execute offline
  schema validation with external config; it cannot execute a genuine SDK host.

## Infrastructure and SDK operation ownership

`azure.yaml` stays infrastructure-only: **no service** and no fake `azd deploy`
binding. azd+Bicep continue to own the existing Foundry account/project, explicit
models/budgets, ACR, Search, monitoring, identities and deterministic scoped RBAC.
No paid Activity hosting workload, identity attachment, new storage or connection
ARM module was added. ACR image-pull identity remains the project identity;
runtime and publishing identities are separate. Provisioning resources does not
build images or register an agent.

Python retains project connections, tool/agent configuration and Memory
initialization ownership. Connection/Memory/ordinary Search production apply
now uses **genuine official async SDK operations**, with one shared lifecycle in
`scripts.deployment_sdk`. No deployment REST transport remains.
Dry-run remains stdlib-only and explicit `--apply` is required. The Search plan
now honestly previews SDK create-only POST rather than legacy conditional PUT.
Current apply fails with `sdk_acquisition_unverified` before official imports,
clients, credentials or tokens. Source adoption is **not installed/live validation**.

Versioned sources:

- [Cognitive Services 13.7.0](https://github.com/Azure/azure-sdk-for-python/tree/azure-mgmt-cognitiveservices_13.7.0/sdk/cognitiveservices/azure-mgmt-cognitiveservices/azure/mgmt/cognitiveservices):
  `projects.get`, `project_connections.get/create` (synchronous service PUT),
  update PATCH and scoped list semantics. Typed
  `ConnectionPropertiesV2BasicResource`,
  `ManagedIdentityAuthTypeConnectionProperties` (ACR) and
  `AADAuthTypeConnectionProperties` (Search) preserve keyless project identity,
  no shared users and exact scoped target/ID/metadata readback. The SDK method
  `create` implements PUT create/replacement; it is not called `create_or_update`.
  No automatic list/credential enumeration or delete is used.
- [Projects 2.11.0](https://github.com/Azure/azure-sdk-for-python/tree/azure-ai-projects_2.11.0/sdk/ai/azure-ai-projects/azure/ai/projects):
  `beta.memory_stores.get/create`, `MemoryStoreDefaultDefinition` and
  `MemoryStoreDefaultOptions(default_ttl_seconds=timedelta(...))`.
  Typed dates are aware datetime. Existing definition/TTL drift is rejected;
  source update permits description/metadata only, not TTL migration.
  Preview headers come from the official beta operation proxy.
  Project `connections.get/list` is **read-only**, not an ARM write surface.
- [Search 11.6.0](https://github.com/Azure/azure-sdk-for-python/tree/azure-search-documents_11.6.0/sdk/search/azure-search-documents/azure/search/documents):
  `SearchIndexClient.get_index/create_index`, `SearchIndex` and `SearchField`,
  SDK `hidden=False` ↔ wire `retrievable=True`, create-only POST `/indexes`
  default `2025-09-01`. Duplicate creation rejects conflict; never upsert/delete.
- [Identity 1.25.1](https://github.com/Azure/azure-sdk-for-python/blob/azure-identity_1.25.1/sdk/identity/azure-identity/azure/identity/aio/_credentials/azure_cli.py):
  actual `AzureCliCredential(subscription=..., tenant_id=..., process_timeout=10)`,
  not 1.17.0's unsupported subscription keyword or ambient credential fallback.
  All required ARM/Foundry audiences are preacquired before unified writes;
  standalone Search uses its distinct Search audience. No wildcard tenant.

All SDK calls share a finite overall deadline, disabled retries and bounded
reverse-order cleanup on partial initialization, errors and cancellation.
Unknown write outcomes are sanitized and never retried or rolled back;
operators must inspect readback separately before resuming. A cleanup failure
does not mask a primary error and is reported as `cleanup_failed=true`.
SDK/import/serializer/version interoperability and service authorization are
unverified until authentic complete package admission and separately authorized
offline SDK/live tests. No SDK package was acquired or imported in this cycle.

Offline and future operator entrypoints:

```sh
python -m scripts.provision_connections --validate-config
python -m scripts.provision_memory
python -m scripts.provision_search
azd exec python -m scripts.configure_project
# Future explicit operator request only; admission currently refuses all apply:
azd exec python -m scripts.configure_project -- --apply
azd exec python -m scripts.provision_search -- --apply
```

The application sample demonstrates async `AIProjectClient.get_openai_client()`
and direct Responses, but no Python project-connection mutation or hosted-agent
version/session registration call site. Do not relabel those calls as Agent
Service deployment.

Projects 2.11.0 additionally proves `agents.create_version(agent_name,
definition=...)`, `HostedAgentDefinition(cpu, memory, container_configuration,
protocol_versions)`, `ContainerConfiguration(image, registry_connection_id)`,
`ProtocolVersionRecord(protocol="activity", version=...)`, and
`create_session/get_session` (required `version_indicator`). These are actual
SDK surfaces, not direct Responses. `scripts.deploy_application` now implements
Activity 2.0.0 versions, actual principal/client identity mapping, endpoint/
monitoring setup, publishing, consent reads and start/stop with real typed SDK
calls. See [deployment](deployment.md) for their evidence and new input schema.
Admission and live execution remain blocked, and no tenant hiring contract is
invented. Work IQ stays delegated runtime OBO, not an app-only connection/Toolbox.
The same versioned source proves `toolboxes.create_version(name, tools=...)`
and `get/get_version/update(default_version=...)`, with
`AzureAISearchToolboxTool(azure_ai_search=AzureAISearchToolResource(indexes=[...]))`
and `AISearchIndexResource(project_connection_id, index_name, ...)`.
Current config provides only connection selection, **no intended knowledge
index, Toolbox name/version or agent definition**. The continuation index is
session state, not an authorized knowledge tool index. No operation is guessed
to turn those absent inputs into a registration.
Then admit the entire compatible SDK/build/runtime graph and verify genuine
signatures and serialized requests offline. No speculative body/resource or paid
workload is created.
M365/Agent365 tenant blueprint/instance registration, callback trust, hiring,
consent and enablement remain a separate authorized administration dependency.

AI Search remains the only application/session/vector/entity/edge store.
Private Foundry Memory is the sole stated exception. The unresolved native-graph
Blob source prerequisite does not authorize another storage resource.

## Source evidence and validation scope

**Infra's bounded inspection** on November 25, 2026 examined the exact supplied
application subtree:
`src/hello_world_a365_agent/pyproject.toml`, `requirements.txt`,
`.dockerignore`, and a requested host read window `590–710`. **Agents' cycle2
correction** re-read the exact host and checked physical line numbers: it ends
at **673**, not 710. SHA256 is unchanged:
`2ac61bf4c47e41759e98d9a68392fb17c9edc371686b4ffdd10c80a5cd916a8f`.
Exact current host anchors: handler `553–596` with SDK dispatch `585–587`;
POST alias registration **639**, GET message probe **640**, root/health routes
**641–644**, startup/shutdown **650–651**, HOST/PORT/automatic shift **653–660**,
and `run_app`/signals/KeyboardInterrupt **670–673**. Earlier parity references
to route 638 and startup 645–646 were citation errors, not a changed source.
The host's all-interface default/automatic port shift are deliberately not
adopted locally. The dependency manifest declares hatchling and unresolved SDK dependencies.
Hatchling/wheel installation was not copied: source packaging requires no build
backend or new package selection.

**Corrected Dockerfile evidence:** the exact sample has
`src/hello_world_a365_agent/foundry-infra/Dockerfile`. A lookup of only
`S/Dockerfile` missed that nested file; absence claims were incorrect. The file
was read during this implementation and confirms IdentityProxyManager,
uppercase SERVICE_CONNECTION, indexed connection bot scope, string AGENTIC
handler scope, 8088, and the public base/pip recipe. The auth contract is adopted;
the public base/pip recipe is not. Our recipe remains pinned same-ACR/no-RUN.

Infra's nine added packaging/listener tests passed. Parent reports **82**
integration tests and a later **37** packaging/host tests passed; these runs
overlap and are not additive unique counts. Agents' cycle2 combined changed-file
validation passed **91 tests**, exit 0:

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests python -m unittest test_sdk_runtime test_telemetry test_activity_host test_package_policy test_package_application -q
```

The packaging/listener tests inspect real archive members,
content hashes/recipe contracts, deterministic bytes, extracted-source offline
validation, mutated real manifests, missing/symlink inputs, unsafe image/output
references and execution refusal. No SDK fake framework, image build, compiler,
package acquisition, provisioning, credentials or live messages were exercised.

Resumed deployment validation: **31 focused tests passed**, no failures/skips.
This replaces legacy provisioning HTTP fixtures with source-contract tests for
typed-model constructor arguments, actual SDK helper composition, scoped calls,
readback/idempotency, conflicts/unknown writes, admission-before-import,
preauthentication, partial initialization and repeated-cancellation cleanup.
The real checker validated 16 required declarations and still denied
installation; offline packaging and all three provisioning dry-runs passed.
No infrastructure baseline or compiler operation was run in this scope.

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests python -m unittest test_deployment_sdk test_provision_connections test_provision_memory test_provision_search -q
```
