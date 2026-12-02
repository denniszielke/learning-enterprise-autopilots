# Work Routing

How to decide who handles what.

## Routing Table

| Work Type | Route To | Examples |
|-----------|----------|----------|
| Architecture and scope | Lead | Technical decisions, interfaces, implementation boundaries |
| Agents, memory and protocols | Agents | Agent behavior, memory lifecycle, protocol contracts |
| Node.js AG-UI frontend | Frontend | Web UI, event rendering, client integration |
| Bicep and Python automation | Infra | Infrastructure, deployment scripts, approved feed settings |
| Package-policy configuration | Infra | Repository package settings and written policy alignment |
| Quality and package validation | Tester | Regression checks; eventual fail-closed publication validation |
| Durable decisions and shared context | Scribe | Accepted decisions, material cross-agent context |
| Work monitoring | Ralph | Requested queue status and stalled-work checks |
| Verification and challenges | Fact Checker | Bounded source verification and counter-hypotheses |

## Issue Routing

| Label | Action | Who |
|-------|--------|-----|
| `squad` | Triage: analyze issue, assign `squad:{member}` label | Lead |
| `squad:{name}` | Pick up issue and complete the work | Named member |

### How Issue Assignment Works

1. When issue work is explicitly authorized, Lead triages the `squad` inbox to
   one accountable owner using a `squad:{member}` label.
2. A member label identifies ownership; it does not authorize an autonomous
   worker, monitor, or auto-assignment in this configuration.
3. Ownership changes go through Lead so a task retains one accountable owner.
4. No issues or PRs are created as part of team setup.

## Rules

1. Assign one accountable owner whose domain is the primary concern. Lead
   resolves ambiguity and scope changes.
2. Work directly when possible. Add collaboration only for an actual blocker,
   explicit review need, or separately bounded deliverable; use the minimum
   necessary agents. Do not launch anticipatory or speculative work.
3. A "Team" request does not imply fan-out. Identify the owner and bounded
   deliverables before involving anyone else.
4. Scribe records accepted, durable decisions and material shared context when
   needed. No mandatory per-task logging or background Scribe runs.
5. Ralph monitors only when requested; setup does not start a work loop.
6. Fact Checker verifies specific claims or challenges a specific decision when
   needed, not as an automatic advisory panel.
7. Rai keeps its required built-in charter and safety responsibilities but receives
   no routine assignments. Required safety gates remain applicable.
8. Keep @copilot and its existing capability profile; auto-assignment stays false.
9. Feed configuration belongs to Infra. Tester owns eventual fail-closed package
   validation, with Infra collaborating only on concrete configuration needs.
   Neither builds a checker, constraints, tests, or PRD during this setup task.
