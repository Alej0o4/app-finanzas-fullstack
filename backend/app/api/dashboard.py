import logging
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from app.core.budget_alerts import spent_por_categoria_y_moneda
from app.core.budget_recurrence import ensure_recurring_budgets_for_period
from app.core.database import get_db
from app.core.exceptions import CategoryNotFoundError, InternalServerError, NotFoundError
from app.core.periods import (
    RANGO_DESC,
    dia_local,
    primer_dia_del_mes,
    rango_dias,
    rango_mes,
    resolver_mes,
    resolver_rango,
    sumar_meses,
)
from app.core.security import get_current_user
from app.core.timezones import get_zoneinfo
from app.models import models
from app.schemas import schemas
from app.services import cdt as cdt_service
from app.services import funds as funds_service
from app.services import recurring as recurring_service

router = APIRouter()
logger = logging.getLogger(__name__)


def _first_transaction_month(db: Session, user_id: int, tz: ZoneInfo) -> str | None:
    """Mes (en la zona `tz` del usuario, Fase 34 B8) `"YYYY-MM"` de la transacción más antigua del usuario, o `None`.

    Es el límite inferior del `◀` del dashboard, que gobierna la página entera, así que
    va sobre **todas** las cuentas y no solo las destacadas (las barras, los presupuestos
    y la lista de transacciones usan todas). El filtro global de borrado lógico de
    `core/database.py` ya lo aplica a este agregado del ORM, igual que al resto de las
    queries del módulo.
    """
    min_date = db.query(func.min(models.Transaction.date)).filter(models.Transaction.user_id == user_id).scalar()
    if min_date is None:
        return None
    # `func.min` devuelve tz-aware en Postgres y naive (UTC) en SQLite; `dia_local` lee el
    # naive como UTC y convierte a la zona del usuario.
    min_date = dia_local(min_date, tz)
    return f"{min_date.year:04d}-{min_date.month:02d}"


def _monedas_con_gasto(db: Session, user_id: int, inicio: datetime, limite: datetime) -> list[str]:
    """Monedas distintas con gasto (`type == "expense"`) en el rango dado, sobre TODAS las
    cuentas del usuario (B7).

    Universo deliberadamente distinto al de `monthly_expense_by_currency`: aquel solo
    suma las cuentas destacadas y alimenta la tarjeta de flujo (Q16, sin cambios); este
    alimenta los chips de moneda de "Gastos por categoría", y las barras que el chip
    filtra sí cuentan todas las cuentas. Tomar las monedas del agregado destacado dejaría
    sin chip justamente el caso que motivó la fase: una cuenta USD creada después del
    onboarding no genera su chip, aunque las barras tengan datos en USD.
    """
    return [
        fila[0]
        for fila in db.query(models.Transaction.currency)
        .filter(
            models.Transaction.user_id == user_id,
            models.Transaction.type == "expense",
            models.Transaction.date >= inicio,
            models.Transaction.date < limite,
        )
        .distinct()
        .all()
    ]


@router.get("/summary", response_model=schemas.DashboardSummary)
def obtener_resumen(
    year: int | None = Query(
        None, description="Año del mes a consultar (zona del usuario); enviar junto a `month`, o ninguno"
    ),
    month: int | None = Query(
        None, description="Mes a consultar entre 1 y 12 (zona del usuario); enviar junto a `year`, o ninguno"
    ),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Sin `year`/`month` el período es el mes actual UTC: el dashboard de siempre no
    # cambia (User Story 47). Cualquier período inválido o futuro es un 422 de
    # `core/periods.resolver_mes`, no una respuesta silenciosa.
    tz = get_zoneinfo(current_user.timezone)
    ahora = datetime.now(UTC)
    year, month, es_mes_actual = resolver_mes(year, month, ahora, tz)
    preferred_currency = current_user.preferred_currency or "COP"

    # Contar cuentas destacadas
    highlighted_count = (
        db.query(models.Account)
        .filter(
            models.Account.user_id == current_user.id,
            models.Account.highlighted == True,  # noqa: E712
        )
        .count()
    )

    # Si hay destacadas, filtrar por ellas; si no, usar todas
    account_filter = [models.Account.user_id == current_user.id]
    if highlighted_count > 0:
        account_filter.append(models.Account.highlighted == True)  # noqa: E712

    # Agrupar saldos de cuentas por moneda
    balances_rows = (
        db.query(
            models.Account.currency,
            func.sum(models.Account.balance).label("total"),
        )
        .filter(
            *account_filter,
        )
        .group_by(models.Account.currency)
        .all()
    )

    # El rango del mes lo acota `core/periods.rango_mes` (Fase 31, B6): el límite
    # superior real de "este mes" es hoy, no el fin de calendario — de lo contrario una
    # transacción con fecha futura (mismo mes) cuenta como "ya gastado/recibido" aquí
    # pero queda afuera de category-distribution/cashflow-series, que sí acotan a `hoy`
    # (Fase 11 §11.4/Fase 17 §17.1.3). Para un mes ya cerrado el límite superior es
    # EXCLUSIVO: el primer día del mes siguiente — por eso las comparaciones de abajo
    # son `<`, no `<=` (QA-019: un `<=` contra "el último día a las 23:59:59" perdía
    # cualquier instante con fracción de segundo después de esa marca).
    primer_dia, limite_gasto = rango_mes(year, month, ahora, tz)

    # Transacciones del mes solo de cuentas destacadas (o todas si no hay)
    tx_account_ids = db.query(models.Account.id).filter(*account_filter).subquery()

    # Ingresos del mes agrupados por moneda
    income_rows = (
        db.query(
            models.Transaction.currency,
            func.sum(models.Transaction.amount).label("total"),
        )
        .filter(
            models.Transaction.user_id == current_user.id,
            models.Transaction.type == "income",
            models.Transaction.account_id.in_(tx_account_ids),
            models.Transaction.date >= primer_dia,
            models.Transaction.date < limite_gasto,
        )
        .group_by(models.Transaction.currency)
        .all()
    )

    # Gastos del mes agrupados por moneda
    expense_rows = (
        db.query(
            models.Transaction.currency,
            func.sum(models.Transaction.amount).label("total"),
        )
        .filter(
            models.Transaction.user_id == current_user.id,
            models.Transaction.type == "expense",
            models.Transaction.account_id.in_(tx_account_ids),
            models.Transaction.date >= primer_dia,
            models.Transaction.date < limite_gasto,
        )
        .group_by(models.Transaction.currency)
        .all()
    )

    # Fase 36 (D9): de ese gasto del mes, cuánto fue planeado (pagado con un sobre) — monto total
    # de las transacciones enlazadas, mismo universo de cuentas y mismo rango que `expense_rows`.
    # Es un desglose: no cambia ninguna cifra de gasto (D1).
    planned_rows = (
        db.query(
            models.Transaction.currency,
            func.sum(models.Transaction.amount).label("total"),
        )
        .filter(
            models.Transaction.user_id == current_user.id,
            models.Transaction.type == "expense",
            models.Transaction.account_id.in_(tx_account_ids),
            models.Transaction.date >= primer_dia,
            models.Transaction.date < limite_gasto,
            models.Transaction.id.in_(funds_service.ids_transacciones_enlazadas(db, current_user.id)),
        )
        .group_by(models.Transaction.currency)
        .all()
    )

    # Ordenar: moneda preferida primero, luego alfabético
    def sort_key(currency: str) -> tuple[int, str]:
        return (0 if currency == preferred_currency else 1, currency)

    balances = [{"currency": r.currency, "total": r.total} for r in balances_rows]
    income = [{"currency": r.currency, "total": r.total} for r in income_rows]
    expense = [{"currency": r.currency, "total": r.total} for r in expense_rows]

    balances.sort(key=lambda x: sort_key(x["currency"]))
    income.sort(key=lambda x: sort_key(x["currency"]))
    expense.sort(key=lambda x: sort_key(x["currency"]))
    planned = sorted(
        ({"currency": r.currency, "total": r.total} for r in planned_rows), key=lambda x: sort_key(x["currency"])
    )

    expense_currencies = _monedas_con_gasto(db, current_user.id, primer_dia, limite_gasto)
    expense_currencies.sort(key=sort_key)

    # Gasto del mes en la moneda preferida — el mismo criterio de las dos ramas de abajo
    # (y de Fase 11 §11.3): las demás monedas se ignoran, no se convierten.
    gasto_moneda_preferida = next(
        (item["total"] for item in expense if item["currency"] == preferred_currency),
        Decimal("0.00"),
    )

    # Tarjeta de flujo (Fase 11 §11.3 + Fase 29 B2, reescrita en Fase 31 B9, Q9/Q14): el
    # balance es SIEMPRE ingreso real menos gasto real en la moneda preferida, igual en
    # el mes en curso que en un mes cerrado, desde las mismas filas agrupadas de arriba.
    # NUNCA None (User Story 12/34): sin filas vale 0.00, y puede ser negativo (a
    # principio de mes, antes de cobrar — es un dato, no un error). `monthly_income`
    # (el ingreso DECLARADO por el usuario) ya NO participa de este cálculo — queda
    # como referencia visual del frontend ("esperado"), nunca como sustituto del gasto
    # real. `monthly_flow_basis` se conserva por compatibilidad de contrato pero ya
    # siempre vale "actual" (ver `schemas/dashboard.py`, campo `deprecated`).
    ingreso_real = next(
        (item["total"] for item in income if item["currency"] == preferred_currency),
        Decimal("0.00"),
    )
    monthly_flow_balance = ingreso_real - gasto_moneda_preferida
    # Fase 47 (D47-17): tasa de ahorro del mes.
    savings_rate = (
        float((monthly_flow_balance / ingreso_real * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        if ingreso_real > 0
        else None
    )

    # Fase 35 (B11, D1): disponible real. Foto de HOY sobre TODAS las cuentas y los sobres
    # activos; no depende del mes consultado ni de las cuentas destacadas.
    disponibilidad = funds_service.disponibilidad(db, current_user.id, preferred_currency)

    # Fase 46 (D46-1): lo que queda del disponible real tras los recurrentes que faltan este mes.
    por_pagar = recurring_service.por_pagar_este_mes(db, current_user, ahora)
    pendientes = [
        {"currency": f["currency"], "total": por_pagar.get(f["currency"], Decimal("0.00"))}
        for f in disponibilidad["free_to_spend"]
    ]
    libre = [
        {"currency": f["currency"], "total": f["total"] - p["total"]}
        for f, p in zip(disponibilidad["free_to_spend"], pendientes, strict=True)
    ]

    # Fase 38 (D5): patrimonio = cuentas + CDT vigentes. Solo suma campos nuevos.
    patrimonio = cdt_service.patrimonio(db, current_user, ahora, preferred_currency, disponibilidad["accounts_total"])

    return {
        **disponibilidad,
        **patrimonio,
        "pending_recurring": pendientes,
        "free_this_month": libre,
        "balances": balances,
        "monthly_income_by_currency": income,
        "monthly_expense_by_currency": expense,
        "planned_expense": planned,
        "monthly_flow_balance": monthly_flow_balance,
        "savings_rate": savings_rate,
        "monthly_flow_basis": "actual",
        "first_transaction_month": _first_transaction_month(db, current_user.id, tz),
        "expense_currencies": expense_currencies,
    }


@router.get("/budgets-progress", response_model=list[schemas.BudgetProgress])
def obtener_progreso_presupuestos(
    year: int | None = Query(
        None, description="Año del mes a consultar (zona del usuario); enviar junto a `month`, o ninguno"
    ),
    month: int | None = Query(
        None, description="Mes a consultar entre 1 y 12 (zona del usuario); enviar junto a `year`, o ninguno"
    ),
    currency: str | None = Query(None, description="Si se pasa, solo devuelve presupuestos en esa moneda"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    tz = get_zoneinfo(current_user.timezone)
    year, month, es_mes_actual = resolver_mes(year, month, datetime.now(UTC), tz)

    # El dashboard es la página de aterrizaje: genera aquí los presupuestos recurrentes
    # del mes en curso antes de consultarlos (Fase 8 §3, Decisión 3.1). Fase 29 (B3) lo
    # acota al mes en curso: revisar el histórico tiene que mostrar los presupuestos que
    # existían, no los que la plantilla recurrente habría generado retroactivamente
    # (User Story 18). El `if` envuelve la llamada y no filtra resultados después porque
    # `ensure_recurring_budgets_for_period` hace su propio `db.commit()`.
    if es_mes_actual:
        ensure_recurring_budgets_for_period(db, current_user.id, month, year)

    presupuestos = (
        db.query(models.Budget)
        .filter(models.Budget.user_id == current_user.id, models.Budget.month == month, models.Budget.year == year)
        .all()
    )

    if not presupuestos:
        return []

    category_ids = [p.category_id for p in presupuestos]

    # Fase 13 §13.3: el cálculo de `spent` agrupado por (category_id, currency) vive en
    # `app/core/budget_alerts.py` y lo comparten el dashboard y el motor de alertas —
    # "cuánto gasté" no puede divergir entre la vista y el aviso (Fase 11 §11.1). Usa el
    # período RESUELTO, no el mes en curso: en un mes cerrado el gasto de ese mes es
    # completo, sin el techo de `hoy` que sí aplica al mes actual.
    spent_map = spent_por_categoria_y_moneda(db, current_user.id, category_ids, month, year, tz)

    categorias = db.query(models.Category).filter(models.Category.id.in_(category_ids)).all()
    cat_info_map: dict[int, tuple[str, str | None]] = {c.id: (c.name, c.icon) for c in categorias}

    progreso_lista = []
    for presupuesto in presupuestos:
        gastado = spent_map.get((presupuesto.category_id, presupuesto.currency), Decimal("0.00"))
        porcentaje = float(gastado / presupuesto.amount_limit) * 100 if presupuesto.amount_limit > 0 else 0
        cat_name, cat_icon = cat_info_map.get(presupuesto.category_id, ("Desconocida", None))
        progreso_lista.append(
            {
                "budget_id": presupuesto.id,
                "category_id": presupuesto.category_id,
                "category_name": cat_name,
                "category_icon": cat_icon,
                "amount_limit": presupuesto.amount_limit,
                "spent": gastado,
                "remaining": presupuesto.amount_limit - gastado,
                "percentage": round(porcentaje, 2),
                "currency": presupuesto.currency,
            }
        )

    # Fase 17 §17.2.3 (Decisión P4): el filtro por moneda se aplica sobre la lista YA
    # calculada — no recalcula `spent` ni toca la query SQL (el `spent` de cada fila
    # sigue siendo el agregado de todas las cuentas del usuario en esa moneda).
    if currency is not None:
        progreso_lista = [p for p in progreso_lista if p["currency"] == currency]
    return progreso_lista


@router.get("/cashflow-series", response_model=schemas.CashflowSeries)
def obtener_serie_flujo_caja(
    start_date: str = Query(..., description=RANGO_DESC),
    end_date: str = Query(..., description=RANGO_DESC),
    period: str = Query("day", pattern="^(day|month)$", description="Agrupar por 'day' o 'month'"),
    currency: str | None = Query(None, description="Moneda a filtrar; por defecto la preferida del usuario"),
    account_id: int | None = Query(None, description="Filtra a las transacciones de una sola cuenta"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Mismo patrón de ownership que category-distribution (Fase 17 §17.1.3): 404 si la
    # cuenta no existe o no es del usuario, nunca 403.
    if account_id is not None:
        cuenta = (
            db.query(models.Account)
            .filter(models.Account.id == account_id, models.Account.user_id == current_user.id)
            .first()
        )
        if not cuenta:
            raise NotFoundError("La cuenta no existe o no tienes permisos.")

    filtro_moneda = currency or current_user.preferred_currency or "COP"
    tz = get_zoneinfo(current_user.timezone)
    inicio, fin = resolver_rango(start_date, end_date, tz)
    try:
        dialect = db.bind.dialect.name
        if dialect == "postgresql":
            # Fase 34 B8c/H6: agrupar por el día/mes LOCAL del usuario. `to_char(timestamptz)`
            # usa la zona de la sesión (forzada a UTC, QA-022), así que la zona va explícita
            # con `timezone(<tz>, col)` (= `col AT TIME ZONE <tz>`).
            pg_fmt = "YYYY-MM" if period == "month" else "YYYY-MM-DD"
            fecha_local = func.timezone(tz.key, models.Transaction.date)
            date_label = func.to_char(fecha_local, pg_fmt).label("date_label")
        else:
            # SQLite (opt-in offline): `strftime` no tiene zonas, el bucket es SOLO UTC.
            fmt = "%Y-%m" if period == "month" else "%Y-%m-%d"
            date_label = func.strftime(fmt, models.Transaction.date).label("date_label")

        filtros = [
            models.Transaction.user_id == current_user.id,
            models.Transaction.currency == filtro_moneda,
            models.Transaction.date >= inicio,
            models.Transaction.date < fin,
        ]
        if account_id is not None:
            filtros.append(models.Transaction.account_id == account_id)

        rows = (
            db.query(
                date_label,
                func.sum(
                    case((models.Transaction.type == "income", models.Transaction.amount), else_=Decimal("0.00"))
                ).label("income"),
                func.sum(
                    case((models.Transaction.type == "expense", models.Transaction.amount), else_=Decimal("0.00"))
                ).label("expense"),
            )
            .filter(*filtros)
            .group_by(date_label)
            .order_by(date_label)
            .all()
        )

        buckets = [
            {
                "date_label": r.date_label,
                "income": r.income or Decimal("0.00"),
                "expense": r.expense or Decimal("0.00"),
                "net": (r.income or Decimal("0.00")) - (r.expense or Decimal("0.00")),
            }
            for r in rows
        ]

        # Totales calculados en Python sobre las filas ya agrupadas (misma suma, sin
        # segunda query). Así los totales son por construcción la suma de los buckets
        # con los mismos filtros, y el invariante con category-distribution (H4) no
        # depende de mantener dos consultas alineadas.
        total_income = sum((b["income"] for b in buckets), Decimal("0.00"))
        total_expense = sum((b["expense"] for b in buckets), Decimal("0.00"))
        net = total_income - total_expense

        # Fase 36 (D9): parte del gasto del período que fue planeada (pagada con un sobre), con
        # los mismos filtros que `total_expense`. Desglose: no altera `total_expense` ni `net`.
        planned_expense = db.query(func.sum(models.Transaction.amount)).filter(
            *filtros,
            models.Transaction.type == "expense",
            models.Transaction.id.in_(funds_service.ids_transacciones_enlazadas(db, current_user.id)),
        ).scalar() or Decimal("0.00")

        return {
            "buckets": buckets,
            "total_income": total_income,
            "total_expense": total_expense,
            "planned_expense": planned_expense,
            "net": net,
        }
    except Exception:
        logger.exception("Error in cashflow-series")
        raise InternalServerError("Error al obtener serie de flujo de caja") from None


@router.get("/category-distribution", response_model=list[schemas.CategoryDistributionData])
def obtener_distribucion_categorias(
    start_date: str = Query(..., description=RANGO_DESC),
    end_date: str = Query(..., description=RANGO_DESC),
    type: str = Query("expense", pattern="^(income|expense)$", description="Filtrar por tipo de transacción"),
    neto: bool = Query(False, description="Si es True, calcula gasto neto (expense - income) por categoría"),
    currency: str | None = Query(None, description="Moneda a filtrar; por defecto la preferida del usuario"),
    account_id: int | None = Query(None, description="Filtra a las transacciones de una sola cuenta"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Fase 17 §17.1.3: `account_id` requiere que la cuenta exista y pertenezca al
    # usuario — método de 404 idéntico al de accounts.py (nunca 403).
    if account_id is not None:
        cuenta = (
            db.query(models.Account)
            .filter(models.Account.id == account_id, models.Account.user_id == current_user.id)
            .first()
        )
        if not cuenta:
            raise NotFoundError("La cuenta no existe o no tienes permisos.")

    filtro_moneda = currency or current_user.preferred_currency or "COP"
    inicio, fin = resolver_rango(start_date, end_date, get_zoneinfo(current_user.timezone))
    filtros = [
        models.Transaction.user_id == current_user.id,
        models.Transaction.currency == filtro_moneda,
        models.Transaction.date >= inicio,
        models.Transaction.date < fin,
    ]
    if account_id is not None:
        # `currency` y `account_id` son ortogonales: filtrar por cuenta NO deriva su
        # moneda — el caller pasa `currency=account.currency` explícitamente si quiere
        # ambos (Decisión 17.1.3).
        filtros.append(models.Transaction.account_id == account_id)

    if neto:
        sum_expense = func.sum(case((models.Transaction.type == "expense", models.Transaction.amount), else_=0))
        sum_income = func.sum(case((models.Transaction.type == "income", models.Transaction.amount), else_=0))
        net_total = sum_expense - sum_income

        rows = (
            db.query(
                models.Transaction.category_id,
                models.Category.name,
                models.Category.icon,  # 🆕 Fase 24 §24.4 — mismo campo que BudgetProgress
                net_total.label("total"),
            )
            .join(models.Category, models.Category.id == models.Transaction.category_id)
            .filter(*filtros)
            .group_by(
                models.Transaction.category_id,
                models.Category.name,
                models.Category.icon,  # 🆕 Fase 24 §24.4
            )
            .having(net_total > 0)
            .order_by(net_total.desc())
            .all()
        )
    else:
        rows = (
            db.query(
                models.Transaction.category_id,
                models.Category.name,
                models.Category.icon,  # 🆕 Fase 24 §24.4 — mismo campo que BudgetProgress
                func.sum(models.Transaction.amount).label("total"),
            )
            .join(models.Category, models.Category.id == models.Transaction.category_id)
            .filter(*filtros, models.Transaction.type == type)
            .group_by(
                models.Transaction.category_id,
                models.Category.name,
                models.Category.icon,  # 🆕 Fase 24 §24.4
            )
            .order_by(func.sum(models.Transaction.amount).desc())
            .all()
        )

    # Fase 45 (D45-5): cada fila trae cuánto suman las que le siguen, para que una lista recortada
    # muestre "otras categorías" sin sumar en el cliente.
    resto = sum((Decimal(r.total) for r in rows), Decimal("0.00"))
    distribucion = []
    for r in rows:
        resto -= Decimal(r.total)
        distribucion.append(
            {
                "category_id": r.category_id,
                "category_name": r.name,
                "category_icon": r.icon,
                "total": r.total,
                "rest_total": resto,
            }
        )
    return distribucion


MESES_VENTANA_PROMEDIO = 6


@router.get("/category-monthly-average", response_model=schemas.CategoryMonthlyAverage)
def obtener_promedio_mensual_categoria(
    category_id: int = Query(...),
    period_start: str = Query(
        ...,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
        description="Día `YYYY-MM-DD` (zona del usuario) del inicio del período visto",
    ),
    type: str = Query("expense", pattern="^(income|expense)$", description="Filtrar por tipo de transacción"),
    neto: bool = Query(False, description="Si es True, mide gasto neto (expense - income), como category-distribution"),
    currency: str | None = Query(None, description="Moneda a filtrar; por defecto la preferida del usuario"),
    account_id: int | None = Query(None, description="Filtra a las transacciones de una sola cuenta"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Fase 42 (D42-1): promedio mensual de una categoría en los hasta 6 meses calendario
    completos anteriores al mes que contiene `period_start` (ese mes no entra)."""
    categoria = (
        db.query(models.Category)
        .filter(
            models.Category.id == category_id,
            or_(models.Category.user_id.is_(None), models.Category.user_id == current_user.id),
        )
        .first()
    )
    if not categoria:
        raise CategoryNotFoundError()
    if account_id is not None:
        cuenta = (
            db.query(models.Account)
            .filter(models.Account.id == account_id, models.Account.user_id == current_user.id)
            .first()
        )
        if not cuenta:
            raise NotFoundError("La cuenta no existe o no tienes permisos.")

    filtro_moneda = currency or current_user.preferred_currency or "COP"
    tz = get_zoneinfo(current_user.timezone)
    # `resolver_rango` valida el día (422 de dominio) y lo ancla a la zona del usuario.
    inicio_visto, _ = resolver_rango(period_start, None, tz)
    mes_visto = primer_dia_del_mes(dia_local(inicio_visto, tz))
    inicio_ventana_dia = sumar_meses(mes_visto, -MESES_VENTANA_PROMEDIO)
    ventana_ini, ventana_fin = rango_dias(inicio_ventana_dia, mes_visto - timedelta(days=1), tz)

    filtros = [
        models.Transaction.user_id == current_user.id,
        models.Transaction.currency == filtro_moneda,
        models.Transaction.category_id == category_id,
        models.Transaction.date < ventana_fin,
    ]
    if account_id is not None:
        filtros.append(models.Transaction.account_id == account_id)
    if not neto:
        filtros.append(models.Transaction.type == type)

    primero = db.query(func.min(models.Transaction.date)).filter(*filtros).scalar()
    if primero is None:
        return {"category_id": category_id, "average": None, "months": 0}

    primer_mes = primer_dia_del_mes(dia_local(primero, tz))
    if primer_mes <= inicio_ventana_dia:
        meses = MESES_VENTANA_PROMEDIO
    else:
        meses = max(1, (mes_visto.year - primer_mes.year) * 12 + mes_visto.month - primer_mes.month)

    if neto:
        valor = case(
            (models.Transaction.type == "expense", models.Transaction.amount),
            else_=-models.Transaction.amount,
        )
    else:
        valor = models.Transaction.amount
    suma = db.query(func.sum(valor)).filter(*filtros, models.Transaction.date >= ventana_ini).scalar() or Decimal(
        "0.00"
    )
    return {
        "category_id": category_id,
        "average": (Decimal(suma) / meses).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "months": meses,
    }
