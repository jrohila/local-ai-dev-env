---
name: planning-with-files
description: Maintain a compact disk-backed plan in .planning/task_plan.md for multi-step tasks (3+ steps) to prevent context rot across auto-condense and small context windows.
---

# Planning with Files (Compact Edition)

Use `.planning/task_plan.md` as your external working memory on disk. This prevents goal drift and lost discoveries when Cline's context window (`32k`–`56k`) fills or auto-condenses.

## When to Use / Skip
- **Use** for multi-step tasks (≥3 steps): multi-file edits, new features, refactors, debugging, or build/test loops.
- **Skip** for single-file tweaks or simple Q&A.

## Setup (Before Editing Code)
1. Create `.planning/task_plan.md` using the template below.
2. If `.git` exists and `.planning/` is not ignored, append `.planning/` to `.git/info/exclude` so planning state never pollutes commits.

## Template (Keep Under 80 Lines Total)
```markdown
# Task Plan

## Goal
<1-2 sentence objective and done criteria>

## Phases
- [ ] 1. <Understand / inspect target files>
- [ ] 2. <Implement core change>
- [ ] 3. <Verify with build/tests>

## Findings
- <path/to/file>: <key symbol, constraint, or API fact>

## Errors
- <Attempt 1: what failed -> why / next change>
```

## Core Rules
1. **Plan First**: Write `.planning/task_plan.md` before modifying any project files.
2. **2-Action Rule**: After every 2 read/search/browse calls, record key file paths, symbols, and constraints in `## Findings`. Prune stale bullets to stay under 80 lines.
3. **Re-read After Condense**: Whenever context compacts (auto-condense) or before starting a new phase, re-read `.planning/task_plan.md` to restore your goal and remaining phases.
4. **3-Strike Error Protocol**: Log each failed build, test, or edit in `## Errors` so you never repeat the same fix. After 3 failures on the same issue, stop, re-read `.planning/task_plan.md`, and try a fundamentally different approach or ask the user.
5. **Completion Gate**: Before finishing, verify every item in `## Phases` is `[x]` and relevant tests/builds have passed.
