# Enterprise Autopilot — Foundry SDK alignment blocked

## Scenario

<img src="docs/02-prd/assets/enterprise-autopilot-scenario.svg" width="900" alt="Engineering evidence flows through scoped shared memory to reporting autopilots and human decisions; reviewed lessons return through curated publication for authorized reuse." />

Operating model · [Full-size diagram](docs/02-prd/assets/enterprise-autopilot-scenario.svg)

## Graph Explorer UI

Application packages live directly under [src/](src/):
[program_coordinator/](src/program_coordinator/) and [graph_ui/](src/graph_ui/).

Search entries, browse topic hierarchies and members, and inspect the directed
ontology in the [Graph Explorer](docs/04-engineering/graph-explorer.md).
The viewer loads the enterprise collaboration definition from
[config/ontology.json](config/ontology.json); edit it and click Reload to inspect
changes. This local definition is not a deployed Azure schema readback.
Start the explicitly labeled, cloud-free demo:

```sh
python -m src.graph_ui.server --demo
```

Open <http://127.0.0.1:8080>. Live mode reads existing Search resources using the
current documented **azure-search-documents 12.2.0b1 / 2026-11-01-preview**
contracts. SDK acquisition remains blocked by package policy; no reference
project wheels, public-feed installation, or silent demo fallback are used.

An actual **Foundry Responses API agent**, adapted from the supplied local
[`foundry-autopilot-agent` sample](docs/04-engineering/sample-adaptation.md):
asynchronous lifecycle, model-directed tool turns, bounded background polling,
MCP read approvals, citations, and scoped conversation continuation.
This is no longer the deterministic synthetic briefing CLI.

Foundry/Memory/Search have **genuine official SDK application adapters** in
`sdk_runtime.py`, using the existing single turn engine. All production factories
are admission-gated; retained REST adapters are not an automatic runtime fallback.
The [exhaustive parity matrix](docs/04-engineering/sample-parity.md) records every
original application file:line, feature, implementation and exact blocker.
The [Activity host](docs/04-engineering/teams-email.md#active-host-identity-and-bounded-inbound-reply-policy)
now implements the sample's M365 Agents hosting/auth and Agent365 inbound email
response source, chat acknowledgement/immediate and four-second typing/final
reply, help/install/generic notification handlers, probes, SDK citations and
content-free telemetry. Each frame stays in the authenticated original context;
typing is noncontent, bounded and cancelled/awaited before the final reply.
SDK admission blocks
execution; imports, authenticated hosting and live email remain unverified.
Source inventory is complete; equivalent unrestricted behavior and live SDK
functioning are **not** complete. Microsoft Agent Framework is distinct and
not used by the supplied sample.

[Offline application packaging](infra/application.md) produces an allowlisted
source tar and, with explicit ACR references, a usable container build context.
No dependencies are acquired or images built; installed SDK/runtime provenance
and both M365 registration and Foundry-hosted execution remain blocked.
The [deployment workflow](infra/deployment.md) now supplies source-grounded Python
hosted lifecycle, identity/RBAC, monitoring, consent checks and publishing stages;
it explicitly distinguishes these implementations from admission and live readiness.

SDK adoption is blocked: the [approved-feed investigation](docs/04-engineering/package-policy.md#sdk-feed-investigation--november-25-2026)
found all 15,195 artifact URLs across 18 sample baselines outside the exact
approved feed. No eligible compatible SDK set is selected or installed.
[Source API mapping and unblock gates](docs/04-engineering/sample-adaptation.md#required-sdk-adoption--source-evidence-not-installed-api-proof)
distinguish sample calls from unverified installed contracts. REST is retained
for legacy/fixture contracts, not a production fallback. Offline tests use HTTP transports and explicit
host composition seams, not fake installed SDK packages. Running this
admission-gated agent requires admitted SDKs and authorized cloud services; there is **no production local
datastore or fallback**.

[Memory and graph SDK reconciliation](docs/04-engineering/sample-adaptation.md#memory-and-graph-sdk-contracts--cycle-2-november-25-2026)
maps the complete official Python APIs: Memory `AIProjectClient.beta.memory_stores`
(documented `>=2.3.0`) and Search graph preview (documented `12.2.0b1` baseline,
`2026-11-01-preview`, Python 3.10+). These are not admitted package selections.
Memory and Search continuation now have genuine SDK source adapters; imports,
compatible service versions and live behavior remain unverified. Entity graph requires a Blob
source-storage design exception; topic graph requires prebuilt populated,
vector-linked topic/content indexes. Construction/provisioning is not implemented;
ordinary edge documents are not genuine graph knowledge sources.
The coordinator now wires read-only private recall, shared Markdown search,
canonical ontology, mapped topics and genuine entity/topic KB retrieval.
[Optional source bindings and examples](docs/04-engineering/developer-guide.md#coordinator-read-only-context-sources)
default disabled; bounded SDK-source dispatch is not admitted/live readiness.

## Validate locally — no cloud access

```sh
export PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
PYTHONPATH=tests python -m unittest test_sdk_runtime test_telemetry test_activity_host test_package_policy test_agent test_collaboration -q
python -m scripts.package_policy  # expected admission blocker, exit 1
python -m src.program_coordinator.app --validate-config
```

## Run an authorized model turn

**Currently blocked before SDK execution.** Required SDKs are declared, not
installed/admitted. CLI flags are preserved; there is no missing-SDK REST fallback.

Follow the [operator/developer guide](docs/04-engineering/developer-guide.md)
to provide a predeployed model, authorized Azure SDK credentials, pre-created
Search continuation index and appropriate permissions. Set configuration through a trusted shell/secret manager;
`.env` files are never loaded. The runtime does not create resources or agents.

```sh
python -m src.program_coordinator.app --run \
  --owner owner-atlas --instance atlas-primary --conversation program-review \
  --message 'What information do you need to assess our next rollout wave?'
```

`--run` explicitly permits billed inference, approved reads and remote
response/continuation storage. No arguments defaults to a fixed
`explicit_run_required` blocker, never synthetic success.

- `config/agent.json` enables tools explicitly and intersects owner, registered
  agent and scenario grants. Work IQ and Web IQ default **off**.
- **Work IQ:** current delegated MCP `retrieve` only; every call needs a checked
  read approval. No legacy workload servers, app-only substitute, writes or
  sending tools. Source protection and tool errors fail closed.
- **Web IQ:** native `web_search`, only in explicitly public-research turns.
  Never combined with Work IQ, notifications or private memory.
- **Private Memory Preview:** exact explicit owner preference commands through
  a model function; namespace/owner/instance-derived scope, checked CRUD.
- **Search:** durable continuation pointers for ordinary/public conversations;
  not transcripts. Protected work/memory turns are isolated across requests
  because opaque historical responses cannot prove current source permissions.
- Fixed-label correlation traces contain no prompts, source text, identities,
  memory values or tokens. Answers/citations are owner-facing output, not traces.
- **Teams/email:** [explicit capabilities](docs/04-engineering/teams-email.md)
  wire source-scoped Work IQ reads and exact recipient/content-bound draft
  functions into existing dispatch. Drafts are caller-only, not Outlook items.
  The admission-gated host source replies only to authenticated originating
  conversations; it cannot override recipients or mint arbitrary send approval.
  `collaboration.outbound=false` does not suppress source-request chat progress:
  acknowledgement/final are separate one-attempt content slots, with at most 24
  typing frames and five-second SDK send deadlines. Email/notifications get no
  extra chat progress messages; unknown delivery is never retried.
  CLI replies and proactive/delegated sends remain hard approval-blocked.
  No live messaging or installed SDK compatibility is verified.

**No live hosted Activity/M365 deployment.** The CLI remains a local
operator workflow; owner strings are not Entra authentication. Offline host
schema validation (no credentials/cloud):

```sh
python -m src.program_coordinator.activity_host --validate-config
python -m unittest discover -s tests -p test_activity_host.py -q
```

`config/activity-host.json` contains placeholders, not a registered identity.
Selecting `collaboration.host=m365_agents` is valid but requires the separate
host entrypoint; actual launch requires trusted bindings/auth and SDK admission.
See [host setup and remaining live prerequisites](docs/04-engineering/teams-email.md#configuration-and-deployment-prerequisites).
The modular
[azd+Bicep foundation](infra/README.md) retains its read-only defaults. Separate
opt-in continuation RBAC and `python -m scripts.provision_search` expose repeatable
index setup (offline by default; remote creation requires explicit `--apply`).
Schema-read permission is separate from index-scoped document read/write.
These remain operator-authorized live prerequisites, not automatically applied.
There is no scheduler, marketplace publishing, graph ingestion or outbound
business action. See the [bounded runtime PRD](docs/02-prd/autopilot-runtime.md).

All future packages must satisfy [package policy](PACKAGE_SETUP.md): approved
metadata **and** artifact feeds, non-yanked direct/transitive releases strictly
before `2026-11-19T00:00:00Z`, verified provenance. The current checker distinguishes required SDK declarations from unverified
acquisition; it does not authorize SDK installation or prove import compatibility.
