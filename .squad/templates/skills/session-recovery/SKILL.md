---
name: "session-recovery"
description: "Find and resume interrupted Copilot sessions using host session history and checkpoints"
domain: "workflow-recovery"
confidence: "high"
source: "earned"
tools:
  - name: "list_sessions"
    description: "List available host-managed sessions"
    when: "When the current host exposes session discovery"
  - name: "get_session_context"
    description: "Read a selected session's recovery context"
    when: "Before resuming an interrupted session"
---

## Context

Squad sessions can be interrupted by terminal crashes, network drops, machine
restarts, or accidental window closes. Work may remain uncommitted or an issue
may still be marked in progress.

Recovery uses host-managed session history and checkpoints, not application
persistence. Application data remains in Azure AI Search; private memory uses
Foundry Memory Preview.

## Recovery Workflow

1. Check which session discovery and context tools the current host provides.
   Use their advertised schemas; do not assume tools exist on every surface.
2. Find recent sessions for the repository, branch, or topic. Exclude automated
   monitors and completed sessions unless their context is needed.
3. Read the selected session's latest checkpoint, user request, changed-file
   summary, and linked issues or pull requests before continuing.
4. Inspect the working tree without discarding uncommitted changes. Compare
   linked issue status with the recovered work; an in-progress label does not
   prove an agent is still active.
5. Resume with the host's session controls. On Copilot CLI, use the full session
   identifier:

   ```sh
   copilot --resume SESSION_ID
   ```

6. If host history tools are unavailable, use the visible session list and
   explicitly identified checkpoint or handoff files. Do not inspect credential
   files, environment secrets, or unrelated sessions as a workaround.

## Anti-Patterns

- Guessing or partially matching a session identifier.
- Resuming completed work without checking whether any task remains.
- Ignoring checkpoints or existing uncommitted changes.
- Treating developer recovery files as application data storage.
