<!-- squad:copilot-instructions:start -->
# Copilot Coding Agent — Squad Instructions

You are working on a project that uses **Squad**, an AI team framework. When picking up issues autonomously, follow these guidelines.

## Coordinator Canary Check

**IMPORTANT — run this check on EVERY session start, before doing any work:**

Inspect your `agent_instructions` for the coordinator canaries. This is a **two-state payload-integrity check within a known Squad coordinator session**; it verifies whether the coordinator payload loaded fully or was visibly truncated. It is **not** proof that an agent with no canaries is safely non-Squad — wholly absent payloads and proven non-Squad agents require a host-level identity beacon before custom-agent instruction ingestion.

1. If the HEAD canary `SQUAD_COORDINATOR_CANARY_HEAD_b7d2` is **absent**, the Squad coordinator payload is not observable from inside this prompt. Treat non-Squad discrimination as an **OPEN host-level concern**; do not claim this check proved the current agent is non-Squad.
2. If the HEAD canary `SQUAD_COORDINATOR_CANARY_HEAD_b7d2` is **present** and the EOF canary `SQUAD_COORDINATOR_CANARY_a8f3` is **present**, the coordinator prompt loaded fully. Proceed with normal Squad behavior.
3. If the HEAD canary `SQUAD_COORDINATOR_CANARY_HEAD_b7d2` is **present** but the EOF canary `SQUAD_COORDINATOR_CANARY_a8f3` is **absent**, the coordinator prompt loaded but was **truncated** before the end.

**When the coordinator prompt is truncated, you MUST:**
1. **STOP** — do not proceed with standard Squad behavior.
2. **WARN the user** with this exact message:
   ```
   ⚠️ Squad coordinator (squad.agent.md) loaded but appears to be truncated before the EOF canary. Do NOT proceed with standard Squad behavior — Squad's safety rails are incomplete. Please restart your session.
   ```
3. Do not continue with normal Squad routing, spawning, PR, or branch-protection behavior after emitting the warning.

## Team Context

Before starting work on any issue:

1. Read `.squad/team.md` for the team roster, member roles, and your capability profile.
2. Read `.squad/routing.md` for work routing rules.
3. If the issue has a `squad:{member}` label, read that member's charter at `.squad/agents/{member}/charter.md` to understand their domain expertise and coding style — work in their voice.

## Capability Self-Check

Before starting work, check your capability profile in `.squad/team.md` under the **Coding Agent → Capabilities** section.

- **🟢 Good fit** — proceed autonomously.
- **🟡 Needs review** — proceed, but note in the PR description that a squad member should review.
- **🔴 Not suitable** — do NOT start work. Instead, comment on the issue:
  ```
  🤖 This issue doesn't match my capability profile (reason: {why}). Suggesting reassignment to a squad member.
  ```

## Branch Naming

Use the squad branch convention:
```
squad/{issue-number}-{kebab-case-slug}
```
Example: `squad/42-fix-login-validation`

## PR Guidelines

When opening a PR:
- Reference the issue: `Closes #{issue-number}`
- If the issue had a `squad:{member}` label, mention the member: `Working as {member} ({role})`
- If this is a 🟡 needs-review task, add to the PR description: `⚠️ This task was flagged as "needs review" — please have a squad member review before merging.`
- Follow any project conventions in `.squad/decisions.md`

## Decisions

If you make a decision that affects other team members, write it to:
```
.squad/decisions/inbox/copilot-{brief-slug}.md
```
The Scribe will merge it into the shared decisions file.
<!-- squad:copilot-instructions:end -->

## Repository Package Policy

- Python packages must come exclusively from
  `https://packagefeedproxy.microsoft.io/pypi/simple`; npm packages exclusively
  from `https://packagefeedproxy.microsoft.io/npm/`. These Microsoft-owned feeds
  may proxy third-party packages: ownership of the feed does not imply
  Microsoft authorship of every package.
- `PYPI_INDEX_URL` and `NPM_INDEX_URL` are project variables, not native package
  manager settings. Map them to `PIP_INDEX_URL` and `npm_config_registry`,
  respectively, using [package setup](../PACKAGE_SETUP.md). Select the repository
  `pip.conf` with `PIP_CONFIG_FILE`; npm uses the repository `.npmrc`.
  Reject values or overrides pointing anywhere else, including scoped npm
  registries and unapproved URLs already recorded in dependency lockfiles.
- No public or alternate feeds, extra-index fallback, direct URL dependencies,
  git dependencies, archive dependencies, local/vendored external-package
  bypasses or unapproved artifact redirects. Both metadata and artifacts must
  be retrieved only through the exact approved feeds. If unavailable, stop;
  never retry via another source or trust a cache without approved provenance.
- Direct public hosts/endpoints are blocked, including `pypi.org/simple`,
  `files.pythonhosted.org`, `api.nuget.org` and `nuget.org/api/v2`.
- Accept only versions published on or before **November 18, 2026 UTC**, including
  that entire UTC day. Disallow publication timestamps
  **>= `2026-11-19T00:00:00Z`**. Fail closed on missing, unverifiable or ambiguous
  publication evidence and on yanked releases. Apply this to every selected
  direct and transitive version and artifact; never substitute install time
  for publication time.
- Use exactly one repository `.venv`, plain `python` commands and
  `python -m pip`. Never use `python3`, extra virtual environments or bare `pip`.
- Future implementation and its PRD must preserve reconciliation of the offline
  checker, constraints, documentation and tests to this November 18 cutoff,
  including the exact UTC boundary, missing/ambiguous evidence and strict
  yanked-release/artifact failure cases. Production package admission requires
  trustworthy approved-feed-only metadata and artifact acquisition verification
  for all direct/transitive selections and every redirect hop.
- **Present limitation:** Offline checks are standard-library-only, but production
  SDK dependencies are now explicitly declared, not selected/admitted/installed.
  Comment-only constraints and the offline validator distinguish declarations
  from graph resolution/authentic acquisition. Valid declarations return
  `dependencies_declared_acquisition_unverified`; untrusted evidence consistency
  is not actual provenance. Authentic acquisition verification is unavailable,
  not a rule that every genuine future graph is permanently forbidden.
  The checker never approves acquisition/install. There is no pip
  interception or trustworthy acquisition verifier. Feed configuration does
  **not** enforce publication age, yanked handling or all bypass prohibitions.
  Do not claim it does, trust JSON `trusted=true`, or install unvalidated packages.
  See [the bounded checker contract](../docs/04-engineering/package-policy.md).

## Bounded Team Routing

Use `.squad/routing.md`: one accountable owner, bounded collaboration only for
actual dependencies, no anticipatory agents and no mandatory per-task logging.
Keep @copilot with auto-assignment disabled. Rai remains a required canonical
built-in with no routine work assignments; required safety checks remain enabled.
