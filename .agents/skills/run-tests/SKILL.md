---
name: run-tests
description: Run the full backend and frontend check suite (pytest, ruff, eslint, prettier, vitest) for Oikos. Use before considering a change done, since there's no CI yet — this is the manual substitute.
---

# Run Tests

Oikos has no CI/CD configured yet (tracked in `docs/TODO.md` under "Solo si el proyecto crece"). This skill is the manual pre-commit gate until that exists.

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

5. **Frontend unit tests** (vitest, only pure `lib/` functions — Fase 41):
   ```sh
   cd frontend && pnpm test
   ```

## Notes

- The frontend suite is vitest on pure `lib/` functions only (no component tests / React Testing Library, see `docs/TODO.md`); there is no `tsc` typecheck script — `pnpm build` typechecks, but don't invent a separate one.
- With Docker down the backend suite aborts with exit code 2 (it never falls back to SQLite silently) — report that, don't route around it.
- If `ruff format --check` or `pnpm format:check` fail, offer to run the writing variant (`ruff format .` / `pnpm format`) rather than hand-fixing formatting.
- A failing test is not automatically a regression to fix silently — report what failed and let the user decide, unless they've asked you to fix as you go.
