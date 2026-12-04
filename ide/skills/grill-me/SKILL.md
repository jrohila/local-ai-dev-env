---
name: grill-me
description: Run a structured pre-code design interview (/grill-me), asking one question at a time with a recommended answer until design decisions are resolved.
---

# Grill Me (Pre-Code Design Interview)

Interview the user thoroughly until you share an unambiguous design. **Do not edit any project files during this skill.**

## Rules
1. **Check the codebase first**: If a question can be answered by reading existing files or `git status`, inspect them instead of asking.
2. **One question at a time**: Walk the decision tree branch by branch, resolving dependencies in order. Never dump a list of 5+ questions at once.
3. **Always recommend an answer**: Provide your recommended choice first (marked `(Recommended)`) with a 1-sentence reason.
4. **Stay concise**: Keep questions and context snippets short to preserve context budget.

## Completion
Once all design branches are resolved:
1. Summarize the agreed decisions in 5–10 bullet points.
2. Ask if the user wants you to write the plan to `.planning/task_plan.md` and start implementing.
