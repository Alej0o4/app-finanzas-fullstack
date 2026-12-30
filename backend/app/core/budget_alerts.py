"""Motor de evaluación de umbrales de presupuesto (Fase 13 §13.3).

Se invoca después de confirmar el movimiento contable de una transacción de tipo
"expense" (crear o actualizar) y, cada hora, para el mes en curso (`run_budget_alerts_job`, Fase 57). Reutiliza exactamente el mismo cálculo de `spent` que
`dashboard.obtener_progreso_presupuestos` (agrupado por currency, Fase 11 §11.1) para
no reintroducir el bug de mezclar monedas que ya se corrigió una vez ahí.
"""

import logging
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import NamedTuple
from zoneinfo import ZoneInfo

from fastapi import BackgroundTasks
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.core.budget_recurrence import ensure_recurring_budgets_for_period
from app.core.database import SessionLocal
from app.core.notification_dispatch import crear_y_enviar_notificacion
from app.core.periods import dia_local, rango_mes
from app.core.timezones import get_zoneinfo
from app.models import models

logger = logging.getLogger(__name__)

# (umbral %, tipo de aviso, plantilla de título). Orden deliberado: 100 antes que 80 —
# si una sola transacción cruza ambos umbrales de una pasada, se notifica el más grave
# y el `break` del loop evita el ruido de dos avisos simultáneos (Decisión 13.3.2).
THRESHOLDS = [
    (100, "budget_threshold_100", "Superaste tu presupuesto de {category}"),
    (80, "budget_threshold_80", "Vas en el 80% de tu presupuesto de {category}"),
]

MESES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]


class GastoDelPeriodo(NamedTuple):
    cuenta: Decimal  # lo que consume el presupuesto: el gasto menos lo que pagaron los sobres
    con_sobres: Decimal


SIN_GASTO = GastoDelPeriodo(Decimal("0.00"), Decimal("0.00"))


def spent_por_categoria_y_moneda(
    db: Session, user_id: int, category_ids: list[int], month: int, year: int, tz: ZoneInfo
) -> dict[tuple[int, str], GastoDelPeriodo]:
    """Gasto del período agrupado por `(category_id, currency)` — Fase 11 §11.1.

    Separa lo que cuenta para el presupuesto de lo que cubrieron los sobres (Fase 53, D53-1).

    Fuente única de "cuánto gasté" para presupuestos: lo usa tanto
    `dashboard.obtener_progreso_presupuestos` (lectura) como
    `evaluate_budget_thresholds_for_category` (escritura de avisos). El motor de
    alertas NO recalcula el gasto de otra forma para no divergir del dashboard.
    """
    # El rango lo acota `core/periods.rango_mes` (Fase 31, B6): techo al final de hoy en el
    # mes en curso (para que una transacción con fecha futura del mismo mes no cuente
    # como "ya gastado" acá, mientras category-distribution/cashflow-series sí la
    # acotan a `hoy` — Fase 11 §11.4/Fase 17 §17.1.3) y mes completo (límite superior
    # EXCLUSIVO: el primer día del mes siguiente) en cualquier otro período, incluido
    # un mes FUTURO: los presupuestos anticipados (creados para el próximo período, ver
    # test_two_budgets_same_category_different_currencies_evaluate_own_spent_by_currency)
    # se evalúan completos desde que existen. Esa semántica de mes futuro es
    # obligatoria y es la razón por la que `rango_mes` no valida nada.
    primer_dia, limite = rango_mes(year, month, datetime.now(UTC), tz)

    clave = (models.Transaction.category_id, models.Transaction.currency)
    del_periodo = (
        models.Transaction.user_id == user_id,
        models.Transaction.type == "expense",
        models.Transaction.category_id.in_(category_ids),
        models.Transaction.date >= primer_dia,
        models.Transaction.date < limite,
    )
    gastado = db.query(*clave, func.sum(models.Transaction.amount)).filter(*del_periodo).group_by(*clave).all()
    # Lo que puso el sobre en cada gasto es el neto de sus entradas; tras desvincularlo es 0 (Fase 36).
    # Se topa en el monto del gasto: antes de la Fase 56, bajarlo con el sobre archivado no tocaba el libro,
    # y ese exceso descontaría de los demás gastos de la categoría.
    aplicado = -func.sum(models.FundEntry.amount)
    por_gasto = (
        db.query(
            *clave,
            case((aplicado > models.Transaction.amount, models.Transaction.amount), else_=aplicado).label("cubierto"),
        )
        .select_from(models.FundEntry)
        .join(models.Transaction, models.Transaction.id == models.FundEntry.transaction_id)
        .filter(*del_periodo)
        .group_by(models.Transaction.id, *clave, models.Transaction.amount)
        .all()
    )
    por_clave: dict[tuple[int, str], Decimal] = defaultdict(lambda: Decimal("0.00"))
    for categoria, moneda, cubierto in por_gasto:
        por_clave[(categoria, moneda)] += cubierto
    return {
        (categoria, moneda): GastoDelPeriodo(total - sobres, sobres)
        for categoria, moneda, total in gastado
        for sobres in [por_clave[(categoria, moneda)]]
    }


def _spent_for_budget(db: Session, presupuesto: models.Budget, tz: ZoneInfo) -> Decimal:
    """`spent` del presupuesto filtrado por su propia moneda (hallazgo 5 del spec).

    Dos presupuestos de la misma categoría en monedas distintas evalúan cada uno con
    su propio `spent` — la agrupación por `(category_id, currency)` de
    `spent_por_categoria_y_moneda` ya separa las monedas; aquí se descarta la que no
    corresponde al presupuesto.
    """
    spent_map = spent_por_categoria_y_moneda(
        db, presupuesto.user_id, [presupuesto.category_id], presupuesto.month, presupuesto.year, tz
    )
    return spent_map.get((presupuesto.category_id, presupuesto.currency), SIN_GASTO).cuenta


def evaluate_budget_thresholds_safely(
    db: Session,
    user_id: int,
    category_id: int,
    fecha: datetime,
    contexto: str,
    tz: ZoneInfo,
    background_tasks: BackgroundTasks,
) -> None:
    """Envuelve `evaluate_budget_thresholds_for_category` en su propio try/except + rollback
    (Decisión 13.3.4): un fallo del motor nunca debe tumbar el request que ya confirmó el
    movimiento contable. El rollback es necesario, no cosmético — sin él, una excepción a
    mitad de camino deja la sesión en estado de transacción abortada, y una evaluación posterior en
    el mismo request (la categoría de origen tras reclasificar un gasto) fallaría también.
    Único punto de llamada al motor desde los routers — evita que crear/actualizar
    transacción diverjan en cómo manejan sus propios fallos."""
    try:
        # Fase 34 B8b/B9b: el período es el mes de `fecha` EN LA ZONA del usuario.
        dia = dia_local(fecha, tz)
        evaluate_budget_thresholds_for_category(db, user_id, category_id, dia.month, dia.year, tz, background_tasks)
    except Exception:
        db.rollback()
        logger.exception("Error al evaluar umbrales de presupuesto (%s)", contexto)


def evaluate_budget_thresholds_for_category(
    db: Session,
    user_id: int,
    category_id: int | None,
    month: int,
    year: int,
    tz: ZoneInfo,
    background_tasks: BackgroundTasks | None,
) -> None:
    """Evalúa si el gasto de (usuario, categoría, período) cruzó un umbral y, de ser así, crea el aviso, una
    sola vez por umbral mientras el presupuesto no cambie (D57-4). `category_id=None` evalúa todas las
    categorías del período."""
    # Decisión 13.3.3: un gasto del día 1 antes de abrir el dashboard necesita que la fila recurrente del mes
    # exista. En un mes cerrado no genera nada (D57-11), pero los presupuestos que ya existían sí se evalúan.
    ensure_recurring_budgets_for_period(db, user_id, month, year, tz)

    presupuestos = (
        db.query(models.Budget)
        .filter(
            models.Budget.user_id == user_id,
            category_id is None or models.Budget.category_id == category_id,
            models.Budget.month == month,
            models.Budget.year == year,
        )
        .all()  # Fase 17 §17.2.2: con `currency` en el índice único puede haber más de un
        # presupuesto por (categoría, período) — evaluar umbrales para CADA uno (antes
        # `.first()` dejaba al segundo en silencio, sin aviso de 80% ni de 100%).
    )
    for presupuesto in presupuestos:
        if presupuesto.amount_limit <= 0:
            continue  # sin presupuesto válido para esta categoría/período, nada que evaluar

        gastado = _spent_for_budget(db, presupuesto, tz)  # mismo query pattern que dashboard.py
        porcentaje = gastado * 100 / presupuesto.amount_limit

        for umbral, tipo, plantilla_titulo in THRESHOLDS:
            if porcentaje < umbral:
                continue
            if _marcar_avisado(db, presupuesto, umbral):
                _crear_notificacion(db, presupuesto, tipo, plantilla_titulo, porcentaje, tz, background_tasks)
            break  # avisado ahora o antes: tampoco evaluar los umbrales menores


def _marcar_avisado(db: Session, presupuesto: models.Budget, umbral: int) -> bool:
    """Marca el umbral si nadie lo marcó antes. No comitea: lo hace `_crear_notificacion` con el aviso. Es un
    `UPDATE` condicionado porque el job y un gasto pueden evaluar a la vez, o el dueño cambiar el presupuesto
    entre medias: solo uno avisa, y nunca con datos viejos (D57-10)."""
    marcadas = (
        db.query(models.Budget)
        .filter(
            models.Budget.id == presupuesto.id,
            models.Budget.alerted_threshold < umbral,
            models.Budget.amount_limit == presupuesto.amount_limit,
            models.Budget.category_id == presupuesto.category_id,
            models.Budget.currency == presupuesto.currency,
            models.Budget.month == presupuesto.month,
            models.Budget.year == presupuesto.year,
            models.Budget.deleted_at.is_(None),
        )
        .update({"alerted_threshold": umbral}, synchronize_session=False)
    )
    return marcadas == 1


def run_budget_alerts_job() -> None:
    """Reevalúa los presupuestos del mes en curso de cada usuario (D57-5, D57-13): un gasto registrado con fecha
    futura no cuenta hasta su día, y entonces nadie escribe nada que dispare el aviso. Corre al arrancar y
    cada hora; el fallo de un usuario no detiene a los demás."""
    db = SessionLocal()
    try:
        usuarios = db.query(models.User.id, models.User.timezone).filter(models.User.deleted_at.is_(None)).all()
        for user_id, zona in usuarios:
            try:
                tz = get_zoneinfo(zona)
                hoy = dia_local(datetime.now(UTC), tz)
                evaluate_budget_thresholds_for_category(db, user_id, None, hoy.month, hoy.year, tz, None)
            except Exception:
                db.rollback()
                logger.exception("Error al reevaluar los presupuestos del usuario %s", user_id)
    finally:
        db.close()


def _crear_notificacion(
    db: Session,
    presupuesto: models.Budget,
    tipo: str,
    plantilla_titulo: str,
    porcentaje: Decimal,
    tz: ZoneInfo,
    background_tasks: BackgroundTasks | None,
) -> models.Notification:
    """Persiste el aviso en la bandeja in-app y agenda el push sobre la misma fila.

    La persistencia y el push viven en `app.core.notification_dispatch` (Decisión
    14.2.1, compartido con el resumen semanal de Fase 14). Un fallo aquí es un fallo
    del motor — el caller lo envuelve en su propio try/except (Decisión 13.3.4) y la
    transacción contable ya fue confirmada antes."""
    nombre_categoria = presupuesto.category.name if presupuesto.category else "sin categoría"
    hoy = dia_local(datetime.now(UTC), tz)
    if (presupuesto.year, presupuesto.month) != (hoy.year, hoy.month):
        nombre_categoria += f" de {MESES[presupuesto.month - 1]}"
        if presupuesto.year != hoy.year:
            nombre_categoria += f" de {presupuesto.year}"
    titulo = plantilla_titulo.format(category=nombre_categoria)
    # Truncado: con 99,6 % gastado, "vas por el 100%" sería falso (D57-6).
    body = (
        f"Ya vas por el {int(porcentaje)}% del presupuesto de {nombre_categoria} "
        f"(límite {presupuesto.amount_limit:,.2f} {presupuesto.currency})."
    )
    return crear_y_enviar_notificacion(
        db,
        user_id=presupuesto.user_id,
        type=tipo,
        title=titulo,
        body=body,
        budget_id=presupuesto.id,
        background_tasks=background_tasks,
    )
