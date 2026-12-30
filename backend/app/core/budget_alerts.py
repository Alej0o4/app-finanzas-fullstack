"""Motor de evaluación de umbrales de presupuesto (Fase 13 §13.3).

Se invoca después de confirmar el movimiento contable de una transacción de tipo
"expense" (crear o actualizar). Reutiliza exactamente el mismo cálculo de `spent` que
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
from app.core.notification_dispatch import crear_y_enviar_notificacion
from app.core.periods import dia_local, rango_mes
from app.models import models

logger = logging.getLogger(__name__)

# (umbral %, tipo de aviso, plantilla de título). Orden deliberado: 100 antes que 80 —
# si una sola transacción cruza ambos umbrales de una pasada, se notifica el más grave
# y el `break` del loop evita el ruido de dos avisos simultáneos (Decisión 13.3.2).
THRESHOLDS = [
    (100, "budget_threshold_100", "Superaste tu presupuesto de {category}"),
    (80, "budget_threshold_80", "Vas en el 80% de tu presupuesto de {category}"),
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
    # El rango lo acota `core/periods.rango_mes` (Fase 31, B6): techo "ahora" en el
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
    mitad de camino (p. ej. el `IntegrityError` del índice único de `notifications` bajo
    carrera) deja la sesión en estado de transacción abortada, y una evaluación posterior en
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
    category_id: int,
    month: int,
    year: int,
    tz: ZoneInfo,
    background_tasks: BackgroundTasks,
) -> None:
    """Evalúa si el gasto de (usuario, categoría, período) cruzó un umbral y, de ser así,
    persiste el aviso en `notifications` (una sola vez por umbral y período — Decisión
    13.3.2: unicidad garantizada por índice único parcial, no solo por este chequeo)."""
    # Decisión 13.3.3 (hallazgo 6): si el usuario registra un gasto el primer día de un
    # mes nuevo antes de abrir el dashboard, la fila recurrente de ese mes no existe —
    # sin este paso el aviso de ese mes nunca se dispararía hasta visitar el dashboard.
    #
    # Fase 29 (Decisión B5, hallazgo H2) acota el paso a períodos >= mes actual (en la zona del usuario, Fase 34). Antes
    # se llamaba siempre, y como esta función se dispara con la fecha de la transacción,
    # un gasto cargado con fecha atrasada clonaba la plantilla recurrente en un mes ya
    # cerrado (incluso tomando una plantilla de un mes posterior) y podía disparar avisos
    # de umbrales de un mes que ya terminó. Con el guard, mirar el histórico ya no crea
    # presupuestos retroactivos. Cambio de comportamiento aceptado: un gasto con fecha
    # atrasada en un mes cerrado ya no crea el presupuesto recurrente de ese mes ni avisa
    # sus umbrales; los presupuestos que YA existían en ese mes siguen evaluándose igual
    # (el `if` solo envuelve la generación, no el chequeo de filas de abajo).
    hoy = dia_local(datetime.now(UTC), tz)
    if (year, month) >= (hoy.year, hoy.month):
        ensure_recurring_budgets_for_period(db, user_id, month, year)

    presupuestos = (
        db.query(models.Budget)
        .filter(
            models.Budget.user_id == user_id,
            models.Budget.category_id == category_id,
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
        porcentaje = float(gastado / presupuesto.amount_limit) * 100

        for umbral, tipo, plantilla_titulo in THRESHOLDS:
            if porcentaje < umbral:
                continue
            ya_existe = (
                db.query(models.Notification)
                .filter(models.Notification.budget_id == presupuesto.id, models.Notification.type == tipo)
                .first()
            )
            if ya_existe:
                break  # este umbral ya se avisó en este período — tampoco evaluar los menores
            _crear_notificacion(db, presupuesto, tipo, plantilla_titulo, porcentaje, background_tasks)
            break  # si ya cruzó el 100%, no evaluar también el 80% en la misma pasada


def _crear_notificacion(
    db: Session,
    presupuesto: models.Budget,
    tipo: str,
    plantilla_titulo: str,
    porcentaje: float,
    background_tasks: BackgroundTasks,
) -> models.Notification:
    """Persiste el aviso en la bandeja in-app y agenda el push sobre la misma fila.

    La persistencia y el push viven en `app.core.notification_dispatch` (Decisión
    14.2.1, compartido con el resumen semanal de Fase 14). Un fallo aquí es un fallo
    del motor — el caller lo envuelve en su propio try/except (Decisión 13.3.4) y la
    transacción contable ya fue confirmada antes."""
    nombre_categoria = presupuesto.category.name if presupuesto.category else "sin categoría"
    titulo = plantilla_titulo.format(category=nombre_categoria)
    body = (
        f"Ya vas por el {porcentaje:.0f}% del presupuesto de {nombre_categoria} "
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
