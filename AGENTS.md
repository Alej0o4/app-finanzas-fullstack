# AGENTS.md — Oikos

App web de finanzas personales multi-moneda: FastAPI + PostgreSQL en `backend/`, Next.js en
`frontend/`. La usa una sola persona, su dueño y desarrollador. Por eso la prioridad son las
features de registro, análisis y planeación; no propongas trabajo nuevo de seguridad, auth o escala
salvo que algo esté roto o el dueño lo pida.

Este archivo es la fuente única de instrucciones para Claude Code, Codex y OpenCode.

## Comandos

```sh
scripts/dev.sh up                                                   # dev: frontend :3001, backend :8001
cd backend && ./venv/bin/pytest tests/test_x.py -k nombre           # un test; la suite necesita Docker
cd backend && ./venv/bin/ruff check . && ./venv/bin/ruff format .
cd frontend && pnpm lint && pnpm format && pnpm test                # pnpm, no npm; vitest cubre lib/ y components/
cd frontend && pnpm build                                           # único typecheck
```

- `docker compose` sin más opciones apunta a **producción** en la máquina de despliegue. En
  dev usa siempre `scripts/dev.sh` (`exec`, `logs`, `down`...), que toma los secretos de `.env.dev`.
  El seed solo va contra dev: ya terminó una vez en la base real.
- Sin Docker, pytest aborta con código 2. `TEST_DATABASE_URL=sqlite://` corre la suite sin él, pero
  omite los tests de concurrencia.

## Reglas del código

- El dinero es `Decimal` en schemas y `Numeric(14,2)` en modelos, nunca float.
- El backend calcula todas las cifras (saldos, presupuestos, agregados); el frontend solo las muestra.
- Las fechas de calendario se resuelven en `app/core/periods.py` con la zona del usuario. No
  construyas `datetime(...)` naive ni calcules "hoy" en UTC en otro lugar. El frontend manda días
  `YYYY-MM-DD`, no instantes UTC.
- Un cambio en `models.py` lleva migración de Alembic revisada a mano (skill `alembic-migration`);
  sin ella falla la suite.
- Los errores de negocio son subclases de `DomainError` (`app/core/exceptions.py`), no
  `HTTPException`.
- Si cambia un contrato de API, actualiza en el mismo cambio `backend/docs/API_REFERENCE.md` y
  `frontend/docs/API_CONTRACT.md`.
- Las categorías con `user_id = NULL` son del sistema: la API no las edita ni las borra.
- En el frontend, los datos del servidor viven en TanStack Query, Zustand es solo para UI y las
  rutas de `lib/api.ts` son relativas (`api.get('accounts/')`, sin `/api/...`). Cada mutación
  invalida sus queries según `frontend/docs/STATE_AND_FETCHING.md`.

## Reglas del dominio

- Sobres: aportar o retirar no crea transacción ni toca `Account.balance`. El disponible real puede
  ser negativo y no bloquea nada.
- Un gasto pagado con sobre sigue siendo gasto real. Orden de locks: transacción → sobre → cuentas.
- Una transferencia no es flujo: no cuenta en KPI, dona, presupuestos ni Analítica.
- Un CDT suma al patrimonio, pero no a `free_to_spend`, `committed` ni al fondo de emergencia, que
  solo cuentan dinero líquido.
- Las reglas recurrentes proponen; el dueño confirma o salta cada ocurrencia. Las que faltan este mes
  se restan en `free_this_month`, no en `free_to_spend`.
- La dona puede mostrar más de 100 % con la referencia "ingreso total": es el diseño, no un bug.

## Límites

- Los `.env` los edita el dueño; un hook bloquea a los agentes. Las plantillas van en
  `.env.example`.
- Desplegar una migración exige un `pg_dump` previo, porque corre sola al arrancar el contenedor.
- Los subagentes y la config de MCP de cada herramienta se generan desde `.agents/` con
  `python3 scripts/sync-agents.py`; edita la fuente, no los generados (`docs/agents/harness.md`).

## Dónde está el detalle

- Empezar una feature, fase o bugfix: `docs/WORKFLOW.md` (cuándo lleva spec y pasos de cierre).
- Proponer arquitectura o features: `docs/ROADMAP.md`, `docs/VISION_FINANZAS_RESPONSABLES.md`.
- Cómo funciona hoy cada módulo y por qué: `docs/agents/hechos-por-fase.md`,
  `backend/docs/BUSINESS_RULES.md` y las specs de `docs/specs/`.
- Capas, auth, sesión, CORS y estado del frontend: `docs/agents/arquitectura.md`.
- Docker, motor de tests, seed, email y despliegue: `docs/agents/entorno-y-tests.md`.
- Deuda y bugs conocidos: `docs/TODO.md`. Specs y tickets: `docs/agents/issue-tracker.md`.

## graphify

Si existe `graphify-out/graph.json`, `graphify query "<pregunta>"` suele responder sobre el código
con menos contexto que un grep amplio. Tras cambiar código, corre `graphify update .`.
