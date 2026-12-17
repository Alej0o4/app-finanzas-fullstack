# AGENTS.md — Oikos

Instrucciones para agentes de código (Claude Code, Codex, OpenCode) que trabajan en este repo.
**Este archivo es la fuente única**: `CLAUDE.md` solo lo importa. Cómo está armado el harness
(skills, hooks, subagentes, MCP) está en [docs/agents/harness.md](docs/agents/harness.md).

## Proyecto

Oikos — app web de finanzas personales multi-moneda. Backend FastAPI, frontend Next.js App
Router, base de datos PostgreSQL.

**El 2026-08-22 el proyecto pasó de "app personal de un solo usuario" a producto para
cualquier persona, y el 2026-09-19 volvió atrás.** Oikos no se va a lanzar, promocionar ni
abrir a usuarios externos en el futuro previsible: es una herramienta de finanzas personales
de su único dueño/desarrollador. La vuelta **no** deshace la primera arquitectónicamente: las
migraciones con Alembic, el testing automatizado y el versionado de API siguen en scope porque
hacen el código más fácil de extender, no por un modelo de amenazas multi-usuario. Lo que sí
cambia es la prioridad: **el hardening de seguridad, las features de auth y la resistencia a
abuso dejan de perseguirse activamente.** El baseline entregado hasta la Fase 26 (ver abajo) se
considera suficiente para un solo usuario de confianza en un despliegue personal — no proponer
trabajo nuevo de seguridad/auth salvo que algo esté roto de verdad o el dueño lo pida. Por
defecto, invertir el esfuerzo en features que mejoren el registro y el análisis de gastos. Leer
`docs/ROADMAP.md` (backlog actual) y `docs/CHANGELOG.md` (historia fase a fase) antes de
proponer arquitectura.

El cambio conceptual central de la primera vuelta se mantiene: la app original se basa en
**stock** (las cuentas tienen saldos; el dashboard responde *"¿cuánto tengo?"*). El MVP
construido en las Fases 8-15 se basa en **flujo** (el dashboard responde *"¿cuánto gasté este
mes y cuánto me queda?"*). Ambos conviven — los saldos de cuentas siguen visibles en una vista
secundaria — pero la cifra principal del dashboard es el flujo mensual
(`monthly_income − gastos del mes`).

**Las Fases 0–35 están completas** (2026-07-06 a 2026-10-17) — ver `docs/CHANGELOG.md` para la
historia completa y `docs/specs/fase_NN_spec.md` para el detalle de implementación de cada
fase. En producción, no solo planeado: el dashboard de flujo, alertas de presupuesto + push
notifications, el resumen semanal, el onboarding de 3 minutos, atajos móviles con API keys,
analytics por cuenta, un sistema de categorías personalizable, email transaccional con marca,
login con Google OAuth, ajustes de cuenta self-service (moneda + baja), una capa de
servicios/schemas/excepciones de dominio (`app/services/ledger.py`, `app/schemas/*`,
`app/core/exceptions.py` — la capa de excepciones cubre todos los routers desde la Fase 28, no
solo un piloto) y sesión en cookies `httpOnly` con protección CSRF (Fase 26). Las Fases 27–28
(2026-09-19) cerraron la última deuda de modularidad abierta — `transactions/page.tsx`
descompuesto en subcomponentes, `DomainError` en todo el repo — a propósito, antes de retomar el
backlog de features (ver `docs/ROADMAP.md`). La Fase 29 (2026-09-26) lo retomó: el dashboard se
navega por mes (`?month=YYYY-MM`, respaldado por `?year=&month=` opcionales en
`GET /dashboard/summary` y `/budgets-progress`), Analytics por semana/mes/año (`?ref=`), y ambos
tienen selector de moneda. La Fase 30 (2026-09-26) alineó `/transactions` a la misma semana
calendario (chip "Esta semana", UTC) y movió los totales KPI de Analytics al servidor:
`GET /dashboard/cashflow-series` ahora devuelve un objeto
`{ buckets, total_income, total_expense, net }`, no una lista. La Fase 31 (2026-09-27) corrigió
los hallazgos del primer QA: `PUT`/`DELETE /transactions` con row-lock, `422` por rango de
montos, rangos de mes semiabiertos, el balance de flujo del dashboard es siempre ingreso real −
gasto real (`monthly_income` es solo una referencia visual), y el override de Docker para dev
queda aislado de producción. La Fase 32 (2026-10-02) movió el default de la suite de tests del
backend a Postgres 16 desechable vía `testcontainers` (SQLite quedó como opt-in explícito), hizo
que el marker `postgres` pasara a ser de aislamiento (`concurrencia`) y agregó una guardia que
corre `alembic check`: editar `models.py` sin migración ahora falla en la suite, no en el `CMD`
de Docker. La Fase 33 (2026-10-04) cerró la tercera pasada de QA (QA-034 a QA-042: resumen semanal
de la semana que cerró, `QueryErrorState` con "Reintentar", confirm de borrado accesible). La
**Fase 34 (2026-10-04) dio a cada usuario una zona horaria guardada**: `User.timezone` (IANA,
default `America/Bogota`, detectada del navegador en el registro por email y Google, editable en
Ajustes con `PATCH /users/me/preferences`, `422` si es inválida) es la única fuente de día, semana
y mes del backend. Toda la aritmética de calendario vive en `app/core/periods.py` (funciones
puras con `ahora` y la zona inyectados, límites aware en UTC y **superior exclusivo**; prohibido
construir `datetime(...)` naive o resolver "actual" desde UTC fuera de ahí) y la validación en
`app/core/timezones.py`. El dashboard, las cuentas, los presupuestos y alertas, Analítica,
`/transactions` y el resumen semanal (se eliminó `SUMMARY_TIMEZONE`; el cron sigue único, lunes
07:00 Bogotá) usan la zona del usuario, así que los totales de un mismo período coinciden. Las
fechas `start_date`/`end_date` aceptan solo-día `YYYY-MM-DD` (en la zona del usuario) o datetime, y
el `date` de una transacción solo-día de hoy conserva la hora real y el de otro día queda a las
12:00 locales. El frontend manda días (nunca instantes UTC de límite), formatea con `Intl` en la
zona (`useTimezone`, `lib/dates.ts`) y el cambio de zona en Ajustes invalida todo lo que depende de
fechas. Una migración de datos (`c7d3e9a4b1f6`) movió las fechas históricas `00:00Z` a `17:00Z`
(= 12:00 Bogotá).

**Nuevo enfoque (2026-10-17): de "anotar gastos" a "finanzas responsables".** Tras una pausa de
desarrollo, Oikos pasa de registrar y analizar gasto a **planear**: gastos anuales o periódicos,
fondo de emergencia, ahorro, metas, regalos y ropa. Sigue siendo una herramienta personal de un
solo dueño (nada de esto reabre seguridad/auth). Se agrega una **tercera capa** a las dos
existentes: stock (*¿cuánto tengo?*), flujo (*¿cuánto gasté este mes?*) y **compromiso**
(*¿cuánto de lo que tengo ya tiene dueño?*). Su primitiva es el **sobre** (*fund*): dinero
comprometido pero no gastado, una capa de asignación sobre las cuentas (no una cuenta; no toca
`Account.balance` ni `ledger.py`), y de ella sale el **disponible real = saldo de las cuentas −
lo comprometido en sobres**. El flujo sigue siendo la cifra principal del dashboard hasta que un
`/grilling` decida otra cosa. Orden acordado (numeración tentativa): **Fase 35** sobres +
disponible real, **36** gasto contra sobre, **37** recurrentes + calendario de cargos anuales (era
la 35), **38** CDT, **39** transferencias entre cuentas, **40** dashboard navegable y detalle de categoría, **41** `AmountInput` (montos legibles), **42** panel de detalle de Analítica, **43** ajustes de uso diario (dona/flujo recordados, presupuestos), **44** "págate primero", **45** cierre de mes con puntaje (41–43 son molestias de uso diario insertadas el 2026-12-05 y el 2026-12-17; "págate primero" y el cierre de mes se corrieron a 44/45). Regla ya decidida:
el **fondo de emergencia solo cuenta dinero líquido** y el CDT es un módulo aparte, nunca parte del
fondo. **Las Fases 35 a 43 (2026-10-17 a 2026-12-17) están implementadas** y lo demás no; cada feature con su justificación, el diseño base y las
decisiones abiertas están en [docs/VISION_FINANZAS_RESPONSABLES.md](docs/VISION_FINANZAS_RESPONSABLES.md)
(los nombres de tablas y columnas ahí son propuestas sin verificar contra `models.py`). La Fase 35
original (recurrentes) pasó a la Fase 37; las menciones anteriores a esta fecha son históricas.

**Fase 35 — sobres y disponible real (hecho operativo vigente):** `Fund`/`FundEntry`
(`/api/v1/funds`, `app/services/funds.py`, libro append-only: el saldo de un sobre es
`SUM(fund_entries.amount)`, sin columna `balance`) son una capa de asignación sobre las cuentas —
aportar o retirar **no** crea transacción ni toca `Account.balance`/`ledger.py`.
`GET /dashboard/summary` suma `accounts_total`, `committed` y `free_to_spend` (disponible real, por
moneda, sobre todas las cuentas; puede ser negativo y **no bloquea nada**). El flujo mensual sigue
siendo la cifra principal. Se hizo **sin `/grilling`**: las decisiones D1–D10 de
`docs/specs/fase_35_spec.md` las tomó el agente y el dueño las revisó y confirmó (2026-10-24). Despliegue: `pg_dump`
previo; la migración `d5f2a8c1e703` corre sola en el `CMD` de Docker. **Ajustes post-uso (2026-10-17,
implementados):** `DELETE /funds/{id}` borra el sobre y su libro (archivar sigue exigiendo saldo 0);
`FundResponse.next_month_contribution`; `annual_expense` exige `target_date` (`422`); sin migración nueva.

**Fase 39 — transferencias (hecho operativo vigente):** `Transfer` (`/api/v1/transfers`, `/api/v1/movements`,
`app/services/transfers.py`, tabla `transfers`) mueve dinero propio entre cuentas y **no es flujo**: no cuenta en
KPI, dona, presupuestos ni Analítica. `ledger.py` y `reconciliar_cuenta` **ahora incluyen** las transferencias en el
saldo. Entre monedas distintas el servidor deriva la tasa de los dos montos. `GET /movements` mezcla transacciones y
transferencias (UNION). **CDT vinculado opcional** (`source_account_id`/`destination_account_id`): crear
constituye (transferencia cuenta→CDT), redimir con cuenta acredita y registra el interés como ingreso
"Rendimientos"; `/transfers` no acepta `cdt_id` (esas nacen solo desde `/cdts`). Cuentas con transferencias no se
borran, archivan ni cambian de moneda. Cierra QA-030. Decisiones D1–D17 de `docs/specs/fase_39_spec.md`, tomadas por
el dueño en un `/grilling`. Despliegue: `pg_dump` previo; la migración `c2f8a5d1e764` corre sola en el `CMD` de
Docker; el dueño ya corrió **a mano** `scripts/fase39_corregir_bancolombia.py --confirmo-copia` (verificado contra el
extracto, 2026-10-24); los dólares se reclasifican desde la UI.

**Fase 38 — CDT (hecho operativo vigente):** `Cdt` (`/api/v1/cdts`, `app/services/cdt.py`) es un módulo
**aislado por defecto**: sin cuentas vinculadas no toca `Account.balance`, `Transaction` ni `ledger.py`; desde la
Fase 39 puede vincularse a cuentas (ver abajo) y entonces sí mueve saldos vía transferencias. El interés causado lo calcula el backend (E.A. compuesto, base
365, `Decimal`, bruto, acotado al plazo); `alert` = `due_soon` (≤ 15 días) / `matured`, solo en la UI (sin job ni
push). **Redimir sin cuenta solo cambia de estado** y guarda `redeemed_on` + `final_amount`; con cuenta de destino
(Fase 39) crea la transferencia de retorno. `GET /dashboard/summary` suma `cdt_total` y `net_worth` (cuentas + CDT vigentes);
`free_to_spend`, `committed` y el fondo de emergencia **no cambian** (solo cuentan dinero líquido). Se hizo
**sin `/grilling`**: las decisiones D1–D16 de `docs/specs/fase_38_spec.md` las tomó el agente y el dueño las
revisó y confirmó (2026-10-24). Despliegue: `pg_dump` previo; la migración `b4e7a2d9c613` (tabla nueva) corre sola en el
`CMD` de Docker.

**Fase 37 — recurrentes y calendario (hecho operativo vigente):** `RecurringRule` (`/api/v1/recurring`,
`app/services/recurring.py`) propone una transacción por ocurrencia y el dueño la confirma o salta
(`POST /recurring/{id}/confirm|skip`, solo la ocurrencia más antigua, `409` si la fecha no coincide); las
pendientes se calculan perezosamente desde `next_date` (sin job nuevo; el scheduler sigue siendo solo el resumen
semanal). Confirmar crea una transacción normal (moneda de la cuenta, `ledger.registrar_impacto`, alertas de
presupuesto): `Transaction` y `ledger.py` no cambiaron y ninguna cifra existente se mueve. `GET /recurring/calendar`
(12 meses, `monthly_commitment` informativo) y `GET /recurring/suggestions` (cargos anuales detectados). Se hizo
**sin `/grilling`**: las decisiones D1–D20 de `docs/specs/fase_37_spec.md` las tomó el agente y el dueño las revisó una
por una el 2026-10-18 y las mantuvo. Despliegue: `pg_dump` previo; la migración `a9c3d6e1f845` (tabla nueva) corre sola en el `CMD` de
Docker.

**Fase 36 — gasto contra sobre (hecho operativo vigente):** un gasto se paga con un sobre mandando
`fund_id` en `POST`/`PUT /transactions` (solo `expense`, de la **misma cuenta** del sobre; sin
transferencias). Se aplica `min(gasto, saldo)` como un `withdrawal` enlazado por
`fund_entries.transaction_id` (reajustes y devoluciones: `adjustment` con el mismo `transaction_id`); el
gasto **sigue siendo gasto real** en flujo, presupuestos y Analítica y solo se desglosa como
`planned_expense` (`/dashboard/summary` y `/cashflow-series`). Orden de locks transacción → sobre →
cuentas; la lógica vive en `app/services/funds.py` y `ledger.py` no cambió. Borrar un sobre con gastos
enlazados se permite (las transacciones quedan como gasto normal). El fondo de emergencia excluye lo pagado
con sobre. Decisiones D1–D17 de `docs/specs/fase_36_spec.md`, tomadas por el dueño en un `/grilling`.
Despliegue: `pg_dump` previo; la migración `e8a1c4d7b290` (solo un índice) corre sola en el `CMD` de Docker.

**Fase 42 — panel de detalle de Analítica (hecho operativo vigente):** tocar una rebanada de la dona o una barra del flujo en `/analytics` abre un panel (`DetailPanel`, estado en `?detalle=`), no navega. `GET /dashboard/category-monthly-average` calcula en el backend el promedio mensual de una categoría sobre hasta 6 meses completos anteriores (redondeado a 2 decimales) y cada bucket de `cashflow-series` trae `net`. Sin migración, sin cambios de modelos. La Fase 41 (`AmountInput`, montos con miles en todos los campos de dinero) y la 42 se hicieron sin `/grilling` propio de arquitectura: las decisiones D-A y D-B las tomó el dueño; las D41/D42 técnicas las propuso el agente. Despliegue: nada especial (reconstruir la imagen del frontend por la nueva devDependency `vitest` solo afecta al build local).

**Fase 43 — ajustes de uso diario (hecho operativo vigente):** solo frontend, sin migración. Analítica recuerda en `localStorage` (clave `oikos:analytics-chart-prefs:v1`, `lib/chartPrefs.ts`) los cuatro ajustes de dona y flujo (`type`, `neto`, `reference`, `series`): la URL explícita manda y lo guardado rellena lo que falte al entrar (no se restaura si la URL trae `detalle`). El modal de presupuestos solo ofrece categorías no ocultas (conserva la actual al editar) y cada tarjeta de `/budgets` lleva al detalle de la categoría (mes visible y moneda del presupuesto). La dona con referencia "ingreso total" y porcentajes > 100 % **funciona como se diseñó** (el anillo siempre se reparte por proporción; la referencia solo cambia el porcentaje): no es un bug. Spec `docs/specs/fase_43_spec.md`.

Algunos hechos operativos de esa historia siguen vigentes hoy, no son solo registro:

- **La Fase 34 requiere pasos del dueño al desplegar:** `pg_dump`/respaldo previo; correr
  `scripts/fase34_reporte_x1.py --confirmo-copia` sobre una copia real y revisar el reporte (la
  migración de datos `c7d3e9a4b1f6` corre sola en el `CMD` de Docker y mueve filas `00:00Z`→`17:00Z`,
  algunas cruzan de mes); y **reconstruir la imagen** (`tzdata` entró a `backend/requirements.txt`
  para aceptar los alias IANA que lista Chrome; reinstalar requirements en venvs locales).
- **El login con Google está caído en producción** — Google Cloud deshabilitó el cliente OAuth
  (`disabled_client`, 2026-09-19), probablemente un falso positivo antifraude automático sobre un
  proyecto personal nuevo; hay una apelación pendiente. Es un bug real que afecta el uso
  personal (el login diario del dueño), no un ítem de hardening — ver `docs/TODO.md` 🟠 para el
  workaround en uso y el arreglo si la apelación falla. Aparte, `GOOGLE_CLIENT_ID` /
  `NEXT_PUBLIC_GOOGLE_CLIENT_ID` tienen que estar configurados por entorno o `GoogleAuthButton`
  no renderiza nada en silencio y `/auth/google` devuelve `503`.
- **El rate limiting distribuido no se va a implementar** — `slowapi` es en memoria y de un solo
  worker, lo cual ya estaba bien con el plan multi-usuario y ahora lo está para siempre: el
  despliegue no va a escalar más allá de un worker/réplica para una app de un solo usuario.
  Antes "diferido", ahora fuera de scope — ver `docs/ROADMAP.md`.
- **La sesión funciona con cookies `httpOnly` (Fase 26)** — `access_token` (HttpOnly, 15 min),
  `refresh_token` (HttpOnly, Path `/api/v1/auth`, 30 días) y un `csrf_token` no-HttpOnly para el
  patrón double-submit en mutaciones (`X-CSRF-Token`). No hay JWT en `localStorage`. Los
  clientes no-browser (curl, API keys `oikos_pat_...`) siguen usando el header `Authorization`
  como camino principal. Spec: `docs/specs/fase_26_spec.md`. Es el baseline de seguridad sobre
  el que está parado el proyecto — no la base para más hardening, solo donde se detuvo.
- Una vulnerabilidad crítica de toma de cuenta vía Google OAuth (auto-link silencioso de una
  contraseña plantada por un atacante) se encontró en la auditoría del 2026-09-15 y se corrigió
  en la Fase 23 — ver `docs/CHANGELOG.md`. Hallazgos de esa clase son la razón por la que el
  baseline se subió a un nivel razonable antes de despriorizar la seguridad, no evidencia de que
  falte más hardening.

**Tailscale Funnel se activó el 2026-09-06** — Oikos es accesible desde internet público
(`https://<host>.<tailnet>.ts.net`), no solo desde IPs del tailnet, aunque en la práctica lo usa
una sola persona. Esa exposición fue la razón por la que el tradeoff de JWT en `localStorage` no
se podía diferir indefinidamente — ya está cerrado: el login de producción se consolidó en el
dominio HTTPS del Funnel (`COOKIE_SECURE=true` por defecto), y el acceso por navegador directo a
la IP del tailnet queda deprecado para cookies de sesión, no para API keys (Decisión B10/F6 de
`docs/specs/fase_26_spec.md`).

## Comandos

### Correr (Docker, recomendado)

Necesita un `.env` en la raíz (copiar de `.env.example`) con `POSTGRES_PASSWORD` y `SECRET_KEY` —
`docker compose up` falla de inmediato si falta alguno, sin fallback silencioso a un valor
conocido. Las variables de email (`EMAIL_PROVIDER`, `SMTP_*`) son opcionales y por defecto
`EMAIL_PROVIDER=console` (loguea el email en vez de enviarlo — ver `docs/TODO.md`).

```sh
docker compose up -d --build                                          # producción
docker compose -f docker-compose.yml -f docker-compose.dev.yml up      # dev, hot-reload — proyecto separado `oikos-dev`
docker compose logs -f backend                                        # logs (producción)
docker compose -p oikos-dev exec backend python -c "from app.core.seed import run_seed; run_seed()"  # seed — SOLO DEV
docker compose exec backend python -c "from app.core.database import SessionLocal; from app.core.user_deletion import delete_user_by_email; db = SessionLocal(); print(delete_user_by_email(db, 'email@ejemplo.com')); db.close()"  # borrar usuario por email (Fase 21, Decisión 21.2.5)
```

**El proyecto compose por defecto en la máquina de despliegue ES producción** (Tailscale Funnel
hace proxy a su `:3000`/`:8000`). El override de dev (Fase 31, I1) está aislado: nombre de
proyecto `oikos-dev`, su propio volumen de DB (`oikos-dev_pgdata`), puertos **`:3001`
(frontend) / `:8001` (backend)**, `EMAIL_PROVIDER=console`, `FRONTEND_URL`/`ALLOWED_ORIGINS` en
`localhost:3001`, `restart: "no"` y sin servicio `backup` (queda detrás de
`profiles: ["backup"]`). Cualquier `exec`/`logs`/`down` contra dev necesita `-p oikos-dev` (o
ambos `-f`) — **sin eso el comando le pega a producción**, que es como el usuario del seed
terminó una vez en la DB real (QA-002). Las cookies no distinguen puertos, así que dev y
producción abiertos en el mismo navegador sobre `localhost` se pisan la sesión; producción se
usa por el dominio del Funnel, así que en la práctica no chocan. `pnpm gen:types` lee del backend
de dev (`:8001`, sobrescribible con `GEN_TYPES_API_URL`), nunca de producción.

### Correr (sin Docker)

```sh
cd backend && uvicorn app.main:app --reload --host 0.0.0.0   # necesita backend/.env con SECRET_KEY
cd frontend && pnpm dev                                       # pnpm, no npm
```

### Lint / formato

```sh
cd backend && ruff check .    && ruff format .    # backend
cd frontend && pnpm lint      && pnpm format       # frontend (eslint + prettier)
```

No hay comando de typecheck configurado — todavía no existe en este repo (`pnpm build` lo hace de paso). El `pre-commit`
versionado (`scripts/git-hooks/pre-commit`, se activa con `scripts/setup-agent-harness.sh`)
corre ruff/eslint/prettier sobre lo que está en stage.

### Tests

Frontend (Fase 41): `cd frontend && pnpm test` corre `vitest` solo sobre funciones puras de `lib/**/*.test.ts`
(entorno `node`, sin tests de componentes ni React Testing Library).

```sh
cd backend && pytest          # suite completa (Postgres 16 desechable vía testcontainers — requiere Docker)
cd backend && pytest -v       # verbose
cd backend && pytest --cov    # con cobertura (pytest-cov)
```

Motor de la suite (Fase 32, I1): **Postgres 16 es el default** — `pytest` levanta y destruye un
`postgres:16-alpine` desechable por sesión con `testcontainers` (la misma imagen que
`docker-compose.yml`), y el header de la corrida dice con qué motor se corrió. Sin Docker la
suite **aborta con exit code 2** y un mensaje con las tres salidas: nunca cae a SQLite en
silencio ni se saltea entera. Ese abort es **perezoso** (dispara en el primer test que pide la
base), así que un archivo que no la toca —`tests/test_database.py`, que es función pura— puede
correr sin Docker sin que salte: no lo tomes como evidencia de que Docker es opcional.
El único selector es `TEST_DATABASE_URL` — definida se usa tal
cual (precedencia sobre testcontainers), y `TEST_DATABASE_URL=sqlite://` es el **opt-in
offline**: mismo código, sin Docker, ejercita la rama SQLite de `engine_kwargs_for_url` (que es
código de producción) y deja 10 tests en skip. La suite **aborta** si el nombre de la base no
contiene `test` (guarda de QA-001; solo aplica a Postgres, una `sqlite://` en memoria no tiene
nombre de base que proteger).

`@pytest.mark.concurrencia` (antes `postgres`) es de **aislamiento**, no de motor: marca lo que
necesita sesiones reales por request — concurrencia real, overflow de `Numeric`, timezone de
sesión y `TestUpdatedAt` — y se autoskippea en el opt-in SQLite con el motivo "requiere sesiones
reales por request" (`pytest -rs` para leerlo). `tests/test_migrations.py` corre `alembic check`
contra una base propia migrada a `head` y **falla si `models.py` y la cadena de migraciones
divergen** (en los dos motores): editar un modelo sin migración ya no pasa la suite en verde para
reventar recién en el `CMD` de Docker.

Override del operador — correr la suite sin que testcontainers tenga el control, que es justo
cuando el problema *es* testcontainers. Nunca contra el Postgres de compose:
`docker run -d --rm --name oikos-test-pg -e POSTGRES_PASSWORD=test -e POSTGRES_DB=oikos_test -p 127.0.0.1:5433:5432 --tmpfs /var/lib/postgresql/data postgres:16-alpine`, y después
`cd backend && TEST_DATABASE_URL=postgresql://postgres:test@127.0.0.1:5433/oikos_test pytest`
(`docker stop oikos-test-pg`).

### Datos de prueba (seed)

Solo contra dev o una DB descartable — nunca producción.
`python -c "from app.core.seed import run_seed; run_seed()"` desde `backend/` (venv activo,
`DATABASE_URL` apuntando a una DB que no sea producción), o el comando `-p oikos-dev` de arriba —
crea 3 cuentas, ~75 transacciones y 6 presupuestos bajo `test@test.com` / `testpass123`. Desde la Fase 37 también deja 7 sobres (uno por situación: en ritmo, cumplido, sin respaldo, archivado, en USD, con 2 gastos pagados con sobre), 7 reglas recurrentes (pendientes vencidas, al día, pausada, anual, en USD) y un cargo anual detectable como sugerencia; todas las fechas son relativas a hoy.

## Arquitectura

### Backend (`backend/app/`)

Estructura en capas delgada con una capa de servicios naciente (`app/services/ledger.py`,
Fase 25, y `app/services/funds.py`, Fase 35; la mayoría de la lógica de negocio sigue
directamente en los routers, a propósito a esta escala):

- `main.py` — arma la app FastAPI, CORS (ver abajo), logging estructurado + middleware de
  request-ID, headers de seguridad, y monta cada router bajo `/api/v1/...`.
- `core/` — `database.py` (engine/sesión SQLAlchemy, PostgreSQL vía la variable `DATABASE_URL`,
  con fallback a SQLite), `security.py` (JWT + bcrypt), `rate_limit.py` (instancia `Limiter` de
  slowapi), `email.py` (envío de email enchufable, ver flujo de auth abajo), `logging_config.py`
  (logging JSON estructurado a stdout), `exceptions.py` (`DomainError` + una taxonomía genérica
  de subclases por status code — `BadRequestError`/`UnauthorizedError`/`ForbiddenError`/
  `NotFoundError`/`ConflictError`/`ValidationError`/`InternalServerError`/
  `ServiceUnavailableError`, más `AccountNotFoundError`/`CategoryNotFoundError`; empezó como
  piloto en la Fase 25 y se extendió a todos los routers en la Fase 28 — todo router lanza
  subclases de `DomainError`, no `HTTPException` directo), `seed.py`.
- `models/models.py` — 18 modelos SQLAlchemy en un archivo (User, Account, Category,
  HiddenCategory, Transaction, Transfer, Budget, Fund, FundEntry, RecurringRule, Cdt, RefreshToken, PasswordResetToken,
  EmailVerificationToken, IdempotencyKey, Notification, PushSubscription, ApiKey).
- `schemas/` — schemas Pydantic divididos por dominio desde la Fase 25 (`accounts.py`,
  `api_keys.py`, `auth.py`, `budgets.py`, `categories.py`, `common.py`, `dashboard.py`,
  `notifications.py`, `push.py`, `transactions.py`, `users.py`); `schemas.py` se mantiene como
  shim de re-export para que el `from app.schemas import schemas` de cada router siga
  funcionando sin cambios.
- `services/funds.py` — sobres y disponible real (Fase 35): funciones puras de ritmo/aporte requerido y
  casos de uso con row-lock. Ver `backend/docs/ARCHITECTURE.md`.
- `services/ledger.py` — la lógica compartida de delta de saldo de cuenta que usan
  `crear_transaccion`/`eliminar_transaccion`/`actualizar_transaccion` (Fase 25 §25.1), extraída
  de tres copias pegadas.
- `api/` — un módulo router por dominio (auth, users, accounts, categories, transactions,
  budgets, dashboard, preferences).

**Alembic gestiona el esquema** (`backend/alembic/`, migraciones en `backend/alembic/versions/`).
El `CMD` de Docker corre `alembic upgrade head` antes de arrancar uvicorn (ver `Dockerfile` /
`docker-compose.dev.yml`). Sin Docker: con el venv activo, correr `alembic upgrade head` desde
`backend/` antes del primer arranque o después de traer un cambio que agregue una migración. Las
viejas funciones ad-hoc `_ensure_*_column()` y la migración legacy de categorías en cada arranque
ya no existen — los cambios de esquema pasan por `alembic revision --autogenerate`, revisado a
mano antes de commitear (skill `alembic-migration`).

Flujo de auth: `OAuth2PasswordBearer`, el login recibe el email en el campo `username`, el JWT
(`sub=user_id`) expira en **15 min** (bajado de 60 en la Fase 7 para que un token robado o
post-logout tenga una ventana corta — sin blacklist en servidor, ver
`docs/specs/fase_07_spec.md` §2.5.1), y un refresh token opaco (hasheado en DB, 30 días) rota vía
`/api/v1/auth/refresh`. Registro, login y pedidos de reset de contraseña tienen rate limit de
5 req/min vía slowapi (en memoria — suficiente para el despliegue de un solo worker).

Ciclo de vida de la cuenta (Fase 7): `POST /api/v1/auth/password-reset/request` + `.../confirm`
(token de un solo uso, 45 min, revoca todos los refresh tokens activos al confirmar, nunca revela
si un email está registrado) y `GET /api/v1/auth/verify-email` (token de un solo uso, 48 h).
**El login exige email verificado** (agregado el 2026-09-12, revirtiendo la decisión original de
la Fase 7) — `POST /api/v1/auth/login` devuelve `403` con `detail.code == "EMAIL_NOT_VERIFIED"`
para un usuario sin verificar, y `POST /api/v1/auth/resend-verification` (seguro contra
enumeración, 5 req/min) emite un token nuevo. El registro nunca falla ni se bloquea por el envío.
Ambos envían email vía `app/core/email.py`, enchufable con `EMAIL_PROVIDER`: `console` (por
defecto — loguea el email/link en vez de enviarlo, sin credenciales) o `smtp` (envío real con
`smtplib`, necesita `SMTP_HOST`/`PORT`/`USER`/`PASSWORD`/`FROM_EMAIL`).
**`EMAIL_PROVIDER=smtp` se configuró y verificó de punta a punta contra el `.env` real del
despliegue el 2026-09-12** (Gmail + app password) — registro/verificación/reset con contraseña
funcionan en ese despliegue. Las credenciales viven solo en el `.env` gitignoreado del despliegue;
`backend/.env` (corridas locales sin Docker) no tiene variables SMTP, así que sin Docker se cae a
`EMAIL_PROVIDER=console` salvo que se agreguen ahí también. Las páginas de frontend que consumen
esos links están en `app/(auth)/forgot-password`, `reset-password`, `verify-email`.

El dinero es siempre `Decimal` en schemas y `Numeric(14,2)` en modelos — nunca float.

**El backend es la fuente de verdad de todos los cálculos financieros** (saldos de cuentas,
progreso de presupuestos, agregados del dashboard). El frontend nunca debe recalcularlos.

### Frontend (`frontend/`)

Next.js App Router con dos route groups: `app/(auth)/` (login, register, forgot-password,
reset-password, verify-email — layout mínimo, sin sidebar) y `app/(dashboard)/` (el shell
autenticado — sidebar + todas las páginas de dominio: raíz del dashboard, `analytics/`,
`transactions/`, `accounts/[id]`, `categories/[id]`, `budgets/`). Hay además una ruta autenticada
fuera de ambos grupos, `app/capture/` (`/capture`, la pantalla de captura post-login de la
Fase 10) — layout centrado minimalista como `(auth)`, sin sidebar/FAB, protegida por el hook
compartido `useRequireAuth` con un link explícito "Ver dashboard" para salir.

La separación del estado es intencional, en tres partes — no mezclarlas:

- **TanStack Query** — todo el estado de servidor. `QueryProvider` crea un `QueryClient` por
  sesión (`staleTime` 1 min, `refetchOnWindowFocus` apagado). Las mutaciones deben invalidar
  las queries relacionadas (ver `frontend/docs/STATE_AND_FETCHING.md` para el mapa de keys e
  invalidación). `frontend/lib/hooks/{useAccounts,useCategories,useTransactions}.ts` (Fase 25)
  envuelven el patrón repetido `useQuery`+`queryFn` de solo lectura — preferirlos sobre un
  `useQuery` inline para leer cuentas/categorías/transacciones; las mutaciones siguen inline en
  cada página.
- **Zustand** (`store/useUiStore.ts`) — estado solo de UI (hoy solo sidebar abierto/colapsado).
  No para datos de servidor.
- **`useState`** — estado local de formularios/modales.

`lib/api.ts` es la única instancia de Axios: `baseURL` es
`` `${NEXT_PUBLIC_API_URL}/api/v1` `` (por defecto `http://localhost:8000/api/v1`) — cada llamada
usa una ruta **relativa a eso** (p. ej. `api.get('accounts/')`, nunca `/api/...`; la Fase 7
centralizó el prefijo de versión aquí para que un futuro `/api/v2/` solo toque este archivo).
Usa `withCredentials: true` para que las cookies de sesión (`access_token` HttpOnly;
`csrf_token` legible por JS) viajen en cada request; el interceptor de request agrega
`X-CSRF-Token` en todo método que no sea `GET`/`HEAD`, y el de response redirige a `/login` ante
un 401 con un mutex/cola para que 401 concurrentes compartan una sola llamada de refresh
(`api.post('auth/refresh')`, sin body) en vez de disparar duplicados. Desde la Fase 26 ya no
lee/escribe JWT en `localStorage` ni pone `Authorization: Bearer` (ver
`docs/specs/fase_26_spec.md`).

El alias de import `@/*` resuelve a la raíz del frontend.

### Convenciones transversales

- Si cambias un contrato de API compartido, actualiza **ambos** `backend/docs/API_REFERENCE.md` y
  `frontend/docs/API_CONTRACT.md` en el mismo cambio.
- Las categorías con `user_id = NULL` son categorías base del sistema — nunca editables ni
  borrables vía la API, se siembran en el arranque.
- CORS se controla con la variable `ALLOWED_ORIGINS`. El regex de IPs de Tailscale (100.x.x.x)
  solo aplica con `ENABLE_TAILSCALE_CORS=true` (definido en `docker-compose.yml` para el
  despliegue actual) — dejarlo sin definir cuando la app salga de Tailscale, sin cambio de código
  (Fase 7 §3.3).
- `POSTGRES_PASSWORD` y `SECRET_KEY` son obligatorios para `docker compose up` (`.env` en la
  raíz, ver `.env.example`) — ya no hay fallback silencioso a un valor conocido; si falta uno, el
  arranque falla (Fase 7 §3.2).
- Los routers se mantienen delgados; extraer lógica a `app/services/` si crece.
- Los agentes **no editan archivos `.env`** (los hooks lo bloquean); las plantillas van en
  `.env.example`.

## Dónde buscar más detalle

Este repo mantiene su propia documentación detallada — revisarla antes de inferir comportamiento
solo desde el código:

- `docs/WORKFLOW.md` — **leer antes de empezar cualquier feature, fase o bugfix.** La secuencia de
  desarrollo: cuándo un cambio lleva spec, el flujo completo (`grilling` → `to-spec` →
  `analyze-spec` → implementar → `run-tests` → revisión de código → `analyze-spec cierre` → docs
  de cierre → PR) y el flujo corto para bugs.
- `docs/VISION_FINANZAS_RESPONSABLES.md` — **leer antes de tocar sobres, provisiones, fondo de
  emergencia, metas, recurrentes, CDT o cualquier cifra de "disponible".** Dirección de producto
  desde el 2026-10-17: cada feature planeada, por qué existe, el orden y las decisiones que siguen
  abiertas.
- `docs/ROADMAP.md` — **leer primero para cualquier cosa arquitectónica.** Registra los cambios de
  enfoque, los cinco componentes del MVP, qué sigue abierto, el backlog priorizado y qué queda
  fuera de scope (integraciones con brokers, motores de recompensas de tarjetas, temas
  dinámicos, i18n). La historia fase a fase está en `docs/CHANGELOG.md`.
- `docs/TODO.md` — deuda técnica y bugs confirmados, etiquetados por urgencia, con fechas de
  resolución.
- `docs/specs/` — specs detalladas por fase (tareas a nivel de archivo, decisiones de diseño),
  escritas antes de implementar cada fase.
- `backend/docs/ARCHITECTURE.md`, `frontend/docs/ARCHITECTURE.md` — arquitectura completa.
- `backend/docs/BUSINESS_RULES.md` — invariantes de dominio (chequeos de ownership, guardas de
  borrado, unicidad de presupuestos, etc.).
- `backend/docs/API_REFERENCE.md`, `frontend/docs/API_CONTRACT.md` — contratos de endpoints y
  payloads.
- `frontend/docs/STATE_AND_FETCHING.md` — patrones de query keys e invalidación de React Query.
- `frontend/docs/COMPONENTS_GUIDE.md`, `frontend/docs/UI_SYSTEM.md` — componentes reutilizables y
  tokens visuales.

## Skills de agentes

Las skills viven en `.agents/skills/<nombre>/SKILL.md` (formato abierto Agent Skills, lo leen las
tres herramientas). Se invocan por nombre: `/nombre` en Claude Code y OpenCode, `$nombre` en
Codex, o implícitamente cuando la tarea coincide con la `description`. Donde una skill diga "call
the Skill tool with X", en cualquier herramienta significa "carga y sigue la skill X".

| Skill | Para qué |
|---|---|
| `grilling` | Interrogar una idea hasta que no quede ninguna decisión asumida (paso 2 del flujo). |
| `to-spec` | Sintetizar la conversación en `docs/specs/fase_NN_spec.md`. |
| `analyze-spec` | Chequeo de consistencia de una spec, antes de implementar y al cerrar la fase. |
| `run-tests` | Suite completa (pytest, ruff, eslint, prettier) — el sustituto manual de CI. |
| `alembic-migration` | Migración de Alembic para un cambio en `models.py`. |
| `tdd` | Desarrollo guiado por tests (red-green-refactor). |
| `codebase-design`, `improve-codebase-architecture` | Vocabulario y análisis de módulos profundos. |
| `graphify` | Construir/consultar el grafo de conocimiento del repo. |

### Issue tracker

Markdown local, no GitHub Issues pese al remoto de GitHub: specs en `docs/specs/fase_NN_spec.md`
(convención por fase), tickets/seguimiento en `.scratch/<feature>/`. Ver
`docs/agents/issue-tracker.md` — define además dos agregados de Oikos a la plantilla de
`to-spec` (marcadores `[NEEDS CLARIFICATION: …]` y un `## Orden de ejecución` etiquetado con
`[backend]`/`[frontend]`/`[P]`/`Depende de:`). Correr `analyze-spec` antes de implementar una
spec y otra vez al cerrar la fase.

### Docs de dominio

Contexto único: `CONTEXT.md` en la raíz + `docs/adr/` (ninguno existe todavía — se crean cuando
hagan falta, no por adelantado). Ver `docs/agents/domain.md`.

## graphify

Este proyecto tiene un grafo de conocimiento en `graphify-out/` con nodos centrales, estructura
de comunidades y relaciones entre archivos.

Cuando el usuario escriba `/graphify`, usar la skill `graphify` antes de hacer cualquier otra
cosa.

Reglas:

- Para preguntas sobre el código, primero correr `graphify query "<pregunta>"` cuando exista
  `graphify-out/graph.json`. Usar `graphify path "<A>" "<B>"` para relaciones y
  `graphify explain "<concepto>"` para conceptos puntuales. Devuelven un subgrafo acotado,
  normalmente mucho más chico que `GRAPH_REPORT.md` o la salida cruda de grep.
- Que `graphify-out/` tenga archivos modificados es esperable tras hooks o actualizaciones
  incrementales; no es razón para saltarse graphify. Solo saltarlo si la tarea trata de un grafo
  desactualizado/incorrecto o el usuario lo pide explícitamente.
- Si existe `graphify-out/wiki/index.md`, usarlo para navegación amplia en vez de recorrer el
  código crudo.
- Leer `graphify-out/GRAPH_REPORT.md` solo para revisiones amplias de arquitectura o cuando
  query/path/explain no alcancen.
- Después de modificar código, correr `graphify update .` para mantener el grafo al día (solo
  AST, sin costo de API).
