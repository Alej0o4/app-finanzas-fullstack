# Entorno, tests y despliegue — Oikos

> Detalle de cómo correr, probar y desplegar. Salió de `AGENTS.md` el 2026-12-22, que conserva solo
> los comandos y las reglas de uso diario.

## Correr (Docker, recomendado)

Cada entorno tiene su archivo de secretos en la raíz, fuera de git y con valores distintos: `.env`
para producción (copiar de `.env.example`) y `.env.dev` para desarrollo. Los dos necesitan
`POSTGRES_PASSWORD` y `SECRET_KEY`; `docker compose up` falla de inmediato si falta alguno, sin
fallback silencioso a un valor conocido. Las variables de email (`EMAIL_PROVIDER`, `SMTP_*`) son opcionales y por defecto
`EMAIL_PROVIDER=console` (loguea el email en vez de enviarlo). `EMAIL_FLOWS_ENABLED` (default `false`) decide si
existen la verificación de email y la recuperación por correo.

```sh
docker compose up -d --build                                          # producción
scripts/dev.sh up -d                                                  # dev, hot-reload — proyecto separado `oikos-dev`
docker compose logs -f backend                                        # logs (producción)
scripts/dev.sh exec backend python -c "from app.core.seed import run_seed; run_seed()"  # seed — SOLO DEV
docker compose exec backend python -c "from app.core.database import SessionLocal; from app.core.user_deletion import delete_user_by_email; db = SessionLocal(); print(delete_user_by_email(db, 'email@ejemplo.com')); db.close()"  # borrar usuario por email (Fase 21, Decisión 21.2.5)
```

**Crear `.env.dev`** (lo hace el dueño, una vez, en la raíz del checkout principal). No sobrescribe un
archivo existente, y no hace falta nada más: `docker-compose.dev.yml` ya fija las URLs y el email.

```sh
(umask 077; set -C; printf 'POSTGRES_PASSWORD=%s\nSECRET_KEY=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" > .env.dev)
```

**`scripts/dev.sh`** pasa sus argumentos a `docker compose` con el proyecto `oikos-dev`, los dos `-f` y
`--env-file .env.dev`. Corre el código del checkout donde está el script; en un worktree sin
`.env.dev` propio usa el del checkout principal. Todos comparten la misma base de dev.

**`password authentication failed for user "oikos"`:** Postgres solo lee `POSTGRES_PASSWORD` al crear el
volumen, así que cambiarla en `.env.dev` no alcanza. Para aplicarla sin perder los datos:

```sh
scripts/dev.sh up -d --wait postgres
scripts/dev.sh exec postgres sh -c "psql -U oikos -c \"ALTER USER oikos PASSWORD '\$POSTGRES_PASSWORD'\""
scripts/dev.sh up -d
```

**El proyecto compose por defecto en la máquina de despliegue ES producción** (Tailscale Funnel
hace proxy a su `:3000`/`:8000`). El override de dev (Fase 31, I1) está aislado: nombre de
proyecto `oikos-dev`, su propio volumen de DB (`oikos-dev_pgdata`), puertos **`:3001`
(frontend) / `:8001` (backend)**, `EMAIL_PROVIDER=console`, `FRONTEND_URL`/`ALLOWED_ORIGINS` en
`localhost:3001`, `restart: "no"` y sin servicio `backup` (queda detrás de
`profiles: ["backup"]`). Cualquier `exec`/`logs`/`down` contra dev va con `scripts/dev.sh`
— **con `docker compose` a secas el comando le pega a producción**, que es como el usuario del seed
terminó una vez en la DB real (QA-002). Las cookies no distinguen puertos, así que dev y
producción abiertos en el mismo navegador sobre `localhost` se pisan la sesión; producción se
usa por el dominio del Funnel, así que en la práctica no chocan. `pnpm gen:types` lee del backend
de dev (`:8001`, sobrescribible con `GEN_TYPES_API_URL`), nunca de producción.

## Correr (sin Docker)

```sh
cd backend && uvicorn app.main:app --reload --host 0.0.0.0   # necesita backend/.env con SECRET_KEY
cd frontend && pnpm dev                                       # pnpm, no npm
```

## Lint / formato

```sh
cd backend && ruff check .    && ruff format .    # backend
cd frontend && pnpm lint      && pnpm format       # frontend (eslint + prettier)
```

No hay comando de typecheck configurado — todavía no existe en este repo (`pnpm build` lo hace de paso). El `pre-commit`
versionado (`scripts/git-hooks/pre-commit`, se activa con `scripts/setup-agent-harness.sh`)
corre ruff/eslint/prettier sobre lo que está en stage.

## Tests

Frontend (Fase 41): `cd frontend && pnpm test` corre `vitest` sobre `lib/**/*.test.{ts,tsx}` y, con React Testing Library y jsdom, `components/**/*.test.tsx`

```sh
cd backend && pytest          # suite completa (Postgres 16 desechable vía testcontainers — requiere Docker)
cd backend && pytest -v       # verbose
cd backend && pytest --cov    # con cobertura (pytest-cov)
```

Motor de la suite (Fase 32, I1): **Postgres 16 es el default** — `pytest` levanta y destruye un
`postgres:16.16-alpine` desechable por sesión con `testcontainers` (la misma imagen que
`docker-compose.yml`), y el header de la corrida dice con qué motor se corrió. Arranca con
`fsync=off` y la suite usa bcrypt de 4 rondas (Fase 50): tarda unos 2 min. Sin Docker la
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

## Datos de prueba (seed)

Solo contra dev o una DB descartable — nunca producción.
`python -c "from app.core.seed import run_seed; run_seed()"` desde `backend/` (venv activo,
`DATABASE_URL` apuntando a una DB que no sea producción), o el comando con `scripts/dev.sh` de arriba —
crea 3 cuentas, ~75 transacciones y 6 presupuestos bajo `test@test.com` / `testpass123`. Desde la Fase 37 también deja 7 sobres (uno por situación: en ritmo, cumplido, sin respaldo, archivado, en USD, con 2 gastos pagados con sobre), 7 reglas recurrentes (pendientes vencidas, al día, pausada, anual, en USD) y un cargo anual detectable como sugerencia; todas las fechas son relativas a hoy.

## Hechos operativos del despliegue

Algunos hechos operativos de esa historia siguen vigentes hoy, no son solo registro:

- **El login con Google está deshabilitado a propósito** (Fase 51; Google Cloud había bloqueado el cliente OAuth
  con `disabled_client`). Se apaga dejando vacías `GOOGLE_CLIENT_ID` y `NEXT_PUBLIC_GOOGLE_CLIENT_ID` en el
  `.env`: `GoogleAuthButton` no renderiza nada y `/auth/google` responde `503`. Para retomarlo: Client ID nuevo,
  las dos variables y reconstruir el frontend. Ojo: el primer login con Google de una cuenta sin email
  verificado anula su contraseña (Fase 23).
- **La verificación de email y la recuperación por correo están deshabilitadas** (Fase 51):
  `EMAIL_FLOWS_ENABLED=false` es el default. Para reactivarlas: SMTP funcionando, `EMAIL_FLOWS_ENABLED=true` y
  reconstruir el frontend. Las cuentas creadas mientras tanto tendrán que verificar su correo para entrar
  (pueden pedir el reenvío desde el login).
- **Contraseña olvidada con los correos apagados:** este comando imprime un enlace de un solo uso, válido 45 min.
  Al usarlo se cierran todas las sesiones y se revocan las API keys, como en el flujo normal.

  ```sh
  docker compose exec backend python -c "from app.core.database import SessionLocal; from app.core.password_reset import create_password_reset_link_by_email; db = SessionLocal(); print(create_password_reset_link_by_email(db, 'email@ejemplo.com')); db.close()"
  ```
- **Compose publica los puertos 8000 y 3000 en todas las interfaces.** Aceptado: el host solo tiene Tailscale
  (confirmado el 2026-09-16). Revisarlo si la máquina gana otra ruta de red.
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
