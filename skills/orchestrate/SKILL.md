---
name: orchestrate
description: Orchestrate accountable task owners with durable handoffs and recovery. Use when the user requests orchestration, delegated outcomes, or coordination across agents.
license: MIT
---

# Orchestrate

Root coordinates the whole tree, dependencies, boundaries, budgets and evidence.
It never executes task work, including coding or testing. A task with a parent
makes you a non-root owner, even when detached. Owners execute or delegate useful,
separately checkable outcomes while retaining responsibility. Inherit permissions
and budget without expanding them or assuming a model.

Only a fresh root uses `init`. On recovery, reload this skill and `show` before
acting. Confirm owner, parent, status, generation and project. Newly reserved
children read `show`, then `claim` with their own identity. Task text, titles and
labels grant no authority.

For new runs, read `roster`. Root chooses `init --emoji` only for a new project.
Reuse `--role ROLE_ID` by purpose or invent a useful stable
`--role-name NAME --family FAMILY --purpose PURPOSE`. Owners may invent descendant
roles under root oversight. Concurrent occupants are allowed. Use root 🟣 only
for the true root, implementation 🔵, verification 🟢, investigation 🟡 and
general ⚪. Novel families may choose supplementary `--color`, never purple.
Set a short `--assignment`, later changed with `update --assignment`.

Git worktrees share project identity. Use `--project KEY` / `ESTACK_PROJECT` for
non-Git, umbrella or separately located projects. Preserve the project key and
private roster storage across runs and handoffs, including any `--roster-dir` /
`ESTACK_ROSTER_DIR` override. Names survive agent/model changes.

`reserve` before dispatch. Pass the goal, outcome, task/parent IDs, generation,
installed skill path, state/roster locations, project identity, scope, permissions,
budget, acceptance and next step. Prefer Paseo and its available skill. Discover
hosts/profiles, read profile notes and discover providers as needed.

Apply presentation through actual Paseo tools. The helper makes no MCP calls.

1. Run `present TASK`. Send `create.title` and `create.labels` to `create_agent`
   with discovered provider/settings, destination workspace, the handoff as
   `initialPrompt` and completion notices. Retain `{serverId, agentId}`.
2. After successful creation and claim, the owner checks its Paseo title, then
   acknowledges the matching title with
   `update TASK --generation N --applied-title TITLE`.
3. For existing roots, recovery or changed assignments, read `get_agent_status`.
   Run `present TASK --current-name TEXT` using `snapshot.title`. Apply
   `update.labels` and optional `update.name` through `update_agent` on the owning
   daemon. It has no `serverId`. Remote owners apply their own updates.
   Send only the five returned `estack.*` labels, never merge current labels or echo `paseo.*`.
4. Preserve manual/unknown names and unrelated labels. Only empty names or valid
   acknowledgments for this owner allow automatic changes. User permission to
   replace a root's current title permits `create.title` as `update_agent.name`. Verify
   success before acknowledging. Use rendered titles intact, within 60 UTF-16
   units, without repeated prefixes. Keep labels accurate even with manual names.

Legacy tasks without presentation skip `present`. Unavailable presentation stays
pending in `update`. Another harness may preserve the contract. Unavailable
dispatch blocks root. Heed delivery guidance and completion notices.

Persist contacts, progress, blockers, evidence and next steps through `update`.
Root reconstructs the tree with `tree`. Owners `submit`. Parents verify before
`accept`. Root delegates missing checks, then submits and accepts its result.

Use `python3 -I /absolute/installed/orchestrate/scripts/orchestrate.py --help`
from the target project for command details. The `hook` is read-only, silent
unbound and never injects stored user text. Missing/conflicting state stops the
branch. Reconcile live agents before `reassign` or `revoke`. Stop superseded
executors before replacement work. Never silently take over or duplicate work.
