---
{"okf_version":"0.3","title":"Contoso engineering knowledge bundle","description":"Fictional enterprise engineering traceability, reliability and reviewed learning.","x-contoso-fictional":true,"generated":{"by":"agent:synthetic-corpus-author","at":"2026-11-29T22:27:37Z"}}
---
# Contoso engineering knowledge bundle

Entirely original **fictional** Contoso material, authored for retrieval and graph
testing. People, systems, outcomes, reviews and dates describe a synthetic scenario,
not actual customers or attestations. Snapshot: 2026-11-21. The 60 concept files use
OKF v0.3 frontmatter encoded as a JSON object between exact `---` lines. JSON is a
YAML 1.2 mapping subset; the stdlib producer check is **not** general YAML consumer
conformance. `x-contoso-fictional` marks every concept. Concept IDs are fictional
business identifiers, not importer hashes or permissions.

## Canonical facts and timeline

| Topic | Canonical fact |
|---|---|
| Accountability | Commerce Engineering: Mara Venn; Fulfillment Engineering: Ivo Selden; Delivery Enablement: Elin Rook |
| Contributors | Talia Fen owns commerce acceptance evidence; Oren Vale owns fulfillment operational evidence |
| Agent reporting | Ledger Scout → Mara; Peak Lens → Ivo; Release Scribe → Elin; agents propose and cite, humans approve |
| Dependencies | Clear Ledger depends on Elastic Promise reservation outcomes; both use Evidence Weave release evidence |
| Billing contract Q01 | Zero duplicate settlements across 120,000 replay attempts, including worker restart; a timeout is not proof of failure |
| Peak contract Q02 | East region, reservation workflow: 900 requests/second for 30 minutes, p95 ≤350 ms, errors ≤0.5%; failover evidence separately required |
| Evidence contract Q03 | 100% of release checklist entries have human-reviewed, matching environment evidence; 17/18 is not a pass |
| Expiry contract Q04 | Lease 300 seconds; five-second reconciliation grace; zero allocations after age 305 seconds |
| 2026-11-02 | C01 Retry Shortcut approved by Mara under incomplete restart coverage |
| 2026-11-03 09:00 UTC | L01 Shortcut Production deployed C01 |
| 2026-11-03 09:12–09:38 UTC | I01 Duplicate Settlement: 26 minutes; 18 duplicate settlements among 6,000 attempts; proven C01 restart defect; rollback mitigated |
| 2026-11-06 | X01 Retry Replay: C02 candidate, 120,000 attempts, zero duplicates; X05 rollback drill completed |
| 2026-11-07 / 11-08 | Mara approved C02 Durable Claim / L02 Claim Production deployed C02; 24-hour watch completed without duplicate alert |
| 2026-11-12 16:00–16:41 UTC | I02 Reservation Saturation: 41 minutes; 780 requests/second against measured 600 capacity, p95 2.4 seconds; no implicated change; shed load and redistribute workers |
| 2026-11-16 / 11-17 | Ivo approved C03 Admission Budget for staging only / L03 Budget Staging deployed C03 and C05; Elin approved C05 staging evidence manifest |
| 2026-11-18 | X02 Peak Load staging: 900 requests/second, 30 minutes, p95 320 ms, errors 0.2%; regional failover NOT exercised |
| 2026-11-19 | X04 Expiry Race: one late allocation in 40,000 cases on current staging baseline; C04 Expiry Fence proposed, no passing candidate run |
| 2026-11-20 | X03 Evidence Audit: 17/18 entries; missing regional failover evidence. Elin held L04 November Release; E03 records hold, not deployment |
| 2026-11-21 | Learning council promoted scoped billing/capacity lessons after human review; C06 Regional Warmup remains a proposal |
| Next step | Oren supplies witnessed East-to-West failover evidence; Ivo reviews; Elin reopens gate only after Q03 is complete. C04 remains outside L04 scope |

## Navigation: 60 concepts

| Kind | Concepts |
|---|---|
| Team | [Commerce Engineering](T01.md), [Fulfillment Engineering](T02.md), [Delivery Enablement](T03.md) |
| Person | [Mara Venn](P01.md), [Ivo Selden](P02.md), [Elin Rook](P03.md), [Talia Fen](P04.md), [Oren Vale](P05.md) |
| Agent | [Ledger Scout](A01.md), [Peak Lens](A02.md), [Release Scribe](A03.md) |
| Tools | [Replay Bench](U01.md), [Capacity Observatory](U02.md), [Evidence Ledger](U03.md) |
| Workflow | [Settlement Review](W01.md), [Peak Rehearsal](W02.md), [Release Gate](W03.md), [Lesson Promotion](W04.md) |
| Document | [Commerce Architecture](D01.md), [Reservation Architecture](D02.md), [Delivery Evidence Design](D03.md), [Retry Decision](D04.md), [Peak Readiness Matrix](D05.md), [Billing Incident Review](D06.md), [Capacity Incident Review](D07.md), [Learning Council Record](D08.md), [Held Release Review](D09.md), [Reconciliation Runbook](D10.md), [Contract Review Record](D11.md), [Regional Evidence Plan](D12.md) |
| Project | [Clear Ledger](J01.md), [Elastic Promise](J02.md), [Evidence Weave](J03.md) |
| Repository | [Commerce Repository](R01.md), [Reservation Repository](R02.md), [Delivery Repository](R03.md) |
| Requirements | [Billing Uniqueness](Q01.md), [Reservation Latency](Q02.md), [Evidence Completeness](Q03.md), [Reservation Expiry](Q04.md) |
| Change | [Retry Shortcut](C01.md), [Durable Claim](C02.md), [Admission Budget](C03.md), [Expiry Fence](C04.md), [Evidence Manifest](C05.md), [Regional Warmup](C06.md) |
| Tests | [Retry Replay](X01.md), [Peak Load](X02.md), [Evidence Audit](X03.md), [Expiry Race](X04.md), [Rollback Drill](X05.md) |
| Deployment | [Shortcut Production](L01.md), [Claim Production](L02.md), [Budget Staging](L03.md), [November Release](L04.md) |
| Event | [Billing Alert](E01.md), [Peak Alarm](E02.md), [Gate Hold](E03.md) |
| Incident | [Duplicate Settlement](I01.md), [Reservation Saturation](I02.md) |

## Retrieval and use

Useful questions: Who can reopen November Release, and what is missing? Which
requirement links Durable Claim to its restart test and production outcome? Why
was Reservation Saturation not attributed to a deployment? Which promoted lesson
should Peak Lens cite when proposing Regional Warmup? Which test passed in staging
without establishing regional resilience? What evidence prevents Expiry Fence
from being called approved?

Links express narrative relationships, not grants or automatic extracted graph
edges. There are no asserted ontology predicates; service architecture is modeled
as Document, and collaboration resources as Tools. Fictional review records are
story evidence, not `verified` metadata or genuine provenance. Agents retrieve
scoped lessons and draft options for humans, not publish autonomously. Operators
choose sharing scope; no tenant, global grant or private continuation field is
added to concept metadata.

## Gated import and validation

From repository root, the exact offline semantic preparation example is:

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH
python -m scripts.ingest_markdown data/contoso-okf --format okf \
  --index shared-documents-contoso --tenant synthetic-contoso \
  --owner contoso-review --program engineering --corpus contoso-engineering --dry-run
```

Those scope identifiers are examples, not authorization. Current result is
`okf_yaml_acquisition_unverified`: authentic YAML dependency acquisition verification
is unavailable. No semantic OKF import, upload, graph construction or package
admission occurred. Once prerequisites are admitted, the operator must approve
contents and select the real configured boundary. The importer retains its exact
eleven fields (`id`, `tenant`, `owner`, `program`, `corpus`, `source_path`,
`source_sha256`, `title`, `document_type`, `content`, `trust`), computes hashes
itself and labels content `untrusted-grounding`. `index.md` is reserved and excluded.
Never bypass the blocker by describing JSON parsing as runtime YAML admission.

Producer-only checks, requiring no external packages:

```sh
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH python scripts/validate_contoso_corpus.py
PATH=/opt/homebrew/opt/python@3.13/libexec/bin:$PATH python -m unittest tests.test_contoso_corpus
```

These inspect the actual authored files, not a promised inventory. Human
cross-check chains are Q01 → C01 → L01 → I01 → C02 → X01 → L02,
Q02 → I02 → C03 → X02 → L03 → L04, and Q03 → C05 → X03 → E03 → D09.
The separate Q04 → X04 → C04 branch remains unresolved by design, not secretly
included in the held release.

## Validated delivery snapshot

The producer validator passed on the actual 60 concepts: substantive body words
minimum **261**, median **280.5**, maximum **365**; at least **three meaningful
sections** per concept; at least **three other entity links** spanning at least
**two entity kinds**. The graph has **276 distinct directed concept links** and
all **60 concepts** belong to one weakly connected component. Unresolved link or
source targets: **zero**. No repeated substantive paragraphs were found.
The longest complete concept is **2,931 characters**, including concise
frontmatter, so every concept fits within the coordinator's 4,000-character
content excerpt. Search still indexes the complete source.

Exact distribution: Team 3; Person 5; Agent 3; Tools 3; Workflow 4; Document 12;
Project 3; Repository 3; Requirements 4; Change 6; Tests 5; Deployment 4;
Event 3; Incident 2. The reserved index is not a concept.

The two producer commands above returned `valid_producer_encoding` with no
errors and **9 passing unittest cases**, respectively. Mutations use in-memory
snapshots of actual artifacts, not duplicate bundles, and cover missing entities,
broken links, insufficient references, duplicate JSON keys, malformed types,
body depth, canonical names and source-footnote agreement.

Manual comparison of the actual chain records against the canonical table:

| Reviewed chain | Cross-check outcome |
|---|---|
| Q01 → C01 → L01 → I01 → C02 → X01 / X05 → L02 | Approval before bad rollout; 26-minute incident and 18 duplicates; rollback mitigation; later zero-duplicate replay, drill, approval and production watch agree |
| Q02 → I02 → C03 → X02 → L03 → L04 | 41-minute capacity incident has no implicated change; staging-only approval and ordinary-load pass do not establish failover or production release |
| Q03 → C05 → X03 → E03 → D09 → D12 | 17/18 remains a failed exact completeness threshold; actual hold concerns a planned release; Oren assembles, Ivo reviews, Elin reopens |
| Q04 → X04 → C04 | 300-second lease plus five-second grace; one late baseline allocation fails zero tolerance; proposed fence remains unapproved and outside L04 |

No contradictory dates, owners, statuses or measured thresholds were found in
those reviewed chains. Outstanding verification is intentional: regional
failover remains unrun, its detailed transition criteria need Ivo's pre-run
confirmation, and the proposed expiry fence has no passing candidate result.
These are scenario gaps, not parser conformance claims.

The exact semantic import example above was also exercised **only in dry-run**:
exit status 1 with
`{"status":"failed","reason":"okf_yaml_acquisition_unverified"}`.
This confirms the present operational blocker, not successful preparation or
upload. No packages, configuration, live services or sharing scopes were changed.
