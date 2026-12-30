import logging
import os
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.schedulers.base import BaseScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.api import (
    accounts,
    api_keys,
    auth,
    budgets,
    categories,
    cdt,
    dashboard,
    funds,
    movements,
    notifications,
    preferences,
    push,
    recurring,
    transactions,
    transfers,
    users,
)
from app.core.budget_alerts import run_budget_alerts_job
from app.core.csrf import csrf_protection_middleware  # 🆕 Fase 26
from app.core.database import SessionLocal
from app.core.default_categories import ensure_default_categories
from app.core.exceptions import DomainError
from app.core.logging_config import configure_logging, request_id_var
from app.core.rate_limit import limiter
from app.core.weekly_summary import run_weekly_summary_job

configure_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title="API de Finanzas Personales", description="Backend para gestión de ingresos, gastos y presupuestos."
)

# Scheduler del resumen semanal (Fase 14 §14.4, Decisión 14.4.1) — in-process, single
# worker (el deployment es un solo proceso uvicorn sin --workers). Se arranca en startup
# y se apaga en shutdown.
#
# DEFAULT_CATEGORIES / LEGACY_DEFAULT_CATEGORY_NAMES viven en app/core/default_categories.py
# (Fase 18 §18.1) — `api/users.py` también las necesita y un import desde `main.py`
# crearía un ciclo (main importa routers, incluido users).
scheduler = BackgroundScheduler()


def _cada_hora(destino: BaseScheduler, job: Callable[[], None], id_job: str) -> None:
    destino.add_job(
        job,
        trigger=CronTrigger(minute=0, timezone="UTC"),
        next_run_time=datetime.now(UTC),
        id=id_job,
        replace_existing=True,
        misfire_grace_time=None,
        coalesce=True,
        max_instances=1,
    )


def programar_resumen_semanal(destino: BaseScheduler) -> None:
    """Registra el job del resumen semanal: al arrancar y en cada hora en punto (Fase 44, D44-3).

    La app corre en un portátil que no siempre está encendido el lunes a las 07:00, así que el job
    no espera a esa hora: revisa seguido y `run_weekly_summary_job` decide a quién le falta el
    resumen. `misfire_grace_time=None`: con el equipo suspendido, una ejecución atrasada corre igual
    (el default la descarta si se pasa por más de 1 s)."""
    _cada_hora(destino, run_weekly_summary_job, "weekly_summary")


def programar_avisos_de_presupuesto(destino: BaseScheduler) -> None:
    """Registra la reevaluación horaria de los presupuestos del mes (Fase 57, D57-13)."""
    _cada_hora(destino, run_budget_alerts_job, "budget_alerts")


def seed_default_categories() -> None:
    db = SessionLocal()
    try:
        ensure_default_categories(db)
        db.commit()
    finally:
        db.close()


async def security_headers_middleware(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "0"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response


async def request_id_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())
    token = request_id_var.set(request_id)
    start = time.perf_counter()
    try:
        response: Response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request completed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": round(duration_ms, 2),
            },
        )
        return response
    finally:
        request_id_var.reset(token)


# 2. CONFIGURACIÓN CORS (Bloqueo de Fronteras)
# Leer orígenes permitidos desde variable de entorno
# IPs de Tailscale (100.x.x.x) se permiten vía regex, solo si ENABLE_TAILSCALE_CORS=true
# (el despliegue actual sigue usando Tailscale; al salir de esa red privada, no setear
# la variable desactiva el regex sin bifurcar el código — ver docs/specs/fase_07_spec.md §3.3).
cors_origins_env = os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:5173"
)
origenes_permitidos = [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]

_TAILSCALE_CORS_REGEX = r"^https?://100\.\d{1,3}\.\d{1,3}\.\d{1,3}(:\d+)?$"
allow_origin_regex = _TAILSCALE_CORS_REGEX if os.getenv("ENABLE_TAILSCALE_CORS", "false").lower() == "true" else None

app.add_middleware(
    CORSMiddleware,
    allow_origins=origenes_permitidos,
    allow_origin_regex=allow_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    BaseHTTPMiddleware,
    dispatch=security_headers_middleware,
)

app.add_middleware(
    BaseHTTPMiddleware,
    dispatch=request_id_middleware,
)

app.add_middleware(
    BaseHTTPMiddleware,
    dispatch=csrf_protection_middleware,
)  # 🆕 Fase 26 (Decisión B5)


def _domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_exception_handler(DomainError, _domain_error_handler)  # 🆕 Fase 25 §25.3

# 3. Conexión de Enrutadores
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Autenticación"])
app.include_router(transactions.router, prefix="/api/v1/transactions", tags=["Transacciones"])
app.include_router(users.router, prefix="/api/v1/users", tags=["Usuarios"])
app.include_router(accounts.router, prefix="/api/v1/accounts", tags=["Cuentas"])
app.include_router(categories.router, prefix="/api/v1/categories", tags=["Categorías"])
app.include_router(budgets.router, prefix="/api/v1/budgets", tags=["Presupuestos"])
app.include_router(dashboard.router, prefix="/api/v1/dashboard", tags=["Dashboard"])
app.include_router(funds.router, prefix="/api/v1/funds", tags=["Sobres"])
app.include_router(recurring.router, prefix="/api/v1/recurring", tags=["Recurrentes"])
app.include_router(cdt.router, prefix="/api/v1/cdts", tags=["CDT"])
app.include_router(transfers.router, prefix="/api/v1/transfers", tags=["Transferencias"])
app.include_router(movements.router, prefix="/api/v1/movements", tags=["Movimientos"])
app.include_router(preferences.router, prefix="/api/v1/users", tags=["Preferencias"])
app.include_router(notifications.router, prefix="/api/v1/notifications", tags=["Notificaciones"])
app.include_router(push.router, prefix="/api/v1/push", tags=["Push"])
app.include_router(api_keys.router, prefix="/api/v1/api-keys", tags=["API keys"])


@app.on_event("startup")
def initialize_shared_data():
    seed_default_categories()
    programar_resumen_semanal(scheduler)
    programar_avisos_de_presupuesto(scheduler)
    scheduler.start()


@app.on_event("shutdown")
def shutdown_scheduler():
    # Decisión 14.4.2: sin este hook, cada reload de --reload deja un hilo de scheduler
    # huérfano.
    scheduler.shutdown(wait=False)


@app.get("/")
def ruta_raiz():
    return {"estado": "OK", "mensaje": "Motor de Finanzas seguro y en línea."}
