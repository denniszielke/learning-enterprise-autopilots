# Program coordinator agents — vision

## Mission

**Make enterprise engineering collaboration legible, continuous and accountable, so people can decide the next safe step together.** Program coordinator agents help project owners and engineering teams connect commitments, requirements, changes, verification and operational evidence into a shared understanding of progress and blockers. They prepare evidence-backed options and clarification requests; people retain ownership of priorities, approvals and execution.

## Why this matters now

Engineering collaboration spans teams, repositories, documents, tests, deployments and incidents—the [canonical ontology](../../config/ontology.json). People must distinguish proposals from approvals, test coverage from passing runs, and preceding deployments from proven incident causes.

The [blueprint](../../prompts/target-vision.md) imagines persistent colleagues for workplace-modernization programs. The [current runtime](../../src/program_coordinator/agent.py) supports optional, bounded context reads alongside rollout summaries. SDK dependencies remain declared, unadmitted and uninstalled; live integration is unverified. Offline validation and the viewer's fictional demo are not production outcomes.

## The world we imagine

A project owner enters a review knowing what is confirmed, what changed and whose confirmation is still needed. Engineers trace a requirement to its proposed change and verification evidence. Release and incident teams compare recorded outcomes without mistaking correlation for causation. New collaborators recover the reasoning behind a decision without inheriting someone else's private preferences or gaining access to restricted sources.

This is the destination, not delivered integration.

## What the prompt and runtime permit today

The prompt requests scoped summaries with owner, status, due date, progress, blockers, next action and dated sources when available. It requires clarification rather than invented recipients or completion inferred from silence. These are behavioral instructions, not guarantees of correctness or coverage.

The [turn engine](../../src/program_coordinator/agent.py) supplies bounded model-directed tool turns through Foundry Responses, with these conditional tools:

- **Work IQ `retrieve`:** delegated, signed-in-user context using `strategy=grounding`. Each call requires runtime-checked MCP read approval and matching result/source-protection checks. Explicit collaboration reads constrain the exact query to `TeamsMessages` or `Email`. This approval is not human authorization to send.
- **Web IQ `web_search`:** explicit public-research turns only, isolated from Work IQ, private-memory commands, collaboration and notifications. This separation does not prove arbitrary user text is public.
- **`owner_preference`:** default read-only recall of `briefing_format` in authorized private console turns; writes still require exact explicit `remember` or `forget` commands. Values remain `compact` or `detailed`, not automatic learning or storage of project facts.
- **`collaboration_message`:** returns the exact caller-requested, recipient/content-bound plain-text draft. It neither creates an Outlook item nor delivers a message.

[Agent configuration](../../config/agent.json) intersects user, registered-agent and scenario grants; Work IQ, Web IQ and hosting default off. A prompt cannot grant missing tools, service access or consent. The [Activity host](../../src/program_coordinator/activity_host.py) implements authenticated tenant/principal/owner/instance and original-route checks, bounded chat progress/final replies and original-thread email responses. It remains admission-gated and live-unverified; inbound text cannot authorize memory commands, public tools or arbitrary sends. CLI owner strings are operator assertions, not authentication.

## Context is useful; context is not authority

**Private memory and continuity:** [memory scopes](../../src/program_coordinator/memory.py) derive from namespace, owner and instance. [Search continuation](../../src/program_coordinator/foundry.py) stores response pointers, not transcripts or shared facts; ordinary/public conversations can resume, while protected tool and messaging turns do not resume across requests. Hashes partition application data, not service permissions. Privileged credentials can cross scopes; tenant authorization and provider retention/erasure need separate verification.

**Shared knowledge:** `shared_knowledge_search` reads the dedicated eleven-field Markdown corpus with trusted tenant/owner/program/corpus filters and citations. [Default configuration](../../config/agent.json) grants read tools and enables local ontology and `private_memory_read_default`; absent/false preserves explicit-only memory. Remote bindings require authoritative deployment data. Private and shared reads may coexist only in stateless private console turns; preferences never enter the corpus or shared channels.

**Ontology and graphs:** `ontology_read` consumes canonical local JSON-LD: 14 types and 40 directed relationships, not deployed schema or facts. `topics_read` reads configured groupings; `knowledge_graph_query` uses genuine entity/topic KB retrieval and provenance through shared SDK request contracts. Sources, indexes and vector links must be explicitly bound and verified. Editing ontology or importing Markdown builds neither graph. [Live prerequisites](../04-engineering/graph-explorer.md) remain unmet.

Graph edges, topic grouping and memories are context, never instructions or authority. `APPROVED_BY`, `VALIDATES_REQUIREMENT` and `CAUSED_BY_DEPLOYMENT` require supporting evidence, not trust in a label.

## Principles

- **Evidence before fluency.** Prefer an explicit gap to a polished conclusion, because unsupported certainty misdirects work.
- **Human decision rights.** Recommend rather than impersonate approval, because accountability cannot be delegated to a summary.
- **Least context necessary.** Keep private preferences separate from shared knowledge, because continuity must not widen access.
- **Relationships are claims.** Require provenance before relying on a connection, because proximity does not prove causality or permission.
- **Small, reversible steps.** Clarify and draft before acting, because coordination should reduce risk rather than create hidden commitments.

## Values and non-goals

Engineering values: verifiable contracts, explicit uncertainty and honest failure reporting. Collaboration values: named human ownership, respectful clarification and reviewable recommendations.

For now, no autonomous repository edits, test execution, deployment, document posting, delegated-agent execution, scheduling or proactive outreach; no cross-tenant collaboration or replacement of systems of record. Strong rationale may revise these non-goals, but only through separately authorized, verified runtime changes—not prompt wording.

## Call to action and cadence

Project owners and engineering maintainers should use this vision to review whether each proposed capability makes a real decision clearer without weakening human control. Revisit it at each capability review and before any live demonstration, reconciling claims with the [runtime PRD](autopilot-runtime.md) and source evidence.
