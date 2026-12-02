# Offline package-policy prerequisite

The offline checks run directly from the repository on Python >=3.11 using only
the standard library. Production now declares **required SDK and OKF YAML dependencies** in
`pyproject.toml`; no compatible direct/transitive/build/artifact selection is
admitted or installed. `constraints.txt` records that unresolved boundary,
without pretending zero dependencies or eligible version pins. There is no
admitted build backend or supported `pip install .` workflow: pip's implicit
backend could acquire setuptools.

The OKF ingestion source adapter declares `ruamel.yaml>=0.18.6` as an API
baseline, not a selected release or publication/acquisition claim. It imports
no parser until authentic complete acquisition is admitted. The approved feed
has not supplied a verified compatible parser graph/artifact chain; there is
no installed YAML compliance proof. Do not substitute PyYAML's YAML 1.1 defaults,
pip-vendored/system copies, caches or a handwritten frontmatter subset.
Plain Markdown preparation and policy checks still require only stdlib.

Run without installing anything:

```sh
python -m scripts.package_policy
python -m unittest discover -s tests -p 'test_package_policy.py' -v
```

The CLI emits structured JSON. Required declarations produce
`dependencies_declared_acquisition_unverified`, exit 1, declarations_valid=true;
this is an honest blocker, not successful admission. Synthetic empty-manifest
cases may pass the bounded offline check; **`install_approved` is always false**.
Diagnostics use fixed reason codes
and never echo untrusted URLs, evidence, file contents or credentials.

## Policy reconciled

- Python feed: `https://packagefeedproxy.microsoft.io/pypi/simple`.
- npm feed: `https://packagefeedproxy.microsoft.io/npm/`.
- These Microsoft-owned feeds can proxy third-party-authored packages.
- Every selected direct/transitive version and artifact must be published
  **before `2026-11-19T00:00:00Z`**. All of November 18, 2026 UTC is permitted;
  the exact boundary and anything after it are denied.
- Publication assertions require an unambiguous RFC 3339 timestamp with seconds
  and an explicit timezone. Offsets normalize to UTC; unknown `-00:00`, naive
  times, missing evidence, invalid times and precision beyond six fractional
  digits are denied. Yanked must be literal JSON `false`, not `0` or `"false"`.
- Metadata and artifacts, including every asserted redirect hop, must remain
  within their ecosystem's exact HTTPS host and feed path boundary. Credentials,
  explicit ports, queries, fragments, encoded paths, traversal, backslashes,
  sibling hosts and public feeds are denied.

## Supported inputs and limits

Default inputs are repository `pyproject.toml`, `constraints.txt`, `pip.conf` and
`.npmrc`. The manifest supports only the checked-in project fields (`name`,
`version`, `description`, `requires-python = ">=3.11"`, `dependencies`).
Declarations support only a narrow name plus `==` or `>=` numeric/version-preview
baseline grammar; no extras, markers, direct URLs/paths, duplicates or override
selectors. These are unresolved required declarations, **not** package
resolution, publication evidence or acquired graphs. Valid nonempty declarations
never become `approved` or `install_approved`, including with empty evidence.
Unknown project/top-level sections fail closed, including dynamic, optional,
build-system and tool dependency selections. Constraints permit only blank
lines/comments; every actual selection/option is denied. Feed configurations
must match the supported approved-feed-only settings; extra indices, find-links,
additional pip sections/options and scoped npm registries are denied.

Known alternate root manifests/lockfiles are denied by presence, without reading
their contents (requirements text files, setup, Pipfile, Poetry, uv, PDM, npm,
yarn, pnpm, Conda and Pixi). This is a **bounded supported configuration**, not a
claim to interpret arbitrary files, nested workspaces or vendored code.

The offline CLI does **not** intercept pip/npm, inspect user/global configs or
process/CLI overrides, perform network requests, retrieve packages, verify
cache provenance, authenticate a feed, or establish a trustworthy acquisition
chain. Feed settings alone do not enforce package age or all bypass restrictions.
No acquisition/install is authorized by this checker, including from a cache.
Do not add packages, alternate feeds, direct URL/git/archive dependencies or
local/vendored bypasses to work around a denial.

## Optional untrusted evidence

`python -m scripts.package_policy --evidence path/to/evidence.json` additionally
checks a strict JSON graph. `--root` selects an alternate supported repository,
primarily for repo-local mutation tests. Symlink input files are denied.

Schema version 1 has exactly:

```json
{
  "schema_version": 1,
  "roots": [],
  "nodes": []
}
```

Each nonempty node has exactly `id`, `ecosystem` (`python` or `npm`), `name`,
`version`, `dependencies` (node IDs), `publication`, and `artifacts`.
Names/versions use the deliberately narrow ASCII alphanumeric/dot/hyphen/
underscore grammar; IDs are `ecosystem:name==version`. Publication contains
`timestamp`, `yanked`, and `metadata`. Metadata contains `url` and `redirects`
(a list of every asserted hop). Each artifact contains `timestamp`, `yanked`
and `provenance` (the same URL/redirects structure). At least one artifact is
required per node. Duplicate JSON keys, duplicate IDs/edges/roots, missing nodes,
unreachable nodes, missing fields and unknown fields (including `trusted`) fail
closed. All reachable direct and transitive nodes and all listed artifacts are
checked identically.

`validate_publication`, `validate_provenance`, and `validate_evidence` can prove
only **fragment consistency against policy**, never authenticity or completeness
of externally claimed acquisition evidence. Even apparently consistent nonempty
graphs receive `acquisition_unverified` and exit 1. Empty graph evidence cannot
mask declared dependencies. This validator lacks a trustworthy acquisition
verifier; it does not assert that genuine complete future SDK graphs are
inherently inadmissible or approve self-issued trust receipts.

## Production gate still open

Before any real dependencies, future implementation and its PRD must preserve
this cutoff reconciliation and add trustworthy approved-feed-only metadata and
artifact acquisition verification (all redirect hops, direct and transitive
versions, every selected artifact, missing/unverifiable/ambiguous publication
evidence, strict yanked handling, caches and every supported bypass/override).
An assertion such as `trusted=true` cannot replace that chain. Tests currently
prove local fail-closed behavior, **not actual feed provenance or production
dependency admission**.

## SDK acquisition recheck — November 30, 2026

**Current external blocker confirmed; no acquisition or installation.** A bounded
metadata-only recheck used the existing `inspect_python_feed` helper and
`validate_url` against four required deployment SDKs. This is a new observation,
not a reuse of the historical November 25/29 results. No code change or new
verifier can supply the missing external artifact/publication evidence.

Exactly four GETs requested
`https://packagefeedproxy.microsoft.io/pypi/simple/<package>/` with
`Accept: application/vnd.pypi.simple.v1+json`. Each request rejected redirects,
used a 20-second timeout and a 32 MiB response limit. All returned HTTP 200,
`Content-Type: application/vnd.pypi.simple.v1+json; api-version=7.2-preview.1`,
and `meta.api-version = "1.1"`.

| Package endpoint suffix | HTTP Date (UTC, November 30) | Advertised artifacts / off-feed | API-source baseline inspected, not selected |
| --- | --- | --- | --- |
| `azure-ai-projects/` | 09:08:00 | 70 / 70 | 2.11.0 |
| `azure-identity/` | 09:08:01 | 171 / 171 | 1.25.1 |
| `azure-search-documents/` | 09:08:03 | 120 / 120 | 12.2.0b1 |
| `azure-mgmt-cognitiveservices/` | 09:08:04 | 72 / 72 | 13.7.0 |

All **433** advertised artifact URLs failed the exact-feed URL validator.
Each baseline has a wheel and sdist; their sanitized advertised locations are
`https://ms-feed-25.pkgs.visualstudio.com/<feed-identifiers>/_packaging/<feed-identifiers>/pypi/download/<package>/<feed-version>/<filename>`.
For example, the Search wheel's suffix is
`azure-search-documents/12.2b1/azure_search_documents-12.2.0b1-py3-none-any.whl`.
Feed identifiers are redacted; no query credentials are retained.
The host alone establishes the policy violation; these are **advertised links,
not observed redirect destinations or fetched artifacts**.

| Baseline | Wheel `upload-time` assertion (UTC) | Sdist `upload-time` assertion (UTC) |
| --- | --- | --- |
| projects 2.11.0 | 2026-11-13T03:22:30Z | 2026-11-15T14:18:58Z |
| Identity 1.25.1 | 2026-07-24T15:57:22Z | 2026-08-07T23:58:41Z |
| Search 12.2.0b1 | 2026-11-16T20:18:24Z | 2026-11-16T20:01:27Z |
| management Cognitive Services 13.7.0 | 2026-07-30T01:39:17Z | 2026-11-11T20:58:49Z |

All eight baseline artifacts assert literal `yanked: false` and advertise core
metadata (a SHA-256 mapping or `true`). Those sidecars would use the off-feed
artifact locations and were not requested. Proxy upload assertions precede
`2026-11-19T00:00:00Z`, but do not independently establish original publication,
release-wide unyanked status, artifact integrity or a compatible dependency graph.
HTTP Date is only a response diagnostic.

Fetching stopped after this four-endpoint diagnostic pass: **zero artifact or
sidecar requests, zero followed redirects, no public fallback/cache/host SDK
reuse, no environment creation, installation, SDK imports or cloud actions**.
Other declared SDKs and transitive/build dependencies were not re-queried:
these required roots already block the whole graph. No eligible graph is
established; this is not a permanent prohibition on genuinely verifiable graphs.

**Next action:** the approved-feed operator must serve artifact bytes and core
metadata inside the exact approved host/path without off-feed redirects, and
provide authoritative original-publication and release/artifact yanked evidence.
Then implement trustworthy bounded acquisition/integrity verification and
target-specific complete direct/transitive/build resolution before installation,
followed by actual SDK import/signature/serialization checks. That production
verifier remains an implementation gap independent of feed repair. The current
metadata helper and offline checker are diagnostics, not admission. Keep
declarations, unresolved constraints and runtime admission gates unchanged.

Validation on Python 3.13.18: approved-feed configuration passed; **61 focused
tests passed** (37 package-policy, 10 deployment-SDK and 14 runtime-SDK tests).
`python -m scripts.package_policy` returned the expected exit **1**,
`declarations_valid=true`, `dependencies_declared_acquisition_unverified` and
`install_approved=false`. Only this evidence documentation and its package-setup
summary changed; no new implementation was warranted by the current blocker.

## SDK feed investigation — November 25, 2026

**Blocked: no eligible dependency selection and no installation.** The exact
Autopilot sample requirements were read from
`/Users/dennis/hack/foundry-samples/samples/python/foundry-autopilot-agent/src/hello_world_a365_agent/requirements.txt`.
All 18 baselines below were queried exclusively at
`https://packagefeedproxy.microsoft.io/pypi/simple/<normalized-name>/`.
No artifact or external metadata endpoint was requested.

The new explicit `inspect_python_feed(package, media_type)` helper acquires only
Simple metadata. It normalizes package names, permits only the exact approved
endpoint and the two media types below, rejects **all redirects**, requires HTTP
200 and matching response content type, bounds responses to 32 MiB and requests
with a 20-second timeout. Transport errors have fixed reason codes. It returns
raw metadata and HTTP diagnostics with `install_approved=False`; it neither
interprets publication evidence nor resolves/adopts dependencies. The offline
CLI remains unchanged. Tests use mocked transport, not live-feed availability.

### Exact response and provenance findings

- JSON negotiation: `Accept: application/vnd.pypi.simple.v1+json`; every baseline
  returned HTTP **200**,
  `Content-Type: application/vnd.pypi.simple.v1+json; api-version=7.2-preview.1`,
  and body `meta.api-version = "1.1"`.
- HTML negotiation: `Accept: text/html`; every baseline returned HTTP **200**,
  `Content-Type: text/html; api-version=7.2-preview.1` and a Simple 1.1 HTML page.
- JSON has PEP 700 `upload-time`, `yanked`, hashes, `requires-python` and advertised
  core-metadata hashes. All **15,195** listed artifacts have `upload-time`, but
  every artifact URL is hosted at **`ms-feed-25.pkgs.visualstudio.com`**, outside
  the exact approved host/path. None may be fetched under this policy, even
  though the package index itself is approved. Hashes do not repair provenance.
- Every HTML artifact link is also off-feed. All links advertise core metadata;
  none has an upload-time attribute. HTML has no publication timestamp fallback.
  Zero `data-yanked` attributes were observed; absent attributes mean unyanked
  in HTML semantics, not independently authenticated release evidence.
- JSON `yanked` is literal `false` for every candidate listed below. This is an
  observed feed assertion, not verification of downloaded bytes. Core-metadata
  sidecars would inherit the off-feed artifact locations; they were not fetched.
  Consequently `Requires-Dist`, transitive resolution, build requirements,
  target-wheel selection, integrity and full graph compatibility are **unverified**.
- PEP 700 `upload-time` describes artifact upload to the repository. These
  proxy-provided values are not independently established original/upstream
  publication times. Differing wheel/sdist dates are kept as ranges, never
  collapsed into an invented release date. No HTTP `Date` is used as publication.
- Two negotiation passes were used for all baselines. The initial
  `azure-ai-projects` probe also used JSON and HTML; a final JSON-only correction
  pass for `aiohttp`/`httpx` applied explicit stable-only version semantics.
  Total: **40 metadata GETs**, no followed redirects or artifact downloads.
  No further retry, public fallback, cache use, install or environment creation.

The initial Azure probe had HTTP `Date` values `2026-11-25T15:51:09Z` (JSON) and
`2026-11-25T15:51:11Z` (HTML). The main pass is below; these are response diagnostics
only. The final JSON-only correction pass had `2026-11-25T15:53:04Z` for `aiohttp`
and `2026-11-25T15:53:07Z` for `httpx`. Artifact/link counts matched between the
two representations.

| Normalized package endpoint | JSON HTTP Date (UTC, 2026-11-25) | HTML HTTP Date (UTC, 2026-11-25) | Artifacts, all off-feed |
|---|---|---|---:|
| microsoft-agents-hosting-aiohttp | 15:52:20 | 15:52:22 | 270 |
| microsoft-agents-hosting-core | 15:52:20 | 15:52:23 | 270 |
| microsoft-agents-authentication-msal | 15:52:20 | 15:52:22 | 270 |
| microsoft-agents-activity | 15:52:20 | 15:52:22 | 270 |
| microsoft-agents-a365-notifications | 15:52:23 | 15:52:25 | 68 |
| azure-ai-projects | 15:52:24 | 15:52:25 | 70 |
| azure-core-tracing-opentelemetry | 15:52:24 | 15:52:25 | 26 |
| azure-identity | 15:52:25 | 15:52:27 | 171 |
| azure-keyvault-secrets | 15:52:26 | 15:52:28 | 58 |
| azure-monitor-opentelemetry | 15:52:26 | 15:52:28 | 90 |
| opentelemetry-api | 15:52:26 | 15:52:28 | 169 |
| opentelemetry-sdk | 15:52:28 | 15:52:30 | 168 |
| opentelemetry-instrumentation-httpx | 15:52:29 | 15:52:32 | 120 |
| aiohttp | 15:52:30 | 15:52:33 | 10,746 |
| httpx | 15:52:30 | 15:52:31 | 145 |
| python-dotenv | 15:52:32 | 15:52:33 | 102 |
| pydantic | 15:52:33 | 15:52:37 | 2,066 |
| typing-extensions | 15:52:33 | 15:52:35 | 116 |

### Baseline-by-baseline result

“Latest observed” is the greatest PEP 440 artifact-filename version in the
returned feed, including prereleases; it does **not** mean approved or newest
chronologically uploaded. “Date/spec candidate” is only the greatest
baseline-compatible version whose listed artifact upload-time assertions all
precede the cutoff and whose yanked assertions are false. Prereleases are
explicitly enabled for the four `1.1.0.dev7` SDK minima, `1.0.0b12` tracing and
`0.52b0` instrumentation; other minima use stable-only matching. Existing pip
26.2.2 PEP 440 tooling was used for reporting without installation, not as
provenance evidence. Every candidate's declared `requires-python` accepts 3.13,
but runtime/API/transitive compatibility is not proven. **Every eligible
selection remains none** because artifact provenance and full resolution fail.

Timestamps below are the exact minimum–maximum observed candidate artifact
`upload-time` values, in UTC (zero fractional microseconds omitted).
`false / off-feed / graph unknown` applies to every row.

| Baseline | Latest observed | Date/spec candidate (not approved) | Candidate upload-time assertion range | Latest eligible compatible selection |
|---|---|---|---|---|
| `microsoft-agents-hosting-aiohttp>=1.1.0.dev7` | 1.10.0.dev11 | 1.10.0.dev11 | 2026-11-17T09:16:44Z – 2026-11-18T01:23:24Z | None |
| `microsoft-agents-hosting-core>=1.1.0.dev7` | 1.10.0.dev11 | 1.10.0.dev11 | 2026-11-17T09:16:45Z – 2026-11-17T17:36:51Z | None |
| `microsoft-agents-authentication-msal>=1.1.0.dev7` | 1.10.0.dev11 | 1.10.0.dev11 | 2026-11-17T09:16:41Z – 2026-11-18T13:22:00Z | None |
| `microsoft-agents-activity>=1.1.0.dev7` | 1.10.0.dev11 | 1.10.0.dev11 | 2026-11-17T09:16:38Z – 2026-11-17T17:55:28Z | None |
| `microsoft_agents_a365_notifications>=0.1.0` | 2.0.0 | 2.0.0 | 2026-10-20T20:39:28Z | None |
| `azure-ai-projects==2.4.0` | 2.11.0 | **2.4.0 (pin preserved)** | 2026-07-28T16:23:30Z – 2026-08-11T07:20:33Z | None |
| `azure-core-tracing-opentelemetry>=1.0.0b12` | 1.0.0b13 | 1.0.0b13 | 2026-07-23T18:44:51Z – 2026-08-07T22:23:36Z | None |
| `azure-identity>=1.17.0` | 1.27.0 | 1.27.0 | 2026-10-26T23:35:07Z – 2026-10-27T13:08:39Z | None |
| `azure-keyvault-secrets>=4.8.0` | 4.12.0 | 4.12.0 | 2026-10-28T02:36:14Z – 2026-10-28T22:23:59Z | None |
| `azure-monitor-opentelemetry>=1.6.0` | 1.8.12 | 1.8.12 | 2026-11-06T03:05:21Z – 2026-11-10T14:28:36Z | None |
| `opentelemetry-api>=1.31.0` | 1.45.2 | 1.45.2 | 2026-11-05T17:29:08Z – 2026-11-05T17:30:16Z | None |
| `opentelemetry-sdk>=1.31.0` | 1.45.2 | 1.45.2 | 2026-11-05T17:29:53Z – 2026-11-07T03:10:30Z | None |
| `opentelemetry-instrumentation-httpx>=0.52b0` | 0.66b2 | 0.66b2 | 2026-11-05T17:38:08Z – 2026-11-10T06:35:07Z | None |
| `aiohttp>=3.10` | 4.0.0a1 | **3.14.5 (stable)** | 2026-10-18T00:59:18Z – 2026-10-19T17:12:32Z | None |
| `httpx>=0.24.0` | 1.0.dev6 | **0.28.1 (stable)** | 2026-07-23T18:58:27Z – 2026-07-30T16:23:39Z | None |
| `python-dotenv>=1.0.0` | 1.2.4 | 1.2.4 | 2026-10-08T05:36:12Z – 2026-10-08T16:07:40Z | None |
| `pydantic>=2.0.0` | 2.14.3 | 2.14.3 | 2026-11-12T09:17:03Z – 2026-11-12T09:23:19Z | None |
| `typing-extensions>=4.0.0` | 4.16.0 | 4.16.0 | 2026-07-21T10:20:28Z – 2026-08-02T06:16:35Z | None |

The distinct latest-observed upload-time ranges are:
`azure-ai-projects` 2.11.0: `2026-11-13T03:22:30Z`–`2026-11-15T14:18:58Z`;
`aiohttp` 4.0.0a1: `2019-10-09T11:29:56Z`–`2026-11-12T15:31:10Z`;
`httpx` 1.0.dev6: `2026-09-07T21:44:15Z`–`2026-11-12T04:26:22Z`.
All other latest-observed versions have the same range as their date/spec
candidate. Broad proxy upload ranges are not a basis for API compatibility
claims or original-publication certification.

### Required next action

The feed operator must expose artifact bytes and core metadata through the
**exact approved feed**, without external redirects, together with trustworthy
publication evidence. Then perform complete direct/transitive and build graph
resolution, verify all selected artifacts and publication/yanked evidence, and
test the pinned sample SDK APIs before changing dependencies. An off-feed URL
must not be rewritten speculatively or approved because its owner is Microsoft.
Keep the manifest and constraints unchanged while this blocker remains.

Shortest focused validation command (offline, no install):

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH python -m unittest discover -s tests -p 'test_package_policy.py'
```

A passing zero-dependency check proves nothing about authentic SDK adoption.
The concrete learning is that **PEP 700 dates on an approved Simple response
do not approve the off-feed artifact/metadata locations it advertises**.

Validation performed: the focused package-policy suite passed **35 tests**;
the full existing suite passed **136 tests** (131 baseline plus five new feed
inspection tests). The report's 18 candidate versions and timestamp range
endpoints were cross-checked against the acquired responses before discarding
the repo-local inspection scratch file. No dependency manifest/constraint
changes, package installs, cloud actions or git mutations were performed.

## Graph Explorer SDK declaration — November 29, 2026

The [current official Python preview overview](https://learn.microsoft.com/en-us/python/api/overview/azure/search-documents-readme?view=azure-python-preview)
now supplies **12.2.0b1** and its default **2026-11-01-preview** API as source
evidence. The [Graph Explorer](graph-explorer.md) uses that explicit preview
baseline in the manifest; this is not a guessed minimum, an admitted selection,
or proof of installed compatibility. The earlier November 25 investigation
below is historical and did not have this numeric overview evidence.

A November 29 metadata-only approved-feed recheck found both 12.2.0b1 artifact
URLs still on `ms-feed-25.pkgs.visualstudio.com`, outside the exact approved
feed path. No artifact or sidecar was fetched, no redirects followed, no local
wheels reused, and no packages installed. Original publication evidence and
direct/transitive acquisition remain unverified. The checker, comment-only
constraints, strict UTC cutoff and yanked/ambiguity rules are unchanged.

## Search graphs and Memory follow-up — November 25, 2026

**Still blocked; no dependencies admitted.** Complete Python portions and shared
prerequisites were read from these official pages, without executing their
public-feed install commands or following their package-site links:

- [Entity graph](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-entity-graph?tabs=python)
  (page `ms.date`: November 23; `updated_at`: November 24, 2026).
- [Topic graph](https://learn.microsoft.com/en-gb/azure/search/agentic-knowledge-source-how-to-topic-graph?tabs=python)
  (page `ms.date`: November 7; `updated_at`: November 19, 2026).
- Their referenced [knowledge-base prerequisites](https://learn.microsoft.com/en-us/azure/search/agentic-retrieval-how-to-create-knowledge-base#prerequisites)
  (page `ms.date`: November 23; `updated_at`: November 24, 2026).
- [Memory Python workflow](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/memory-usage?pivots=python)
  (page `ms.date`: October 6; `updated_at`: November 24, 2026).

### What the documentation actually requires

The Search prerequisite names **`azure-search-documents`, latest preview**, for
SDK definition-management examples; it supplies **no numeric minimum preview
version**. Both graph pages refer to that prerequisite, require Python >=3.10,
and use `2026-11-01-preview` for the service contract. Neither that REST version
nor the observed package version establishes SDK feature compatibility. Do not
invent a lower bound such as `>=12.2.0b1`: that version is a feed observation,
not an explicitly documented minimum. Consequently whether a numeric
doc-required preview exceeds date-eligible versions is **unverifiable**.

The Memory prerequisite explicitly says **`azure-ai-projects>=2.3.0`**. This
does not replace the sample's **`==2.4.0`** pin. Both the pin and the newly
reobserved 2.11.0 meet that numeric minimum, but neither has been verified against
the documented `beta.memory_stores` API. `azure-identity` is also explicitly
required by Search keyless prerequisites and imported in all these workflows;
the docs give no numeric minimum. Its prior sample baseline/result above stays
unchanged and was not re-queried.

The required SDK surface includes Search index/knowledge-source/knowledge-base
provisioning and readback, native paged `list_knowledge_bases`, entity ontology
and graph extraction models, graph retrieval/hydration and `SearchClient.graph`,
and topic `balanced`/`diverse`/`none` models. Entity provisioning completion is
not implied by creation: generated `graphIndex` and synchronization completion
must be checked. Topic examples assume already populated content/topic indices.
The Memory Python examples cover `beta.memory_stores` store CRUD, item CRUD,
scope deletion, `begin_update_memories` polling/chaining, `search_memories`,
`MemorySearchPreviewTool`, procedural-memory/default-TTL options and
remember/forget responses. These are documented acceptance targets, **not
verified features of either observed package**. Search/model continuation,
native paging and runtime API signatures still need package and integration
verification; version ordering alone proves none of them.

### Exact additional metadata observations

Only four additional GETs were performed, JSON and HTML once for each exact
endpoint below, using the existing bounded metadata-only helper. All returned
HTTP **200**, with no followed redirects. JSON content type was
`application/vnd.pypi.simple.v1+json; api-version=7.2-preview.1` and
`meta.api-version` was `"1.1"`; HTML content type was
`text/html; api-version=7.2-preview.1`. These match the supported negotiations.

| Exact approved endpoint | JSON HTTP Date (UTC, 2026-11-25) | HTML HTTP Date (UTC, 2026-11-25) | JSON artifacts / HTML links | JSON upload-time / literal-false yanked / core-metadata counts |
|---|---|---|---:|---:|
| `https://packagefeedproxy.microsoft.io/pypi/simple/azure-search-documents/` | 15:59:33 | 15:59:35 | 120 / 120 | 120 / 120 / 120 |
| `https://packagefeedproxy.microsoft.io/pypi/simple/azure-ai-projects/` | 15:59:36 | 15:59:38 | 70 / 70 | 70 / 70 / 70 |

**All 190 JSON artifact URLs and all 190 HTML links are off-feed**, hosted at
`ms-feed-25.pkgs.visualstudio.com`. All 190 HTML links advertise core metadata;
zero HTML upload-time or `data-yanked` attributes were present. No artifacts,
core-metadata sidecars, public package endpoints, cache or alternate routes were
accessed. Approved metadata responses do not approve their advertised locations.
This follow-up brings the investigation to **44 metadata GETs** total, for
19 distinct package names (18 original baselines plus Search).

Search returned 60 filename-derived PEP 440 versions: 58 have all listed
artifact upload assertions before the cutoff and literal-false yanked values;
two do not pass that combined assertion check. Projects returned 35 versions,
all passing that combined assertion check. These counts neither authenticate
original publication nor admit any artifact. Existing PEP 440 tooling was used
without installation. Response `Date` values are diagnostics only.

### Complete newly grounded candidate table

“Latest observed” means greatest filename-derived PEP 440 version in the feed,
not proven original publication or newest upload. Search reporting explicitly
includes previews; Memory's numeric minimum uses stable candidates. Every row
has two listed artifacts; yanked is literal `false` for both, artifact and
sidecar provenance is **off-feed**, and dependency/build/API compatibility is
**unknown**. `requires-python` assertions accept Python 3.13. All dates are
proxy feed **upload-time assertions**, not original-publication proof.

| Documentation requirement / preserved sample baseline | Latest observed | Greatest date/spec candidate (not approved) | Candidate upload-time assertion range (UTC) | Candidate requires-python | Eligible compatible selection |
|---|---|---|---|---|---|
| Search `azure-search-documents`: latest preview; numeric minimum unspecified | 12.2.0b1 | 12.2.0b1 (greatest date-assertion preview; documented SDK compatibility unverified) | 2026-11-16T20:01:27Z – 2026-11-16T20:18:24Z | >=3.10 | None |
| Memory `azure-ai-projects>=2.3.0` | 2.11.0 | 2.11.0 (numeric spec only) | 2026-11-13T03:22:30Z – 2026-11-15T14:18:58Z | >=3.10 | None |
| Preserved sample `azure-ai-projects==2.4.0` | 2.11.0 | 2.4.0 (pin preserved) | 2026-07-28T16:23:30Z – 2026-08-11T07:20:33Z | >=3.9 | None |

The latest observed Search preview equals the greatest date-assertion preview;
there is no observed version-order/cutoff conflict for that candidate. This
does **not** resolve the missing documented numeric minimum or certify support
for November graph APIs. Projects 2.11.0 similarly remains only an observed
numeric candidate, not proof of support for the latest Memory additions.

### Operator evidence and validation

Stop installation until the feed operator supplies artifact bytes and
core-metadata sidecars through the exact approved host/path, without off-feed
redirects, plus trustworthy original-publication and yanked evidence for every
selected direct/transitive/build version and artifact. Search additionally needs
an authoritative version-specific SDK support statement or verified source/API
evidence for the documented graph/provisioning/paging/continuation surface.
Memory needs the same version-specific verification for the preserved pin and
any proposed replacement. Never guess artifact routes or a numeric SDK minimum.
The manifest and constraints remain unchanged: no admissible graph exists.

Added one focused regression test covering JSON and HTML responses advertising
off-feed artifacts/core metadata: the raw bodies remain metadata only, exactly
one approved endpoint is requested, no sidecar/artifact is fetched, and install
approval remains false. Focused suite: **36 passed**; full suite: **137 passed**.
The offline CLI still reports `zero_dependency_repository` with
`install_approved=false`. No production package admission is claimed.

Shortest focused command (disable bytecode writes when avoiding cache changes):

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -p 'test_package_policy.py'
```
