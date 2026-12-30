"""Cálculo y envío del resumen semanal automático (Fase 14 §14.3-§14.5).

Funciones puras de cálculo (`build_weekly_summary`) + el entry point que persiste y
envía (`run_weekly_summary_for_user`) + el job del scheduler que itera a todos los
usuarios elegibles (`run_weekly_summary_job`).

Decisiones clave:
- Semana = lunes 00:00 a domingo 23:59:59 en la zona del usuario (Fase 34 B10). Los
  límites se arman CON zona horaria (Fase 33 §B2): `Transaction.date` es `timestamptz`, así que un límite naive se leería como UTC y la ventana quedaría
  corrida 5 h — el gasto del domingo por la noche caería en la semana equivocada
  (QA-038). Por eso `reference_date` tiene que llegar con `tzinfo`.
- El job (ver `run_weekly_summary_job`) corre al arrancar y cada hora, y manda el resumen desde
  el lunes 07:00 local a quien le falte (Fase 44). Resume la semana que CERRÓ, no
  la que arranca: pasa el domingo anterior como fecha de referencia. `build_weekly_summary`
  mantiene su contrato — "la semana ISO que contiene la fecha dada" —; lo que cambia es
  la fecha que le pasa el job (Fase 33 §B1, QA-037).
- Total y categoría principal SOLO en `preferred_currency` (Decisión 14.3.3); las otras monedas no se
  convierten ni se suman. Si solo hubo gasto en ellas, el texto las nombra (Fase 57, D57-7).
- Se envía SIEMPRE, incluso con $0 gastado (Decisión 14.3.4) — plantilla distinta. El
  texto habla de "la semana pasada" por lo mismo (Fase 33 §B3).
- Delta vs semana anterior como porcentaje (`None` si la semana anterior fue 0,
  Decisión 14.3.5).
- Una vez por semana: `User.last_weekly_summary_period` recuerda la última semana generada aunque
  se borre el aviso (Fase 44, D44-1). El índice único parcial por `(user_id, type, period_key)`
  (Decisión 14.1.2) sigue impidiendo duplicados a nivel de DB.
"""

import logging
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.notification_dispatch import crear_y_enviar_notificacion
from app.core.periods import dia_local, limites_semana
from app.core.timezones import get_zoneinfo
from app.models import models

logger = logging.getLogger(__name__)

HORA_ENVIO = 7  # D44-4: el resumen sale desde el lunes a las 07:00 en la zona del usuario


def _period_key(dia: date) -> str:
    """Semana ISO de `dia`, p. ej. "2026-W37"."""
    return dia.strftime("%G-W%V")


def spent_por_categoria_y_moneda_en_rango(
    db: Session, user_id: int, start: datetime, end: datetime
) -> list[tuple[int, str, Decimal]]:
    """(category_id, currency, spent) para todo el gasto del usuario en `[start, end)` (fin EXCLUSIVO, Fase 34 B6b).

    Mismo idioma de query que `budget_alerts.spent_por_categoria_y_moneda` (agrupar por
    category_id + currency, filtrar type == "expense") pero sin restringir category_ids
    de antemano — el resumen semanal no sabe qué categorías tuvieron gasto hasta
    calcularlo (Decisión 14.3.2).
    """
    rows = (
        db.query(
            models.Transaction.category_id,
            models.Transaction.currency,
            func.sum(models.Transaction.amount).label("spent"),
        )
        .filter(
            models.Transaction.user_id == user_id,
            models.Transaction.type == "expense",
            models.Transaction.date >= start,
            models.Transaction.date < end,
        )
        .group_by(models.Transaction.category_id, models.Transaction.currency)
        .all()
    )
    return [(r.category_id, r.currency, r.spent) for r in rows]


def build_weekly_summary(db: Session, user: models.User, reference_date: datetime) -> dict:
    """Calcula el resumen de la semana ISO que contiene `reference_date` (lunes-domingo, en
    la zona horaria del usuario — Fase 34 B10, antes `America/Bogota` fija). Pura función
    de cálculo, sin efectos secundarios — `run_weekly_summary_for_user` (más abajo) es quien
    persiste y envía.

    `reference_date` tiene que llegar con `tzinfo` (Fase 33 §B2): un naive se interpretaría
    en silencio como hora del servidor y la ventana saldría corrida (QA-038), así que se
    rechaza con `ValueError`."""
    if reference_date.utcoffset() is None:
        raise ValueError(
            f"reference_date debe ser un datetime con tzinfo (llegó naive: {reference_date!r}) — la ventana "
            "de la semana se calcula en la zona del usuario y un datetime naive se interpretaría en silencio "
            "como hora del servidor (QA-038)"
        )
    tz = get_zoneinfo(user.timezone)
    start, end = limites_semana(reference_date, tz)  # [lunes 00:00 local, lunes siguiente 00:00 local)
    start_prev, end_prev = limites_semana(start - timedelta(days=1), tz)

    moneda = user.preferred_currency or "COP"
    filas = spent_por_categoria_y_moneda_en_rango(db, user.id, start, end)
    filas_prev = spent_por_categoria_y_moneda_en_rango(db, user.id, start_prev, end_prev)

    total = sum((s for _, c, s in filas if c == moneda), Decimal("0.00"))
    total_prev = sum((s for _, c, s in filas_prev if c == moneda), Decimal("0.00"))

    categoria_principal_id = max(
        ((cat_id, s) for cat_id, c, s in filas if c == moneda), key=lambda x: x[1], default=(None, None)
    )[0]

    return {
        "period_key": _period_key(dia_local(start, tz)),
        "total": total,
        "currency": moneda,
        "categoria_principal_id": categoria_principal_id,
        "otras_monedas": sorted({c for _, c, s in filas if c != moneda and s > 0}),
        "delta_pct": None if total_prev == 0 else float((total - total_prev) / total_prev * 100),
    }


def _categoria_nombre(db: Session, category_id: int | None) -> str:
    """Nombre de la categoría principal para el cuerpo del mensaje; "sin categoría" si no
    hay categoría principal (None) o si el nombre no se puede resolver. Una categoría
    borrada (soft-delete) conserva su fila, así que su nombre se resuelve igual."""
    if category_id is None:
        return "sin categoría"
    categoria = db.get(models.Category, category_id)
    return categoria.name if categoria is not None else "sin categoría"


def run_weekly_summary_for_user(db: Session, user: models.User, reference_date: datetime) -> None:
    """Construye el resumen de la semana de `reference_date` para `user`, persiste el
    aviso en la bandeja y dispara el push (Decisión 14.5.1, vía el helper compartido).

    La unicidad de la Decisión 14.1.2 hace que una segunda invocación para el mismo
    usuario/semana falle con `IntegrityError` en el `commit()` — se atrapa en el loop del
    scheduler (`run_weekly_summary_job`), siguiendo el mismo criterio que
    `ensure_recurring_budgets_for_period`."""
    resumen = build_weekly_summary(db, user, reference_date)
    # Fase 33 §B3: el aviso se manda el lunes y describe la semana que ya cerró, así que el
    # texto dice "la semana pasada". El título no cambia. El delta se rotula "vs. la
    # anterior" — dentro de un texto que ya es sobre la semana pasada, "vs. semana pasada"
    # sería ambiguo: la comparación es contra la anterior a la que se resume.
    if resumen["total"] == 0:
        title = "Tu resumen semanal"
        otras = resumen["otras_monedas"]
        if otras:
            lista = " y ".join([", ".join(otras[:-1]), otras[-1]] if len(otras) > 1 else otras)
            body = f"La semana pasada no registraste gastos en {resumen['currency']}, pero sí en {lista}."
        else:
            body = "La semana pasada no registraste gastos — ¿todo tranquilo?"
    else:
        categoria = _categoria_nombre(db, resumen["categoria_principal_id"])
        delta_txt = "" if resumen["delta_pct"] is None else f" ({resumen['delta_pct']:+.0f}% vs. la anterior)"
        title = "Tu resumen semanal"
        body = (
            f"La semana pasada gastaste {resumen['total']:,.2f} {resumen['currency']} — "
            f"el mayor gasto fue en {categoria}{delta_txt}."
        )

    # Mismo commit que el aviso (D44-5): `crear_y_enviar_notificacion` es quien comitea.
    user.last_weekly_summary_period = resumen["period_key"]
    crear_y_enviar_notificacion(
        db,
        user_id=user.id,
        type="weekly_summary",
        title=title,
        body=body,
        period_key=resumen["period_key"],
    )


def semana_pendiente(user: models.User, ahora: datetime) -> tuple[str, datetime] | None:
    """`(period_key, referencia)` de la semana cerrada que a `user` le falta recibir, o `None` si no hay nada que
    mandar todavía (Fase 44): antes del lunes 07:00 en su zona (D44-4), si ya se le generó (D44-1) o
    si se registró cuando esa semana ya había cerrado (D44-6)."""
    tz = get_zoneinfo(user.timezone)
    inicio_semana_actual, _ = limites_semana(ahora, tz)
    lunes = dia_local(inicio_semana_actual, tz)
    local = ahora.astimezone(tz)
    if local.date() == lunes and local.hour < HORA_ENVIO:
        return None
    if user.created_at is not None and dia_local(user.created_at, tz) >= lunes:
        return None
    # Un día antes del lunes local cae siempre en la semana cerrada; restar 7 días a `ahora` son 168 h
    # exactas y se corre de semana con el cambio de horario de verano.
    referencia = inicio_semana_actual - timedelta(days=1)
    period_key = _period_key(dia_local(referencia, tz))
    # `>=` y no `==`: al mudarse a una zona más al oeste la semana cerrada puede retroceder, y esa ya
    # se mandó. El formato de ancho fijo ordena bien como texto.
    if user.last_weekly_summary_period is not None and user.last_weekly_summary_period >= period_key:
        return None
    return period_key, referencia


def run_weekly_summary_job() -> None:
    """Entry point del scheduler — abre su propia sesión (no hay request HTTP del que
    tomarla, a diferencia del motor de alertas de Fase 13). Query batch (no loop de N+1)
    y commit por usuario dentro del loop: un fallo a mitad no revierte ni bloquea a los
    usuarios ya procesados (Decisión 14.4.3).

    Corre al arrancar el backend y cada hora (Fase 44, D44-3): a quien le falte el resumen de la
    semana cerrada se lo manda, sin importar a qué hora se encendió el equipo; a los demás no les
    hace nada (`semana_pendiente`).

    **Resume la semana que CERRÓ, no la que arranca** (Fase 33 §B1, QA-037): la referencia es el
    domingo anterior al lunes local en curso. `build_weekly_summary` no cambia de
    contrato ("la semana ISO que contiene la fecha dada").

    Ojo con el `except Exception` de abajo: se traga cualquier fallo —incluido un
    `ValueError` de la guarda de `build_weekly_summary` (B2), que solo loguea y sigue. Un error
    de contrato en esa llamada se manifiesta como "no llegó ningún aviso", sin error
    visible para el usuario.
    """
    db = SessionLocal()
    try:
        ahora = datetime.now(UTC)
        usuarios = (
            db.query(models.User)
            .filter(models.User.weekly_summary_enabled.is_(True), models.User.deleted_at.is_(None))
            .all()
        )
        for user in usuarios:
            try:
                pendiente = semana_pendiente(user, ahora)
                if pendiente is None:
                    continue
                period_key, referencia = pendiente
                try:
                    run_weekly_summary_for_user(db, user, referencia)
                except IntegrityError:
                    # El aviso ya existía (Decisión 14.1.2) pero faltaba la marca: se guarda sola,
                    # para no reintentarlo cada hora (D44-5).
                    db.rollback()
                    user.last_weekly_summary_period = period_key
                    db.commit()
            except Exception:
                db.rollback()
                logger.exception("Error al generar el resumen semanal del usuario %s", user.id)
    finally:
        db.close()
