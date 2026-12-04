---
name: debug
description: Structured root-cause debugging (/debug) using reproduce, isolate, hypothesize, minimal fix, and a 3-strike guard.
---

# Structured Debug (Root-Cause First)

Diagnose and fix the issue systematically without blind trial-and-error edits.

## Steps
1. **Reproduce**: Run the exact failing command or test first and capture the key error line(s).
2. **Isolate**: Read only the relevant stack-trace files/lines and recent `git diff`. Do not load unrelated files.
3. **Hypothesize**: State the root cause in 1–2 sentences before editing code.
4. **Minimal Fix**: Apply the smallest targeted change to fix the root cause.
5. **Verify**: Re-run the failing test/build (plus related tests) to confirm it passes cleanly.

## 3-Strike Guard
- Track failed attempts in `.planning/task_plan.md` under `## Errors` (or in your notes).
- Never repeat the same fix. After **3 failed attempts**, stop editing, summarize what you observed, and ask the user for guidance.
