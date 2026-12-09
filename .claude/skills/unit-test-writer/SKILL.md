---
name: unit-test-writer
description: Generate comprehensive unit tests for functions, classes, or modules using the project's existing test framework. Use when the user asks to write unit tests, add test coverage, create test cases, or test edge cases for specific files or recent code changes.
---

# Unit Test Writer

A structured workflow for writing reliable, isolated, and maintainable unit tests that match the repository's existing testing conventions.

## When to Use

- The user asks to write unit tests or increase test coverage for a file, function, or class.
- After implementing a new feature or bug fix to verify behavior and prevent regressions.
- When testing edge cases, error handling, or boundary conditions.

## Steps

1. **Detect Test Setup:** Inspect `package.json`, `pyproject.toml`, `go.mod`, or existing `*.test.*` / `*_test.*` files to identify the active test framework (e.g., Jest, Vitest, Pytest, Go testing), assertion style, and directory structure.
2. **Analyze Target Code:** Read the target implementation to map out core logic, input parameters, return values, external dependencies to mock, and potential failure paths.
3. **Design Test Cases:** Plan scenarios covering:
   - **Happy path:** Standard expected inputs and valid outputs.
   - **Edge cases:** Empty inputs, null/undefined values, zero/negative numbers, and boundary limits.
   - **Error paths:** Thrown exceptions, rejected promises, and invalid configurations.
4. **Write Isolated Tests:** Implement tests following the **Arrange-Act-Assert (AAA)** pattern. Mock external APIs, databases, and file system calls so tests run fast and deterministically.
5. **Run and Verify:** Execute the test runner command via terminal to confirm all newly written tests pass and no existing tests break. Fix any failing assertions or mock setups before finishing.

## Gotchas

- **Test behavior, not implementation details:** Assert on public outputs and side effects rather than private methods or internal state so tests do not break during refactoring.
- **Avoid shared mutable state:** Reset mocks and re-initialize test fixtures in `beforeEach` / `setUp` hooks so test order never affects results.
- **Match project conventions:** Follow the exact file naming convention (e.g., `foo.spec.ts` vs `foo.test.ts`) and directory layout (`__tests__/` vs co-located files) already used in the repository.
