---
name: spec-plan
description: Turn a feature request into a concise spec and .planning/task_plan.md checklist (/spec-plan), pausing for user approval before editing code.
---

# Spec & Plan (Approve Before Coding)

Turn the user's request into a concise specification and disk-backed plan before editing any code.

## Steps
1. **Inspect Scope**: Search/read only the relevant files to identify affected modules, constraints, and existing patterns.
2. **Clarify Ambiguities**: If requirements or edge cases are unclear, ask up to 3 focused questions with recommended defaults.
3. **Write `.planning/task_plan.md`** (under 80 lines; add `.planning/` to `.git/info/exclude` if `.git` exists):
   - `## Goal`: Objective + testable acceptance criteria.
   - `## Phases`: Ordered `- [ ]` steps (3–7 items).
   - `## Findings`: Key file paths, symbols, and constraints.
   - `## Errors`: Empty section for execution tracking.
4. **Pause for Approval**: Present a brief summary of the spec and phases, and wait for user approval before modifying project files.
