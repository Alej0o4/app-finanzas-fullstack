# Oikos

App web de finanzas personales con soporte multi-moneda. Backend en FastAPI, frontend en Next.js App Router, base de datos PostgreSQL.

Hoy registra y analiza gastos (dashboard de flujo mensual, presupuestos con alertas, analítica,
resumen semanal). La dirección desde el 2026-10-17 es ayudar a **planear** con responsabilidad:
sobres para gastos anuales, fondo de emergencia y metas, y un "disponible real" que descuenta lo ya
comprometido. Ver [la visión](docs/VISION_FINANZAS_RESPONSABLES.md); aún no está implementado.

## Stack

| Capa | Tecnología |
|------|------------|
| Backend | Python 3.12, FastAPI, SQLAlchemy, Pydantic |
| Frontend | React 19, Next.js 15 App Router, TanStack Query, Zustand, Recharts, Tailwind CSS 4 |
| Base de datos | PostgreSQL 16 (Docker) o SQLite (desarrollo sin Docker) |
| Autenticación | JWT + Refresh Token rotation, bcrypt |
| Rate limiting | slowapi (5 req/min en login) |

## Requisitos

- Docker + Docker Compose (recomendado)
- O: Python 3.12, Node.js 22, pnpm 9

## Inicio rápido

### Docker (recomendado)

```sh
# Producción — levantar todo (secretos en .env)
docker compose up -d --build

# Logs de producción
docker compose logs -f backend
```

Desarrollo, con hot-reload (frontend en `:3001`, backend en `:8001`):

```sh
# Una sola vez, en la raíz del repo: genera los secretos de dev (no sobrescribe un archivo existente)
(umask 077; set -C; printf 'POSTGRES_PASSWORD=%s\nSECRET_KEY=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" > .env.dev)

scripts/dev.sh up -d             # levantar
scripts/dev.sh logs -f backend   # logs
scripts/dev.sh down              # bajar; conserva la base (con -v la borra)
```

Detalle y problemas comunes: [entorno y tests](docs/agents/entorno-y-tests.md).

### Sin Docker

```sh
# Backend (necesita .env con SECRET_KEY)
cd backend
pip install -r requirements-dev.txt   # requirements.txt = solo runtime (lo que instala la imagen Docker)
uvicorn app.main:app --reload --host 0.0.0.0

# Frontend
cd frontend
pnpm install
pnpm dev
```

## Carga de datos de prueba

Solo en desarrollo, nunca en producción.

```sh
# Docker
scripts/dev.sh exec backend python -c "from app.core.seed import run_seed; run_seed()"

# Sin Docker (desde backend/)
python -c "from app.core.seed import run_seed; run_seed()"
```

Crea 3 cuentas, ~75 transacciones y 6 presupuestos multi-moneda. Desde la Fase 37 también deja 7 sobres (uno por situación: en ritmo, cumplido, sin respaldo, archivado, en USD, con 2 gastos pagados con sobre), 7 reglas recurrentes (pendientes vencidas, al día, pausada, anual, en USD) y un cargo anual detectable como sugerencia; todas las fechas son relativas a hoy.

### Credenciales de prueba

- **Email**: `test@test.com`
- **Contraseña**: `testpass123`

## Estructura del proyecto

```
oikos/
├── backend/          # API REST (FastAPI)
│   ├── app/
│   │   ├── api/      # Routers
│   │   ├── core/     # Config, seguridad, DB
│   │   ├── models/   # SQLAlchemy models
│   │   └── schemas/  # Pydantic schemas
│   ├── Dockerfile
│   └── README.md
├── frontend/         # SPA (Next.js)
│   ├── app/          # App Router pages
│   ├── components/   # UI components
│   ├── lib/          # Utilidades, hooks, API client
│   ├── types/        # TypeScript interfaces
│   ├── Dockerfile
│   └── README.md
├── docs/             # Documentación
├── scripts/          # Scripts de utilidad
├── docker-compose.yml
└── README.md
```

## Documentación relacionada

- [Reglas de negocio](backend/docs/BUSINESS_RULES.md)
- [API Reference](backend/docs/API_REFERENCE.md)
- [Contrato frontend](frontend/docs/API_CONTRACT.md)
- [Visión: finanzas responsables](docs/VISION_FINANZAS_RESPONSABLES.md)
- [Roadmap](docs/ROADMAP.md)
- [TODO / Deuda técnica](docs/TODO.md)
