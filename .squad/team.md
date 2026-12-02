# Squad Team

> learning-enterprise-autopilots

## Coordinator

| Name | Role | Notes |
|------|------|-------|
| Squad | Coordinator | Routes work, enforces handoffs and reviewer gates. |

## Members

| Name | Role | Charter | Status |
|------|------|---------|--------|
| Lead | Architecture Lead | `.squad/agents/lead/charter.md` | Active |
| Agents | Agent Developer | `.squad/agents/agents/charter.md` | Active |
| Frontend | Frontend Engineer | `.squad/agents/frontend/charter.md` | Active |
| Infra | Bicep Automation Engineer | `.squad/agents/infra/charter.md` | Active |
| Tester | Quality Engineer | `.squad/agents/tester/charter.md` | Active |

## Built-in Support Agents

| Name | Role | Charter | Status |
|------|------|---------|--------|
| Scribe | Decision Merger | `.squad/agents/scribe/charter.md` | Available for durable decisions and shared context |
| Ralph | Work Monitor | `.squad/agents/ralph/charter.md` | Available on request |
| Rai | RAI Reviewer | `.squad/agents/rai/charter.md` | Required built-in; no routine assignments |
| Fact Checker | Devil's Advocate & Verification Agent | `.squad/agents/fact-checker/charter.md` | Available for bounded verification and challenges |

Built-in support identities are separate from the descriptive specialist casting
registry, following the installed Squad format. Rai remains canonical; required
safety checks are not disabled. Support availability does not start background work.

## Coding Agent

<!-- copilot-auto-assign: false -->

| Name | Role | Charter | Status |
|------|------|---------|--------|
| @copilot | Coding Agent | — | 🤖 Coding Agent |

### Capabilities

**🟢 Good fit — auto-route when enabled:**
- Bug fixes with clear reproduction steps
- Test coverage (adding missing tests, fixing flaky tests)
- Lint/format fixes and code style cleanup
- Dependency updates and version bumps
- Small isolated features with clear specs
- Boilerplate/scaffolding generation
- Documentation fixes and README updates

**🟡 Needs review — route to @copilot but flag for squad member PR review:**
- Medium features with clear specs and acceptance criteria
- Refactoring with existing test coverage
- API endpoint additions following established patterns
- Migration scripts with well-defined schemas

**🔴 Not suitable — route to squad member instead:**
- Architecture decisions and system design
- Multi-system integration requiring coordination
- Ambiguous requirements needing clarification
- Security-critical changes (auth, encryption, access control)
- Performance-critical paths requiring benchmarking
- Changes requiring cross-team discussion

## Project Context

- **Project:** learning-enterprise-autopilots
- **Created:** 2026-11-25
- **Intended stack:** Python agents and deployment scripts, Bicep infrastructure,
  Node.js AG-UI frontend.
- **Current scope:** Team configuration, approved feed settings, and written
  package rules only. No application, dependency manifests, package-age checker,
  constraints, tests, or PRD exist yet.
- **Package policy:** See [contributor instructions](../.github/copilot-instructions.md)
  and [package setup](../PACKAGE_SETUP.md). The publication cutoff is not
  programmatically enforced by this configuration.
