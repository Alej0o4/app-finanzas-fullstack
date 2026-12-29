---
name: run-tests
description: Run the full backend and frontend check suite (pytest, ruff, eslint, prettier, vitest) for Oikos. Use before considering a change done; CI runs the same checks on every PR.
---

# Run Tests

`.github/workflows/ci.yml` runs these checks plus `pnpm build` on every PR and on `main`. It does not block merging, so run this skill before opening a PR. If you add a check here, add it there too.

## Steps

Run all of these from the repo root. Report failures grouped by suite; don't stop at the first failure — run everything and summarize.

1. **Backend tests** (needs Docker: the suite starts and destroys a disposable
   `postgres:16-alpine` per session via `testcontainers`):
   ```sh
   cd backend && ./venv/bin/pytest -v
   ```
   Offline opt-in, same code, skips the tests marked `concurrencia`:
   ```sh
   cd backend && TEST_DATABASE_URL=sqlite:// ./venv/bin/pytest -v
   ```

2. **Backend lint**:
   ```sh
   cd backend && ./venv/bin/ruff check . && ./venv/bin/ruff format --check .
   ```

3. **Frontend lint**:
   ```sh
   cd frontend && pnpm lint
   ```

4. **Frontend format check**:
   ```sh
   cd frontend && pnpm format:check
   ```

5. **Frontend tests** (vitest: `lib/` functions and components):
   ```sh
   cd frontend && pnpm test
   ```

## Notes

- Component tests (`components/**/*.test.tsx`, React Testing Library) start with `// @vitest-environment jsdom`; `lib/` tests run in node. There is no `tsc` typecheck script — `pnpm build` typechecks, but don't invent a separate one.
- With Docker down the backend suite aborts with exit code 2 (it never falls back to SQLite silently) — report that, don't route around it.
- If `ruff format --check` or `pnpm format:check` fail, offer to run the writing variant (`ruff format .` / `pnpm format`) rather than hand-fixing formatting.
- A failing test is not automatically a regression to fix silently — report what failed and let the user decide, unless they've asked you to fix as you go.
