# Import local Markdown and Open Knowledge Format as shared documents

`scripts.ingest_markdown` prepares a separate **shared document corpus**, not
continuation/session records or private Foundry Memory. It never executes
Markdown, extracts entities, creates graphs, calls an embedding model, deletes
documents, changes existing indexes, or changes permissions. Explicit
`--apply --create-index` can create a missing dedicated corpus index.

## Current retrieval boundary

The coordinator now dispatches `shared_knowledge_search(query,limit)` through
the official aio Search source adapter. The exact eleven-field schema is shared
with this importer through `shared_documents.py`. Project setup and hosted
deployment derive `read_sources` from trusted deployment `runtime_sources`,
actual tenant/Search outputs and agent instance owners. The default deployment
template configures shared grounding and local ontology with intersected tool
grants; standalone legacy config without remote bindings remains unconfigured.
See [configuration and all five read tools](developer-guide.md#coordinator-read-only-context-sources).
Ingestion alone does not enable retrieval or admission.
`AUTOPILOT_STATE_INDEX` still names only the continuation index, never this corpus.

## Configured day-one import

Use the same operator-approved deployment and agent files as
`scripts.configure_project` and `scripts.deploy_application`. After planning
and separately authorized/admitted setup, shared indexes already exist empty.
Import into a selected instance's configured corpus without retyping or
inventing endpoints, names or sharing scopes:

```sh
azd exec python -m scripts.ingest_markdown -- ./meeting-notes \
  --deployment-config /trusted/deployment.json --agent-config /trusted/agent.json \
  --instance atlas-primary --corpus engineering --type meeting-summary --recursive --dry-run
```

Tenant derives from `AZURE_TENANT_ID` and must equal deployment `tenant_id`;
program/shared owner/corpora derive from that instance's `runtime_sources`.
The shared owner must match the agent instance owner. The dedicated index is
`shared-documents-` plus a deterministic SHA256 tenant/owner/program boundary
suffix, exactly as in the emitted runtime config. Same-boundary instances share
one corpus/index; different boundaries get distinct names. A corpus outside the
configured list, unknown instance, mismatched manual `--index`/scope override,
or synthetic `offline_example=true` deployment fails before reading documents
or authenticating. The legacy explicit scope flags below remain supported.

Only after SDK admission, approved content/scope, index readback and scoped
ingestion identity access, replace `--dry-run` with `--apply`. Setup uses the
existing creation-only helper and the exact eleven-field schema, not continuation
fields. Runtime needs its own exact index-scoped Search Index Data Reader grant;
ingestion's document-write permissions are not granted to runtime. Empty index
creation is neither document upload nor graph extraction. Default private memory
read capability uses the separate Foundry project/store and never treats these
shared documents as private memory.

## Offline preparation (stdlib only)

Run from the repository root with the repository's existing Python setup:

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
python -m scripts.ingest_markdown --help
python -m scripts.ingest_markdown ./meeting-notes \
  --index shared-documents-engineering --tenant tenant-one \
  --owner owner-atlas --program atlas --corpus engineering-meetings \
  --type meeting-summary --recursive --dry-run
```

Dry-run is the default. Output is a JSON object containing `index_definition`,
the **complete exact documents**, and an exclusion count; it imports no Azure
SDKs, reads no live environment configuration, creates no credentials, and
contacts no service. Output deliberately contains document content: treat it
as sensitive, not as telemetry or a public log. Failed input produces only a
fixed reason, never file paths/content or underlying service messages.

Use an explicit category per invocation/folder:

| Files | `--type` |
|---|---|
| Meeting summaries | `meeting-summary` |
| Requirements documents | `requirements` |
| Architecture proposals | `architecture-proposal` |
| Org charts written in Markdown | `org-chart` |
| Test specifications | `test-specification` |

These are provenance labels, not an inferred ontology. Reuse the same logical
`--corpus` for subsequent imports of the same folder. Tenant, owner, program,
corpus use the coordinator's existing lowercase identifier contract
(`[a-z0-9_-]{1,64}`); they are **trusted operator declarations**, not proof of
end-user identity or permission.

Only UTF-8 `.md`/`.markdown` files (case-insensitive suffix) are read.
The guarded filesystem walk requires POSIX directory descriptors and
`O_NOFOLLOW` (macOS/Linux); unsupported platforms fail explicitly.
Recursion is off unless requested. Hidden names, names containing `secret`,
`credential`, `password`, `token`, or `private-key`/`private_key`, symlinks,
non-Markdown files and non-recursed directories are excluded and counted.
Root/ancestor symlinks and `..` root traversal are refused.
This filename filter is **not secret detection**: operators must approve the
contents and sharing scope before any import.

Bounds: 64 KiB/file, 8 MiB content/run, 500 documents/run, 10,000 examined
directory entries, nesting depth 16, relative path length 1,024 characters,
50 documents/upload batch. Empty, NUL-containing, invalid UTF-8, unreadable,
changed-during-read or oversized files abort preparation; no documents upload
until the whole folder validates. An empty selected corpus fails explicitly.
Keep input folders stable while scanning; this is not a filesystem snapshot.

## Open Knowledge Format v0.3: explicit opt-in

This mode targets the authoritative
[OKF v0.3 SPEC.md](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md).
The [annotated guide](https://okf.md/spec/) still annotates v0.1 in its main text;
its v0.3 summary is informative, not a replacement for the normative spec.

**Current blocker:** semantic OKF preparation is not operational. For a file
with delimited frontmatter, real `--format okf --dry-run` returns
`{"status":"failed","reason":"okf_yaml_acquisition_unverified"}` before importing
any external YAML parser or contacting a service. There is no raw-text or
JSON-only fallback masquerading as YAML support. The YAML source adapter and
typed-output/event/node seam tests are implemented, but are not installed
YAML conformance evidence. `ruamel.yaml>=0.18.6` is an unresolved source API
baseline only, not an admitted selection. No packages were installed, selected
or admitted; no approved-feed metadata/artifact acquisition chain has been
verified. Authentic acquisition verification remains unavailable.
Plain Markdown dry-run remains fully stdlib-only and usable.

Exact operator invocation (after parser admission, for semantic preparation):

```sh
python -m scripts.ingest_markdown ./knowledge-bundle --format okf \
  --index shared-documents-engineering --tenant tenant-one \
  --owner owner-atlas --program atlas --corpus engineering --dry-run

# Same configured boundary as Markdown; no --type and no --recursive needed.
azd exec python -m scripts.ingest_markdown -- ./knowledge-bundle --format okf \
  --deployment-config /trusted/deployment.json --agent-config /trusted/agent.json \
  --instance atlas-primary --corpus engineering --dry-run
```

Synthetic `knowledge-bundle/tables/orders.md`:

```markdown
---
type: Example Table
title: "注文 — Orders"
tags: [sales, orders]
sources:
  - resource: /references/policy.md#recognition
    last_modified: 2026-06-30
    x-example-review: {queue: finance}
generated: {by: "example-tool/1", at: "2026-06-30T14:00:00Z"}
verified: {by: "human:example-reviewer", at: "2026-07-01T09:00:00Z"}
status: stable
stale_after: "2026-12-31"
---
# Schema
[Customers](customers.md#key) relate to these orders.
```

The bounded source contract, pending admitted parser validation:

- A bundle tree is always scanned recursively. Only case-sensitive `.md`
  files with exact leading/closing `---` lines and a nonempty string `type`
  are concepts. `index.md` and `log.md` are reserved at **every** level and
  never indexed, even with `type`. Reserved files are not parsed/validated;
  bundle metadata/index/log conformance validation is not implemented.
  Non-`.md` files, including `.markdown` and `.MD`, are assets, never read.
  Hidden paths and all symlinks are excluded, as are existing sensitive-name
  filters. This is deliberately stricter than allowing in-bundle symlinks.
- No frontmatter/no type/null/empty type means a nonconcept skip. Successful
  preparation adds `okf_version`, `skipped_entries` reason counts and aggregate
  `warnings` (including reserved/assets/hidden/sensitive/symlink skips).
  An all-nonconcept scan fails `input_no_documents` with skip counts.
  Actual unterminated frontmatter errors immediately; malformed YAML is never
  silently skipped. Parser exceptions are sanitized to
  `okf_frontmatter_invalid`; no source snippets are disclosed in failures.
- The source uses a pure safe YAML parser with explicit YAML 1.2 core
  scalar resolution, duplicate-key rejection and no custom/object tags or
  YAML 1.1 directive downgrade. Dates are not implicitly coerced; an explicit
  safe `!!timestamp` is supported as OKF's native-timestamp exception.
  Frontmatter is bounded to 32 KiB; event/expanded-node visits to 10,000,
  nesting to 32 and alias references to 32. Cycles are rejected before
  construction. These require real admitted-parser syntax tests before use;
  mocked events/nodes/typed outputs do not establish parser compliance.
- Unknown type values and extension keys at every level are retained.
  `document_type` takes YAML `type`; `title` takes a nonempty string title or
  the filename stem (not a body heading). Labels are bounded to 512 characters
  without controls; indexed titles retain the existing 512-character cap and
  replace display control characters with spaces (raw metadata is unchanged).
  These application limits are not universal OKF conformance guarantees.
  Every original UTF-8 byte is retained through `content` (including CRLF,
  frontmatter, nested provenance/extensions, timestamps and Markdown body).
  `source_sha256` hashes the actual raw bytes, not reserialized metadata.
  There are no new index columns; the exact eleven-field schema is unchanged.
- `source_path` is bundle-relative provenance. Removing `.md` yields the OKF
  concept ID (`tables/orders` above). Search keys remain the existing scoped
  `shared-md-v1-` path hash, so repeated imports are deterministic and switching
  a given scope/path between Markdown and OKF **updates the same document**,
  not duplicate mode-specific IDs. Use a separate corpus for a different bundle
  with overlapping paths. Raw source and arbitrary metadata never override
  operator tenant/owner/program/corpus/index/endpoints/grants or `trust`.
- All relative and bundle-root links, fragments, source path/URI descriptors,
  footnotes and executor/attester/computation declarations remain **data in
  the original content**. No link is fetched, no asset or linked `.env` is read,
  and no code/attester/executor runs. Link/path resolution, recursive provenance
  inference, graph construction and CommonMark rendering are not implemented.
  This is not a full OKF consumer: consumers needing resolved relationships
  must implement the §6 rules without out-of-bundle local reads.
- `trust` stays `untrusted-grounding`, including files claiming human verification.
  This importer does not calculate OKF trust tiers, freshness or current-status
  filtering, follow `superseded_by`, or attest values. All concepts, including
  deprecated/unknown-status/malformed-staleness concepts, remain raw grounding;
  no value is labeled fresh, current or attested. Optional scalar tags and
  bare-map provenance/verification families are retained verbatim, not split,
  destructively normalized or interpreted as application trust.

The coordinator accepts bounded unknown document types through its existing
scoped shared Search query and returns source paths/hashes and raw metadata
within its existing **4,000-character content / 200-character title** excerpt
limits (`truncated` marks content truncation). Full content remains indexed;
retrieval is not a promise to return all frontmatter in a large document.
No private/continuation index is repurposed. Concept relationships are not
managed Azure entity/topic graph evidence. `--apply` still requires the separate
unchanged official Search SDK admission, exact schema checks, create-only
authorization, bounded no-retry uploads and complete document readback.

## Dedicated index and live prerequisites

The emitted `index_definition` is the authoritative provisioning contract.
For first-time setup, an authorized operator uses `--apply --create-index`.
The shared admission-gated factory supplies official `SearchIndex` and
`SearchField` models and asynchronous `SearchIndexClient.create_index`.
It creates only after a 404, validates the returned model and reads back the
exact schema **before any document uploads**. An existing compatible index
is reused; an incompatible index fails without any index or document writes.
A create conflict (409/412) triggers one schema readback: only a compatible
winner is accepted. There is no upsert, index update, delete or creation retry.
Other failures/unknown creation outcomes stop uploads; a created index may
remain after a later failure. Do not delete it automatically.

Without `--create-index`, a missing index fails explicitly.
`--create-index` without `--apply` is rejected and performs no cloud work.
Do not use the continuation-only `scripts.provision_search` schema for this
corpus. No deployment or role changes are performed here.

All fields are retrievable scalar `Edm.String`:

- `id`: sole key, `shared-md-v1-` plus a SHA-256 of tenant/owner/program/corpus
  and root-relative source path.
- `tenant`, `owner`, `program`, `corpus`, `document_type`: filterable scope and
  category fields.
- `source_path`: portable relative provenance; no absolute local filename.
- `source_sha256`: SHA-256 of original UTF-8 file bytes.
- `title`: first nonempty `# ` heading, otherwise filename stem; capped at 512
  characters.
- `content`: original decoded Markdown; `title` and `content` are searchable.
- `trust`: always `untrusted-grounding`.

Other fields are nonsearchable; all are nonsortable/nonfacetable. Duplicate,
missing, extra, vector or differently configured fields are rejected before
writes. Existing vector-index/topic configurations are unsupported, not filled
with meaningless vectors. This plain text contract needs no chunking or
embeddings.

Use existing deployment auth conventions: trusted shell configuration,
`AZURE_SUBSCRIPTION_ID`, optional `AZURE_TENANT_ID`,
`AZURE_AI_SEARCH_ENDPOINT`, and the official asynchronous `AzureCliCredential`
from the shared admission-gated factory. No `.env` loading or API-key fallback.
When using a UUID tenant identifier, use its lowercase form consistently for
`--tenant`; ensure it agrees with the actual authenticated tenant yourself.
Ingestion uses stable `2025-09-01`; the optional coordinator source adapter uses
`2026-11-01-preview` with the same exact text schema. Service/API compatibility
must be verified separately from offline schema checks.

An uploader needs **Search Index Data Contributor** on this dedicated index,
plus the existing **Reader** definition-read permission on the Search service.
First-time `--create-index` also needs **Search Service Contributor**; runtime
readers need **Search Index Data Reader** on the corpus. Existing continuation
grants do not authorize the new index. See the repository's
`infra/core/security/search-object-access.bicep` and index-scoped data role
pattern; do not widen continuation permissions to make imports work.

```sh
# Supply these non-secret values through a trusted shell; authenticate Azure CLI.
export AZURE_SUBSCRIPTION_ID='<subscription-uuid>'
export AZURE_TENANT_ID='<tenant-uuid>'
export AZURE_AI_SEARCH_ENDPOINT='https://example-search.search.windows.net'
# First-time setup and import (once authentic SDK acquisition is admitted):
python -m scripts.ingest_markdown ./meeting-notes \
  --index shared-documents-engineering --tenant "$AZURE_TENANT_ID" \
  --owner owner-atlas --program atlas --corpus engineering-meetings \
  --type meeting-summary --recursive --apply --create-index

# Subsequent import: validate the existing index, then update stable document IDs.
python -m scripts.ingest_markdown ./meeting-notes \
  --index shared-documents-engineering --tenant "$AZURE_TENANT_ID" \
  --owner owner-atlas --program atlas --corpus engineering-meetings \
  --type meeting-summary --recursive --apply
```

**Production gate remains closed today:** the expected live result is
`sdk_acquisition_unverified`, before Azure imports, credentials or networking.
Declarations are not admitted installations. This workflow never installs or
admits dependencies, accepts an override receipt, or falls back to REST.
The inclusive November 18, 2026 cutoff and all exact-feed/provenance/yanked
rules remain unchanged. Future live use needs authentic complete acquisition
verification and selected SDK/schema compatibility, not merely passing mocks.
Successful imports include `index_status`: `created`, `existing`, or
`existing_after_create_conflict`; only readback-confirmed document counts are
reported as confirmed. Markdown dry-run output is unchanged: `status`, `applied`,
`index_definition`, `documents`, `excluded_entries`; document count is
`len(documents)`, with full bodies intentionally emitted as sensitive
preparation output, not routine logs.

## Reimports and uncertain writes

IDs do not depend on file content, title, category or absolute root.
A changed file overwrites all contract fields at the same ID through the
existing official `merge_or_upload_documents` SDK operation. A moved file,
different relative path or changed scope/corpus produces a new ID.
There are **no chunks**, so shrinking a file cannot leave stale chunks.
Removed/renamed files leave old documents; deletion is a separate authorized
operation and is never inferred from a folder scan.

Each batch checks every key, success flag and 200/201 result and then reads
back every complete document. No failed/missing/duplicate result is considered
success. Writes are not atomic; failure reports `possible_partial_write` and
the number of readback-confirmed documents. Earlier batches may persist,
including after an unknown transport outcome. No automatic retry occurs.
Search readback can be eventually consistent; mismatch fails rather than
pretending confirmation. Review uncertain outcomes and reimport the same
stable scope/paths when safe. Concurrent imports of the same scope/path are
last-writer-wins, not version-checked transactions.
The reused lifecycle disables SDK retries/content logging, bounds the entire
live session to 120 seconds and closes clients/credentials on all exits.

## Optional graph UI content search

Once SDK acquisition is genuinely admitted and the index is populated,
an authorized operator can supply a separate graph UI configuration:

```json
{
  "content": {
    "index": "shared-documents-engineering",
    "key_field": "id",
    "title_field": "title",
    "content_field": "content"
  },
  "topic": null,
  "entity": null
}
```

This matches the existing content read path; omit `topic_field` because this
importer creates no membership links. See [graph explorer](graph-explorer.md)
for launch/configuration and its separately gated preview SDK.
**The UI does not apply tenant/owner/program filters**: only bind an index whose
entire corpus the operator is authorized to view. Filterable fields are not
row-level security; do not expose this CLI or privileged credentials to
untrusted users. A shared multi-tenant UI requires separate authenticated
consumption work. This import does not enable entity/topic graph retrieval,
graph extraction or source deployment. Coordinator retrieval is separately
wired and requires explicit read bindings, grants and SDK admission.

## Focused validation

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH PYTHONPATH=tests:. python -m unittest \
  tests.test_ingest_markdown tests.test_coordinator_reads \
  tests.test_project_config tests.test_configure_project \
  tests.test_package_policy tests.test_package_application -q
```

Fake-SDK tests prove serialization, gate ordering, result handling and cleanup
seams only; they are not authentic installed SDK or live Azure evidence.
OKF tests explicitly label mocked YAML output and node/event paths as seams.
General YAML (including duplicate keys, unsafe tags and cycles) remains blocked
by the real acquisition gate, not proven parsed or rejected by installed YAML.
