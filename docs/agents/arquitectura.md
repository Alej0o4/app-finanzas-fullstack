# Arquitectura y convenciones — Oikos

> Detalle de capas, auth, estado del frontend y convenciones. Salió de `AGENTS.md` el 2026-12-22.
> Los documentos por área están en `backend/docs/` y `frontend/docs/`.

## Backend (`backend/app/`)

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
- `models/models.py` — 18 modelos SQLAlchemy en un archivo.
- `schemas/` — schemas Pydantic divididos por dominio desde la Fase 25; `schemas.py` se mantiene como
  shim de re-export para que el `from app.schemas import schemas` de cada router siga
  funcionando sin cambios.
- `services/funds.py` — sobres y disponible real (Fase 35): funciones puras de ritmo/aporte requerido y
  casos de uso con row-lock. Ver `backend/docs/ARCHITECTURE.md`.
- `services/ledger.py` — la lógica compartida de delta de saldo de cuenta que usan
  `crear_transaccion`/`eliminar_transaccion`/`actualizar_transaccion` (Fase 25 §25.1), extraída
  de tres copias pegadas.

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

**Desde la Fase 51 los flujos de correo están apagados por defecto** (`EMAIL_FLOWS_ENABLED`): el login no exige
verificar, el registro no envía correo y `password-reset/request` y `resend-verification` responden `503`. Lo que
sigue describe el comportamiento con la variable en `true`.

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

## Frontend (`frontend/`)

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
`csrf_token` y `access_expires_at` legibles por JS) viajen en cada request; el interceptor de
request renueva la sesión si falta `access_expires_at` y agrega `X-CSRF-Token` en todo método que
no sea `GET`/`HEAD`, y el de response renueva ante un 401. Todos comparten una sola llamada de
refresh (`api.post('auth/refresh')`, sin body), y solo un 401 de esa llamada redirige a `/login`. Desde la Fase 26 ya no
lee/escribe JWT en `localStorage` ni pone `Authorization: Bearer` (ver
`docs/specs/fase_26_spec.md`).

El alias de import `@/*` resuelve a la raíz del frontend.

## Convenciones transversales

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
