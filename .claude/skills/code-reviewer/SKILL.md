---
name: code-reviewer
description: Review code changes, staged git diffs, or specific files for bugs, security vulnerabilities, and performance bottlenecks. Use when the user asks to review code, check a PR, audit security, or inspect changes before committing.
---

# Code Reviewer

A structured workflow for auditing code quality, security risks, and maintainability before committing or merging changes.

## When to Use

- The user asks to review a file, function, or staged git changes (`git diff`).
- The user wants a security or performance check on existing code.
- Before creating a commit or pull request to catch regressions early.

## Steps

1. **Gather Context:** Inspect the target files or run `git diff` / `git status` to see what changed and understand the surrounding architecture.
2. **Audit Critical Issues First:** Check for security flaws (hardcoded secrets, SQL injection, XSS, missing auth checks), race conditions, and unhandled exceptions.
3. **Evaluate Logic & Performance:** Look for edge cases, N+1 queries, memory leaks, or unnecessary re-renders.
4. **Check Readability & Standards:** Verify naming clarity, DRY principles, and alignment with the project's existing style.
5. **Report Findings:** Present feedback grouped by severity (`Critical`, `Warning`, `Suggestion`) with exact file paths, line numbers, and concrete code fixes.

## Gotchas

- **Do not nitpick formatting:** If the project uses a linter or formatter (like Prettier or ESLint), skip style comments that automated tools already handle.
- **Provide actionable fixes:** Never just point out a flaw—always include a brief code snippet showing how to resolve it.
- **Acknowledge clean code:** If no major issues are found, state that clearly and summarize what was verified rather than inventing minor complaints.
