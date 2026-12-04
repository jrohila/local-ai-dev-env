---
name: handoff
description: Condense current session state and next step into .planning/task_plan.md (/handoff) for a clean fresh-chat restart.
---

# Session Handoff (Clean Context Reset)

Distill the current session into `.planning/task_plan.md` so the user can start a fresh Cline task with zero context rot.

## Steps
1. Check `git status --short` and any existing `.planning/task_plan.md`.
2. Write or update `.planning/task_plan.md` (strictly under 80 lines; ensure `.planning/` is in `.git/info/exclude` if `.git` exists):
   - `## Goal`: Original objective and done criteria.
   - `## Phases`: Mark completed steps `[x]` and remaining steps `[ ]`.
   - `## Findings`: Essential file paths, symbols, commands, and decisions discovered so far.
   - `## Errors`: Any failed approaches to avoid repeating.
   - `## Next Step`: Exact first action the fresh session should take.
3. Tell the user `.planning/task_plan.md` is ready and they can start a new Cline task with:
   `Read .planning/task_plan.md and continue from ## Next Step.`
