---
name: review
description: Context-light diff code review (/review) inspecting git status and git diff for bugs, edge cases, security issues, and missing tests.
---

# Diff Code Review (Context-Light)

Review uncommitted or branch changes for correctness, edge cases, and tests without loading unrelated files. **Do not edit files unless the user asks.**

## Steps
1. Run `git status --short` and `git diff` (or `git diff HEAD` if staged/unstaged mix).
2. Read surrounding lines only where diff context is insufficient.
3. Check for:
   - Logic bugs, off-by-one errors, null/empty-input edge cases, and error handling gaps.
   - Duplicated logic or deviations from existing repo patterns.
   - Security issues (hardcoded secrets, injection, unsafe paths).
   - Missing or broken tests for the changed behavior.
4. Report findings grouped by severity (**Critical**, **Warning**, **Note**) with exact `file:line` references and concise fix suggestions. If clean, state that explicitly.
