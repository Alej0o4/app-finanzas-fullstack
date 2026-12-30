"""Sobres virtuales y disponible real (Fase 35, docs/specs/fase_35_spec.md).

Un sobre es una capa de asignación sobre una cuenta: dinero comprometido pero no gastado. No
mueve dinero ni toca `Account.balance`/`ledger.py`; su saldo es `SUM(fund_entries.amount)`.
Todo cálculo financiero vive acá (el frontend solo presenta).

Dos mitades: funciones **puras** arriba (fechas ya resueltas a `date` en la zona del usuario,
sin leer el reloj ni construir `datetime` naive — `core/periods.py` es el único dueño de esa
aritmética) y la lógica con DB abajo.
"""

import hashlib
from datetime import date, datetime
from decimal import ROUND_CEILING, ROUND_DOWN, ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AccountNotFoundError, ConflictError, NotFoundError, ValidationError
from app.core.periods import dia_local, mediodia_local, rango_mes
from app.core.timezones import get_zoneinfo
from app.models import models
from app.services.ownership import obtener_propio

CENTAVO = Decimal("0.01")
MESES_PROMEDIO = 3  # D3: meses completos que promedian el gasto del fondo de emergencia
PAGADO_DESDE = Decimal("0.80")  # D56-4: parte de la meta que hay que gastar para darlo por pagado
KINDS_META_FIJA = {"annual_expense", "goal"}
_NOTA_LIBERADO = "Queda libre en la cuenta: el sobre estaba archivado"
_MSG_NO_EXISTE = "El sobre no existe o no tienes permisos."
_MSG_INGRESO_NO_EXISTE = "El ingreso no existe o no tienes permisos."
_MSG_CUENTA_A_CREDITO = (
    "Esta cuenta respalda un fondo de emergencia, que solo cuenta dinero disponible. "
    "Mueve el fondo a otra cuenta antes de pasarla a tarjeta de crédito."
)
_MSG_DESARCHIVAR_CREDITO = (
    "La cuenta de este fondo de emergencia ahora es una tarjeta de crédito, que no cuenta como dinero disponible. "
    "Crea un fondo nuevo en otra cuenta."
)
_MSG_EMERGENCIA_CREDITO = (
    "El fondo de emergencia solo cuenta dinero líquido: no se puede respaldar con una tarjeta de crédito."
)


# --------------------------------------------------------------------------------------
# Funciones puras
# --------------------------------------------------------------------------------------
def meses_restantes(objetivo: date | None, hoy: date) -> int | None:
    """Meses calendario entre el mes de `hoy` y el de `objetivo` (D2). `None` sin fecha; `0` si
    la fecha ya pasó; mínimo 1 si no (el mes en curso cuenta como un mes para aportar)."""
    if objetivo is None:
        return None
    if objetivo < hoy:
        return 0
    return max(1, (objetivo.year - hoy.year) * 12 + (objetivo.month - hoy.month))


def aporte_requerido(restante: Decimal | None, meses: int | None) -> Decimal | None:
    """`restante / meses` redondeado hacia arriba al centavo (D2). `None` sin fecha o sin nada
    por aportar. Con la fecha vencida (`meses == 0`) se pide todo lo que falta."""
    if restante is None or meses is None or restante <= 0:
        return None
    return (restante / max(meses, 1)).quantize(CENTAVO, rounding=ROUND_CEILING)


def proxima_cuota(restante: Decimal | None, meses: int | None) -> Decimal | None:
    """Cuota del mes siguiente (A2): lo que falta repartido en los meses que quedan después de
    este, hacia arriba al centavo. `None` sin fecha, sin nada por aportar o en el último mes
    (o con la fecha vencida), donde no hay "mes siguiente"."""
    if restante is None or meses is None or restante <= 0 or meses <= 1:
        return None
    return aporte_requerido(restante, meses - 1)


def cuota_fija(aporte: Decimal, aportado: Decimal, restante: Decimal | None) -> Decimal | None:
    """Lo que falta este mes de un aporte mensual fijo (Fase 47 D47-3), topado por lo que falta para
    la meta (`None` = sin meta calculable, sin tope). `None` si no hay nada que aportar."""
    falta = aporte - aportado
    if restante is not None:
        falta = min(falta, restante)
    return falta if falta > 0 else None


def aportado_en_el_mes(movimientos: list[Decimal]) -> Decimal:
    """Lo aportado este mes que sigue en el sobre (D56-6), con los movimientos manuales del mes en
    orden. Un retiro descuenta primero lo aportado antes en el mes; lo demás sale de ahorro de meses
    anteriores y no cuenta."""
    aportado = Decimal("0.00")
    for monto in movimientos:
        aportado = max(aportado + monto, Decimal("0.00"))
    return aportado


def ciclo_pagado(movimientos: list[tuple[Decimal, Decimal | None]], meta: Decimal | None) -> bool:
    """Si el sobre está "pagado": en 0 y con gastos por al menos el 80 % de la meta en el ciclo actual
    (D56-4, D56-9). `movimientos` en orden: `(cambio en el saldo, monto del gasto)`, con `None` en los
    manuales. El primer aporte después de quedar pagado empieza un ciclo nuevo, salvo que se retire entero
    antes de gastar. Sin meta calculable basta con que esté en 0 y tenga gastos."""
    saldo = gastado = Decimal("0.00")
    pagado = recien_abierto = False
    for cambio, gasto in movimientos:
        saldo += cambio
        # Un saldo que no llega a ser positivo es un gasto que se corrigió después de este aporte: el libro lo
        # muestra en su fecha original, y el aporte solo lo está cubriendo.
        if pagado and gasto is None and cambio > 0 and saldo > 0:
            pagado, recien_abierto, gastado = False, True, Decimal("0.00")
        elif gasto is not None:
            recien_abierto = False
            gastado += gasto
        elif recien_abierto and saldo <= 0:
            pagado, recien_abierto = True, False
        # Un ciclo pagado lo sigue estando aunque lleguen más gastos; solo lo cierra un aporte.
        pagado = pagado or (saldo <= 0 and gastado > 0 and (meta is None or gastado >= meta * PAGADO_DESDE))
    return pagado and saldo == 0


def prioridad_reparto(sobre: dict) -> tuple:
    """Orden del reparto de un ingreso (D47-10): emergencia, con fecha (la más cercana primero),
    sin fecha."""
    if sobre["kind"] == "emergency":
        return (0, date.min, sobre["id"])
    if sobre["target_date"] is not None:
        return (1, sobre["target_date"], sobre["id"])
    return (2, date.min, sobre["id"])


def asignar(ingreso: Decimal, cuotas: list[Decimal]) -> list[Decimal]:
    """Reparte `ingreso` entre `cuotas` en orden, hasta agotarlo (D47-10)."""
    montos = []
    for cuota in cuotas:
        monto = min(cuota, ingreso)
        montos.append(monto)
        ingreso -= monto
    return montos


def ritmo(saldo: Decimal, meta: Decimal | None, creado: date, objetivo: date | None, hoy: date) -> str | None:
    """`completed` / `on_track` / `behind` / `None` (D2). Ritmo lineal por días desde el día de
    creación hasta el objetivo; sin meta o sin fecha no hay ritmo que medir."""
    if meta is None:
        return None
    if saldo >= meta:
        return "completed"
    if objetivo is None:
        return None
    if hoy >= objetivo or objetivo <= creado:
        return "behind"
    fraccion = Decimal((hoy - creado).days) / Decimal((objetivo - creado).days)
    fraccion = min(max(fraccion, Decimal(0)), Decimal(1))
    esperado = (meta * fraccion).quantize(CENTAVO, rounding=ROUND_DOWN)
    return "behind" if saldo < esperado else "on_track"


def progreso(saldo: Decimal, meta: Decimal | None) -> float | None:
    """Porcentaje 0-100 (capado) de la meta cubierto por el saldo."""
    if meta is None or meta <= 0:
        return None
    return float(min(max(saldo / meta * 100, Decimal(0)), Decimal(100)).quantize(Decimal("0.1")))


def meta_efectiva(target_amount: Decimal | None, target_months: int | None, promedio: Decimal | None) -> Decimal | None:
    """Meta fija, o `target_months x promedio` (D3); `None` si no hay promedio."""
    if target_amount is not None:
        return target_amount
    if target_months is None or promedio is None:
        return None
    return (promedio * target_months).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def runway(saldo: Decimal, promedio: Decimal | None) -> Decimal | None:
    """Meses que cubre el saldo con el gasto promedio, a un decimal."""
    if promedio is None or promedio <= 0:
        return None
    return (saldo / promedio).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def monto_a_aplicar(gasto: Decimal, saldo: Decimal) -> Decimal:
    """Cuánto de un gasto enlazado sale del sobre (Fase 36 D3): `min(gasto, saldo)`. Lo que
    excede el saldo cae como gasto normal; un saldo en 0 (o negativo) no aplica nada."""
    return min(gasto, max(saldo, Decimal("0.00")))


def delta_reajuste(aplicado_actual: Decimal, gasto_nuevo: Decimal, saldo: Decimal) -> Decimal:
    """Diferencia a mover del sobre al editar el monto de un gasto enlazado (Fase 36 D5).
    Positivo = el sobre paga más; negativo = se devuelve. El tope de D3 se calcula sobre lo que
    el sobre tendría sin este gasto (`saldo + aplicado_actual`)."""
    return monto_a_aplicar(gasto_nuevo, saldo + aplicado_actual) - aplicado_actual


# --------------------------------------------------------------------------------------
# Consultas
# --------------------------------------------------------------------------------------
def _saldos(db: Session, fund_ids: list[int]) -> dict[int, Decimal]:
    if not fund_ids:
        return {}
    filas = (
        db.query(models.FundEntry.fund_id, func.sum(models.FundEntry.amount))
        .filter(models.FundEntry.fund_id.in_(fund_ids))
        .group_by(models.FundEntry.fund_id)
        .all()
    )
    return {fund_id: total for fund_id, total in filas}


def _aportados_del_periodo(db: Session, fund_ids: list[int], periodo: str) -> dict[int, Decimal]:
    """`aportado_en_el_mes` de cada sobre en el período `YYYY-MM` dado. Solo cuentan los aportes y retiros
    manuales (D56-1): ni los gastos pagados con el sobre ni los ajustes."""
    if not fund_ids:
        return {}
    filas = (
        db.query(models.FundEntry.fund_id, models.FundEntry.amount)
        .filter(
            models.FundEntry.fund_id.in_(fund_ids),
            models.FundEntry.period == periodo,
            models.FundEntry.transaction_id.is_(None),
            models.FundEntry.type != "adjustment",
        )
        .order_by(models.FundEntry.occurred_at, models.FundEntry.id)
        .all()
    )
    movimientos: dict[int, list[Decimal]] = {}
    for fund_id, monto in filas:
        movimientos.setdefault(fund_id, []).append(monto)
    return {fund_id: aportado_en_el_mes(montos) for fund_id, montos in movimientos.items()}


def _enlaces(
    db: Session, fund_ids: list[int] | None = None, tx_ids: list[int] | None = None, user_id: int | None = None
):
    """Subconsulta `(tx_id, fund_id, neto)` de las transacciones enlazadas a un sobre (Fase 36
    D13): un enlace es una suma neta NEGATIVA de las entradas con ese `transaction_id` (una
    desvinculación deja suma 0). El monto aplicado es `-neto`."""
    # Se agrupa por (transacción, sobre): si el gasto cambió de sobre, el viejo queda en neto 0
    # (devolución) y solo el nuevo sobrevive al HAVING, así hay a lo sumo una fila por transacción.
    consulta = db.query(
        models.FundEntry.transaction_id.label("tx_id"),
        models.FundEntry.fund_id.label("fund_id"),
        func.sum(models.FundEntry.amount).label("neto"),
    ).filter(models.FundEntry.transaction_id.isnot(None))
    if fund_ids is not None:
        consulta = consulta.filter(models.FundEntry.fund_id.in_(fund_ids))
    if tx_ids is not None:
        consulta = consulta.filter(models.FundEntry.transaction_id.in_(tx_ids))
    if user_id is not None:
        consulta = consulta.filter(models.FundEntry.user_id == user_id)  # acota el agregado a los datos del usuario
    return (
        consulta.group_by(models.FundEntry.transaction_id, models.FundEntry.fund_id)
        .having(func.sum(models.FundEntry.amount) < 0)
        .subquery()
    )


def ids_transacciones_enlazadas(db: Session, user_id: int):
    """`SELECT tx_id` de todas las transacciones enlazadas, para `IN (...)` en otras consultas
    (planeado del dashboard D9)."""
    return select(_enlaces(db, user_id=user_id).c.tx_id)


def vinculos(db: Session, tx_ids: list[int]) -> dict[int, tuple[int, Decimal]]:
    """`{tx_id: (fund_id, monto_aplicado)}` de las transacciones enlazadas, en una sola consulta."""
    if not tx_ids:
        return {}
    enlaces = _enlaces(db, tx_ids=tx_ids)
    return {fila.tx_id: (fila.fund_id, -fila.neto) for fila in db.query(enlaces).all()}


def _resumen_enlazados(db: Session, fund_ids: list[int]) -> dict[int, tuple[int, Decimal]]:
    """`{fund_id: (cantidad, monto total de las transacciones vivas enlazadas)}` (D12)."""
    if not fund_ids:
        return {}
    enlaces = _enlaces(db, fund_ids=fund_ids)
    filas = (
        db.query(enlaces.c.fund_id, func.count(), func.sum(models.Transaction.amount))
        .join(models.Transaction, models.Transaction.id == enlaces.c.tx_id)
        .filter(models.Transaction.deleted_at.is_(None))
        .group_by(enlaces.c.fund_id)
        .all()
    )
    return {fund_id: (cantidad, total) for fund_id, cantidad, total in filas}


def _movimientos_del_ciclo(db: Session, fund_ids: list[int]) -> dict[int, list[tuple[Decimal, Decimal | None]]]:
    """Los movimientos de cada sobre para `ciclo_pagado`. Cada gasto vivo entra una sola vez, donde se enlazó
    por primera vez, con su monto y su parte aplicada de hoy (D56-10); uno borrado o desvinculado no entra."""
    if not fund_ids:
        return {}
    enlaces = _enlaces(db, fund_ids=fund_ids)
    gastos = {
        (fila.fund_id, fila.tx_id): (fila.neto, fila.amount)
        for fila in db.query(enlaces.c.fund_id, enlaces.c.tx_id, enlaces.c.neto, models.Transaction.amount)
        .join(models.Transaction, models.Transaction.id == enlaces.c.tx_id)
        .filter(models.Transaction.deleted_at.is_(None))
        .all()
    }
    entradas = (
        db.query(models.FundEntry.fund_id, models.FundEntry.transaction_id, models.FundEntry.amount)
        .filter(models.FundEntry.fund_id.in_(fund_ids))
        .order_by(models.FundEntry.occurred_at, models.FundEntry.id)
        .all()
    )
    movimientos: dict[int, list[tuple[Decimal, Decimal | None]]] = {}
    for fund_id, tx_id, monto in entradas:
        movimiento = (monto, None) if tx_id is None else gastos.pop((fund_id, tx_id), None)
        if movimiento is not None:
            movimientos.setdefault(fund_id, []).append(movimiento)
    return movimientos


def _gastos_enlazados(db: Session, fund_id: int, limite: int = 50) -> list[dict]:
    """Los gastos pagados con el sobre, los más recientes primero (detalle del sobre, D9)."""
    enlaces = _enlaces(db, fund_ids=[fund_id])
    filas = (
        db.query(models.Transaction, enlaces.c.neto, models.Category.name)
        .join(enlaces, enlaces.c.tx_id == models.Transaction.id)
        .outerjoin(models.Category, models.Category.id == models.Transaction.category_id)
        .filter(models.Transaction.deleted_at.is_(None))
        .order_by(models.Transaction.date.desc(), models.Transaction.id.desc())
        .limit(limite)
        .all()
    )
    return [
        {
            "transaction_id": tx.id,
            "amount": tx.amount,
            "applied_amount": -neto,
            "date": tx.date,
            "description": tx.description,
            "category_name": categoria,
        }
        for tx, neto, categoria in filas
    ]


def promedio_gasto_mensual(db: Session, user_id: int, moneda: str, ahora: datetime, tz: ZoneInfo) -> Decimal | None:
    """Gasto promedio mensual en `moneda` de los hasta 3 meses completos anteriores al actual
    (zona del usuario), sobre todas las cuentas. Solo cuentan los meses desde el de la primera
    transacción del usuario (D3); sin ninguno, o sin gasto, devuelve `None`."""
    primera = db.query(func.min(models.Transaction.date)).filter(models.Transaction.user_id == user_id).scalar()
    if primera is None:
        return None
    primera = dia_local(primera, tz)
    hoy = dia_local(ahora, tz)
    meses: list[tuple[int, int]] = []
    y, m = hoy.year, hoy.month
    for _ in range(MESES_PROMEDIO):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        if (y, m) >= (primera.year, primera.month):
            meses.append((y, m))
    if not meses:
        return None
    meses.sort()
    inicio = rango_mes(*meses[0], ahora, tz)[0]
    fin = rango_mes(*meses[-1], ahora, tz)[1]
    # D56-3: lo que cubrió un sobre ya estaba provisionado, no es gasto "normal"; el resto sí. Se topa con el
    # monto porque un gasto rebajado antes de la Fase 56 con el sobre archivado pudo quedar con más aplicado.
    enlaces = _enlaces(db, user_id=user_id)
    cubierto = func.coalesce(-enlaces.c.neto, 0)
    propio = case((cubierto < models.Transaction.amount, models.Transaction.amount - cubierto), else_=0)
    total = (
        db.query(func.sum(propio))
        .outerjoin(enlaces, enlaces.c.tx_id == models.Transaction.id)
        .filter(
            models.Transaction.user_id == user_id,
            models.Transaction.type == "expense",
            models.Transaction.currency == moneda,
            models.Transaction.date >= inicio,
            models.Transaction.date < fin,
        )
        .scalar()
    ) or Decimal("0.00")
    if total <= 0:
        return None
    return (total / len(meses)).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _respuesta(
    fund: models.Fund,
    saldo: Decimal,
    faltante: Decimal,
    promedio: Decimal | None,
    hoy: date,
    tz: ZoneInfo,
    aportado: Decimal = Decimal("0.00"),
) -> dict:
    meta = meta_efectiva(fund.target_amount, fund.target_months, promedio)
    objetivo = dia_local(fund.target_date, tz) if fund.target_date else None
    restante = max(meta - saldo, Decimal("0.00")) if meta is not None else None
    meses = meses_restantes(objetivo, hoy)
    # Aporte sugerido de ESTE mes: el plan se calcula con el saldo sin lo aportado en el mes, y se le
    # resta eso mismo, así llega a 0 cuando cumples la cuota y no empuja a sobre-aportar. Lo gastado
    # o retirado se reparte entre los meses que quedan (D56-7). Si no hay nada que aportar, `None`.
    restante_inicio = max(meta - (saldo - aportado), Decimal("0.00")) if meta is not None else None
    cuota = aporte_requerido(restante_inicio, meses)
    sugerido = max(cuota - aportado, Decimal("0.00")) if cuota is not None else None
    if sugerido is not None and sugerido <= 0:
        sugerido = None
    proxima = proxima_cuota(restante, meses)
    if fund.monthly_contribution is not None:  # Fase 47: excluyente con la fecha objetivo
        sugerido = cuota_fija(fund.monthly_contribution, aportado, restante)
        proxima = cuota_fija(fund.monthly_contribution, Decimal("0.00"), restante)
    es_emergencia = fund.kind == "emergency"
    return {
        "id": fund.id,
        "name": fund.name,
        "kind": fund.kind,
        "status": fund.status,
        "account_id": fund.account_id,
        "currency": fund.currency,
        "balance": saldo,
        "target_amount": meta,
        "target_months": fund.target_months,
        "target_date": objetivo,
        "monthly_contribution": fund.monthly_contribution,
        "progress_pct": progreso(saldo, meta),
        "remaining": restante,
        "months_remaining": meses,
        "required_contribution": sugerido if restante or restante is None else None,
        "next_month_contribution": proxima,
        "pace": ritmo(saldo, meta, dia_local(fund.created_at, tz), objetivo, hoy) if fund.created_at else None,
        "monthly_expense_avg": promedio if es_emergencia else None,
        "runway_months": runway(saldo, promedio) if es_emergencia else None,
        "backing_shortfall": faltante,
        "created_at": fund.created_at,
    }


def _construir(db: Session, user: models.User, fondos: list[models.Fund], ahora: datetime) -> list[dict]:
    """Respuestas de `fondos` con sus métricas. `backing_shortfall` (D4) se calcula contra TODOS
    los sobres activos de cada cuenta, no solo los listados."""
    tz = get_zoneinfo(user.timezone)
    hoy = dia_local(ahora, tz)
    cuentas_ids = {f.account_id for f in fondos}
    activos = (
        db.query(models.Fund)
        .filter(models.Fund.user_id == user.id, models.Fund.status == "active", models.Fund.account_id.in_(cuentas_ids))
        .all()
        if cuentas_ids
        else []
    )
    ids = {f.id for f in fondos} | {f.id for f in activos}
    saldos = _saldos(db, list(ids))
    periodo = f"{hoy.year:04d}-{hoy.month:02d}"
    aportados = _aportados_del_periodo(db, [f.id for f in fondos], periodo)
    apartado: dict[int, Decimal] = {}
    for f in activos:
        apartado[f.account_id] = apartado.get(f.account_id, Decimal("0.00")) + saldos.get(f.id, Decimal("0.00"))
    cuentas = (
        {
            a.id: a.balance
            for a in db.query(models.Account)
            .filter(models.Account.user_id == user.id, models.Account.id.in_(cuentas_ids))
            .all()
        }
        if cuentas_ids
        else {}
    )
    enlazados = _resumen_enlazados(db, [f.id for f in fondos])
    # Con aporte mensual nunca está "pagado": si se vacía, hay que reponerlo (D47-5).
    candidatos = [
        f.id
        for f in fondos
        if f.status == "active" and f.monthly_contribution is None and f.id in enlazados and not saldos.get(f.id)
    ]
    ciclos = _movimientos_del_ciclo(db, candidatos)
    promedios: dict[str, Decimal | None] = {}
    respuestas = []
    for f in fondos:
        if f.kind == "emergency" and f.currency not in promedios:
            promedios[f.currency] = promedio_gasto_mensual(db, user.id, f.currency, ahora, tz)
        # El faltante nunca excede lo apartado: una cuenta con saldo negativo (p. ej. una
        # tarjeta) sin nada apartado en ella no tiene sobres "sin respaldo".
        reservado = apartado.get(f.account_id, Decimal("0.00"))
        faltante = min(reservado, max(reservado - cuentas.get(f.account_id, Decimal("0.00")), 0))
        if f.status != "active":
            faltante = Decimal("0.00")  # un archivado no aparta nada: no está "sin respaldo"
        respuestas.append(
            _respuesta(
                f,
                saldos.get(f.id, Decimal("0.00")),
                Decimal(faltante).quantize(CENTAVO),
                promedios.get(f.currency),
                hoy,
                tz,
                aportados.get(f.id, Decimal("0.00")),
            )
        )
        cantidad, total = enlazados.get(f.id, (0, Decimal("0.00")))
        respuestas[-1]["linked_expenses_count"] = cantidad
        respuestas[-1]["linked_expenses_total"] = total
        respuestas[-1]["is_paid"] = f.id in ciclos and ciclo_pagado(ciclos[f.id], respuestas[-1]["target_amount"])
    return respuestas


def _obtener(db: Session, user_id: int, fund_id: int, *, bloquear: bool = False) -> models.Fund:
    # `bloquear` serializa aportes/retiros concurrentes del mismo sobre (patrón Fase 31).
    return obtener_propio(db, models.Fund, user_id, fund_id, _MSG_NO_EXISTE, bloquear=bloquear)


def _cuenta_del_usuario(db: Session, user_id: int, account_id: int) -> models.Account:
    # FOR UPDATE: serializa con `DELETE /accounts/{id}`, que toma el mismo lock (su guard de
    # sobres activos), para que no quede un sobre activo sobre una cuenta borrada.
    cuenta = (
        db.query(models.Account)
        .filter(models.Account.id == account_id, models.Account.user_id == user_id)
        .with_for_update()
        .first()
    )
    if cuenta is None:
        raise AccountNotFoundError()
    return cuenta


# --------------------------------------------------------------------------------------
# Casos de uso
# --------------------------------------------------------------------------------------
def listar(db: Session, user: models.User, ahora: datetime, include_archived: bool = False) -> list[dict]:
    consulta = db.query(models.Fund).filter(models.Fund.user_id == user.id)
    if not include_archived:
        consulta = consulta.filter(models.Fund.status == "active")
    return _construir(db, user, consulta.order_by(models.Fund.id).all(), ahora)


def detalle(db: Session, user: models.User, fund_id: int, ahora: datetime) -> dict:
    fund = _obtener(db, user.id, fund_id)
    respuesta = _construir(db, user, [fund], ahora)[0]
    respuesta["entries"] = (
        db.query(models.FundEntry)
        .filter(models.FundEntry.fund_id == fund.id)
        .order_by(models.FundEntry.occurred_at.desc(), models.FundEntry.id.desc())
        .limit(50)
        .all()
    )
    respuesta["linked_expenses"] = _gastos_enlazados(db, fund.id)
    return respuesta


def _validar_cuenta_para_tipo(kind: str, cuenta: models.Account) -> None:
    """El fondo de emergencia solo cuenta dinero líquido (BUSINESS_RULES): una cuenta `credit`
    es deuda, no liquidez, y el sobre quedaría "sin respaldo" de forma permanente."""
    if kind == "emergency" and cuenta.type == "credit":
        raise ValidationError(_MSG_EMERGENCIA_CREDITO)


def validar_paso_a_credito(db: Session, account_id: int) -> None:
    """Una cuenta con un fondo de emergencia activo no puede pasar a `credit` (QA-066). El archivado no lo
    impide: se valida al desarchivarlo. El caller ya tiene el lock de la cuenta."""
    activo = (
        db.query(models.Fund.id)
        .filter(models.Fund.account_id == account_id, models.Fund.kind == "emergency", models.Fund.status == "active")
        .first()
    )
    if activo is not None:
        raise ValidationError(_MSG_CUENTA_A_CREDITO)


def _validar_fecha_objetivo(objetivo: date, hoy: date) -> None:
    if objetivo < hoy:
        raise ValidationError("La fecha objetivo no puede ser anterior a hoy.")


def _validar_aporte_sin_fecha(aporte: Decimal | None, objetivo: date | datetime | None) -> None:
    if aporte is not None and objetivo is not None:
        raise ValidationError("Un sobre lleva fecha objetivo o aporte mensual, no los dos.")


def crear(db: Session, user: models.User, datos, ahora: datetime) -> dict:
    tz = get_zoneinfo(user.timezone)
    _validar_aporte_sin_fecha(datos.monthly_contribution, datos.target_date)
    cuenta = _cuenta_del_usuario(db, user.id, datos.account_id)
    _validar_cuenta_para_tipo(datos.kind.value, cuenta)
    if datos.target_date is not None:
        _validar_fecha_objetivo(datos.target_date, dia_local(ahora, tz))
    fund = models.Fund(
        user_id=user.id,
        account_id=cuenta.id,
        name=datos.name,
        kind=datos.kind.value,
        currency=cuenta.currency,
        target_amount=datos.target_amount,
        target_months=datos.target_months,
        target_date=mediodia_local(datos.target_date, tz) if datos.target_date else None,
        monthly_contribution=datos.monthly_contribution,
        status="active",
    )
    db.add(fund)
    db.commit()
    db.refresh(fund)
    return _construir(db, user, [fund], ahora)[0]


def actualizar(db: Session, user: models.User, fund_id: int, datos, ahora: datetime) -> dict:
    tz = get_zoneinfo(user.timezone)
    fund = _obtener(db, user.id, fund_id, bloquear=True)
    if fund.status != "active":
        raise ConflictError("Desarchiva el sobre para editarlo.")
    enviados = datos.model_fields_set

    if "name" in enviados and datos.name is not None:
        fund.name = datos.name

    if "account_id" in enviados and datos.account_id is not None and datos.account_id != fund.account_id:
        # Un gasto pagado con el sobre tiene que salir de la cuenta que lo respalda (Fase 36 D15);
        # mover el sobre dejaría gastos enlazados a otra cuenta, y `sincronizar_enlace` seguiría
        # reajustándolos como si nada.
        if _resumen_enlazados(db, [fund.id]).get(fund.id, (0, Decimal("0.00")))[0] > 0:
            raise ConflictError(
                "El sobre tiene gastos pagados con él: desvincúlalos o bórralos antes de cambiar su cuenta."
            )
        # Fase 46 (D46-9): una regla solo se paga con un sobre de su misma cuenta.
        if db.query(models.RecurringRule.id).filter(models.RecurringRule.fund_id == fund.id).first():
            raise ConflictError("El sobre paga reglas recurrentes: quítalo de ellas antes de cambiar su cuenta.")
        cuenta = _cuenta_del_usuario(db, user.id, datos.account_id)
        if cuenta.currency != fund.currency:
            raise ValidationError("La cuenta debe tener la misma moneda del sobre.")
        _validar_cuenta_para_tipo(fund.kind, cuenta)
        fund.account_id = cuenta.id

    # La meta se evalúa como un todo: lo enviado reemplaza a la alternativa (monto XOR meses).
    if "target_amount" in enviados or "target_months" in enviados:
        if "target_amount" in enviados and "target_months" in enviados:
            nuevo_monto, nuevos_meses = datos.target_amount, datos.target_months
        elif "target_amount" in enviados:
            nuevo_monto, nuevos_meses = datos.target_amount, None
        else:
            nuevo_monto, nuevos_meses = None, datos.target_months
        if (nuevo_monto is None) == (nuevos_meses is None):
            raise ValidationError("Indica `target_amount` o `target_months`, uno solo.")
        if nuevos_meses is not None and fund.kind != "emergency":
            raise ValidationError("`target_months` solo aplica al fondo de emergencia.")
        fund.target_amount, fund.target_months = nuevo_monto, nuevos_meses

    if "target_date" in enviados:
        if datos.target_date is None:
            if fund.kind == "annual_expense":
                raise ValidationError("Un gasto anual necesita fecha de vencimiento; no se puede quitar.")
            fund.target_date = None
        else:
            _validar_fecha_objetivo(datos.target_date, dia_local(ahora, tz))
            fund.target_date = mediodia_local(datos.target_date, tz)

    if "monthly_contribution" in enviados:
        fund.monthly_contribution = datos.monthly_contribution
    _validar_aporte_sin_fecha(fund.monthly_contribution, fund.target_date)

    db.commit()
    db.refresh(fund)
    return _construir(db, user, [fund], ahora)[0]


def _saldo_bloqueado(db: Session, fund_id: int) -> Decimal:
    """Saldo leído DESPUÉS de tomar el lock del sobre (misma suma que `_saldos`)."""
    return _saldos(db, [fund_id]).get(fund_id, Decimal("0.00"))


CLAVE_USADA = "Este movimiento ya se registró con otros datos. Revisa el sobre."


def _entrada_manual(
    fund: models.Fund, user: models.User, tipo: str, monto: Decimal, nota: str | None, ahora: datetime
) -> models.FundEntry:
    hoy = dia_local(ahora, get_zoneinfo(user.timezone))
    return models.FundEntry(
        fund_id=fund.id,
        user_id=user.id,
        amount=monto if tipo == "contribution" else -monto,
        type=tipo,
        occurred_at=ahora,
        period=f"{hoy.year:04d}-{hoy.month:02d}",
        note=nota,
    )


def registrar_movimiento(
    db: Session,
    user: models.User,
    fund_id: int,
    tipo: str,
    monto: Decimal,
    nota: str | None,
    ahora: datetime,
    clave: str | None = None,
) -> models.FundEntry:
    """Aporte (`contribution`) o retiro (`withdrawal`). Toma el row-lock del sobre antes de
    leer el saldo, así dos retiros concurrentes no pueden dejarlo en negativo (B6).

    Con `clave` (Fase 53), un reintento devuelve el movimiento original. Se busca con el lock ya
    tomado, para que dos envíos simultáneos no pasen los dos, y antes de validar estado y saldo: el
    primero pudo vaciar el sobre."""
    fund = _obtener(db, user.id, fund_id, bloquear=True)
    if clave:
        previa = (
            db.query(models.FundEntry)
            .filter(models.FundEntry.user_id == user.id, models.FundEntry.idempotency_key == clave)
            .first()
        )
        if previa is not None:
            firmado = monto if tipo == "contribution" else -monto
            if (previa.fund_id, previa.type, previa.amount, previa.note) != (fund.id, tipo, firmado, nota):
                raise ConflictError(CLAVE_USADA)
            return previa
    if fund.status != "active":
        raise ConflictError("El sobre está archivado.")
    if tipo == "withdrawal":
        saldo = _saldo_bloqueado(db, fund.id)
        if monto > saldo:
            raise ValidationError(f"El sobre solo tiene {saldo} apartado.")
    entrada = _entrada_manual(fund, user, tipo, monto, nota, ahora)
    entrada.idempotency_key = clave or None
    db.add(entrada)
    try:
        db.commit()
    except IntegrityError:
        # Misma clave a la vez en otro sobre: el lock no los ordena, el índice único sí.
        db.rollback()
        raise ConflictError(CLAVE_USADA) from None
    db.refresh(entrada)
    return entrada


# --------------------------------------------------------------------------------------
# Reparto de un ingreso, "Págate primero" (Fase 47). Los aportes no guardan el ingreso (D47-14).
# --------------------------------------------------------------------------------------
def _es_repartible(db: Session, user: models.User, tx: models.Transaction, ahora: datetime) -> bool:
    """D47-7: ingreso del mes en curso (zona del usuario) en una categoría de ingreso. En una
    categoría de gasto es un reembolso."""
    if tx.type != "income":
        return False
    tz = get_zoneinfo(user.timezone)
    dia, hoy = dia_local(tx.date, tz), dia_local(ahora, tz)
    if (dia.year, dia.month) != (hoy.year, hoy.month):
        return False
    return db.query(models.Category.type).filter(models.Category.id == tx.category_id).scalar() == "income"


def proponer_reparto(db: Session, user: models.User, transaction_id: int, ahora: datetime) -> dict:
    tx = obtener_propio(db, models.Transaction, user.id, transaction_id, _MSG_INGRESO_NO_EXISTE)
    items: list[dict] = []
    if _es_repartible(db, user, tx, ahora):
        fondos = (
            db.query(models.Fund)
            .filter(
                models.Fund.user_id == user.id,
                models.Fund.account_id == tx.account_id,
                models.Fund.status == "active",
            )
            .all()
        )
        sobres = [s for s in _construir(db, user, fondos, ahora) if s["required_contribution"] and not s["is_paid"]]
        sobres.sort(key=prioridad_reparto)
        montos = asignar(tx.amount, [s["required_contribution"] for s in sobres])
        items = [
            {
                "fund_id": s["id"],
                "name": s["name"],
                "kind": s["kind"],
                "suggested": s["required_contribution"],
                "amount": monto,
            }
            for s, monto in zip(sobres, montos, strict=True)
        ]
    return {"transaction_id": tx.id, "currency": tx.currency, "income": tx.amount, "items": items}


def repartir(
    db: Session, user: models.User, transaction_id: int, items, ahora: datetime, clave: str | None = None
) -> None:
    """Un aporte por sobre, todos o ninguno (D47-12). Locks: transacción → sobres por id (D47-13).
    `clave` (Idempotency-Key) evita aportar dos veces si se reintenta tras perder la respuesta: el
    lock de la transacción serializa los reintentos, así que basta consultarla después de tomarlo."""
    tx = obtener_propio(db, models.Transaction, user.id, transaction_id, _MSG_INGRESO_NO_EXISTE, bloquear=True)
    items = sorted(items, key=lambda i: i.fund_id)
    if clave is not None:
        contenido = f"split:{tx.id}:" + ",".join(f"{i.fund_id}={i.amount:.2f}" for i in items)
        huella = hashlib.sha256(contenido.encode()).hexdigest()
        previa = (
            db.query(models.IdempotencyKey)
            .filter(models.IdempotencyKey.user_id == user.id, models.IdempotencyKey.key == clave)
            .first()
        )
        if previa is not None:
            if previa.request_hash != huella:
                raise ConflictError("Este reparto ya se registró con otros montos. Revisa tus sobres.")
            return
        db.add(models.IdempotencyKey(user_id=user.id, key=clave, request_hash=huella, transaction_id=tx.id))
    if not _es_repartible(db, user, tx, ahora):
        raise ValidationError("Solo se puede repartir un ingreso del mes en curso.")
    if sum((i.amount for i in items), Decimal("0.00")) > tx.amount:
        raise ValidationError("El reparto no puede superar el ingreso.")
    for item in items:
        fund = _obtener(db, user.id, item.fund_id, bloquear=True)
        if fund.status != "active":
            raise ConflictError(f"El sobre «{fund.name}» está archivado.")
        if fund.account_id != tx.account_id:
            raise ValidationError(f"El sobre «{fund.name}» no está en la cuenta de este ingreso.")
        db.add(_entrada_manual(fund, user, "contribution", item.amount, None, ahora))
    db.commit()


def archivar(db: Session, user: models.User, fund_id: int, ahora: datetime) -> dict:
    fund = _obtener(db, user.id, fund_id, bloquear=True)
    if fund.status != "archived":
        if _saldo_bloqueado(db, fund.id) != 0:
            raise ConflictError("Retira el saldo del sobre antes de archivarlo.")
        fund.status = "archived"
        db.commit()
        db.refresh(fund)
    return _construir(db, user, [fund], ahora)[0]


def eliminar(db: Session, user: models.User, fund_id: int) -> None:
    """Borra el sobre y su libro (A1), en cualquier estado y con cualquier saldo. El saldo vuelve
    al disponible porque el sobre deja de contar; `Account.balance` nunca se tocó. Sin
    `ON DELETE CASCADE`: se borran las entradas y luego el sobre en la misma transacción. El
    `FOR UPDATE` serializa contra aportes/retiros: los que esperan el lock ven el sobre borrado
    y responden 404 en vez de dejar entradas huérfanas. Las reglas recurrentes que lo usaban quedan
    sin sobre (Fase 46, D46-9) y se bloquean ANTES que él: confirmar una regla toma regla → sobre."""
    reglas = db.query(models.RecurringRule).filter(
        models.RecurringRule.user_id == user.id, models.RecurringRule.fund_id == fund_id
    )
    reglas.order_by(models.RecurringRule.id).with_for_update().all()
    fund = _obtener(db, user.id, fund_id, bloquear=True)
    reglas.update({models.RecurringRule.fund_id: None}, synchronize_session=False)
    db.query(models.FundEntry).filter(models.FundEntry.fund_id == fund.id).delete(synchronize_session=False)
    db.delete(fund)
    db.commit()


def desarchivar(db: Session, user: models.User, fund_id: int, ahora: datetime) -> dict:
    fund = _obtener(db, user.id, fund_id, bloquear=True)
    if fund.status != "active":
        try:
            cuenta = _cuenta_del_usuario(db, user.id, fund.account_id)  # toma el lock de la cuenta
        except AccountNotFoundError:
            raise ConflictError("La cuenta del sobre ya no existe.") from None
        if cuenta.currency != fund.currency:
            raise ConflictError("La moneda de la cuenta cambió; el sobre ya no coincide con ella.")
        if fund.kind == "emergency" and cuenta.type == "credit":
            raise ValidationError(_MSG_DESARCHIVAR_CREDITO)
        fund.status = "active"
        db.commit()
        db.refresh(fund)
    return _construir(db, user, [fund], ahora)[0]


# --------------------------------------------------------------------------------------
# Gasto contra sobre (Fase 36). Todo corre dentro de la transacción SQL del caller (el router
# de transacciones): estas funciones NO comitean. Orden de locks (D17): transacción -> sobre ->
# cuentas; el sobre se bloquea siempre ANTES de que el caller toque `Account.balance`.
# --------------------------------------------------------------------------------------
def _entrada_de_gasto(
    fund: models.Fund, user: models.User, tx_id: int, tipo: str, monto: Decimal, ahora: datetime
) -> models.FundEntry:
    hoy = dia_local(ahora, get_zoneinfo(user.timezone))
    return models.FundEntry(
        fund_id=fund.id,
        user_id=user.id,
        amount=monto,
        type=tipo,
        occurred_at=ahora,
        period=f"{hoy.year:04d}-{hoy.month:02d}",
        transaction_id=tx_id,
    )


def bloquear_para_gasto(db: Session, user: models.User, fund_id: int, *, account_id: int, tipo: str) -> models.Fund:
    """Valida y bloquea (`FOR UPDATE`) el sobre al que se va a imputar un gasto (D2, D7, D15):
    solo gastos (422), el sobre existe y es del usuario (404), no está archivado (409) y respalda
    la misma cuenta del gasto (422, sin transferencias)."""
    if tipo != "expense":
        raise ValidationError("Solo un gasto se puede pagar con un sobre.")
    fund = _obtener(db, user.id, fund_id, bloquear=True)
    if fund.status != "active":
        raise ConflictError("El sobre está archivado.")
    if fund.account_id != account_id:
        raise ValidationError("El gasto debe salir de la misma cuenta que respalda el sobre.")
    return fund


def bloquear_para_recurrente(db: Session, user: models.User, fund_id: int, *, account_id: int) -> models.Fund | None:
    """Sobre de una regla recurrente al confirmarla (Fase 46, D46-8), bloqueado. `None` si ya no
    puede pagar (archivado o de otra cuenta): el gasto se registra igual, sin enlace."""
    fund = _fondo_del_enlace(db, user, fund_id)
    if fund is None or fund.status != "active" or fund.account_id != account_id:
        return None
    return fund


def saldos_activos(db: Session, user_id: int, fund_ids: set[int]) -> dict[int, Decimal]:
    """Saldo de los sobres activos entre `fund_ids`. Los archivados no salen."""
    if not fund_ids:
        return {}
    activos = db.query(models.Fund.id).filter(
        models.Fund.user_id == user_id, models.Fund.id.in_(fund_ids), models.Fund.status == "active"
    )
    return _saldos(db, [f.id for f in activos])


def aplicar_gasto(
    db: Session, user: models.User, fund: models.Fund, tx_id: int, monto: Decimal, ahora: datetime
) -> Decimal:
    """Imputa el gasto `tx_id` al sobre (ya bloqueado con `bloquear_para_gasto`): aplica
    `min(monto, saldo)` (D3) como un `withdrawal` enlazado (D13). Con saldo 0 no se crea entrada.
    Devuelve lo aplicado."""
    aplicado = monto_a_aplicar(monto, _saldo_bloqueado(db, fund.id))
    if aplicado > 0:
        db.add(_entrada_de_gasto(fund, user, tx_id, "withdrawal", -aplicado, ahora))
        db.flush()
    return aplicado


def _devolver(db: Session, user: models.User, fund: models.Fund, tx_id: int, monto: Decimal, ahora: datetime) -> None:
    """Baja en `monto` lo aplicado a `tx_id`. Un sobre archivado no puede tener saldo, así que ahí otra entrada
    lo saca enseguida: el dinero queda libre en la cuenta (D56-11)."""
    db.add(_entrada_de_gasto(fund, user, tx_id, "adjustment", monto, ahora))
    db.flush()
    if fund.status != "active":
        db.add(_entrada_manual(fund, user, "adjustment", monto, _NOTA_LIBERADO, ahora))
        db.flush()


def _fondo_del_enlace(db: Session, user: models.User, fund_id: int) -> models.Fund | None:
    """El sobre de un enlace existente, bloqueado; `None` si ya no existe (D4)."""
    try:
        return _obtener(db, user.id, fund_id, bloquear=True)
    except NotFoundError:
        return None


def devolver_gasto(
    db: Session,
    user: models.User,
    tx_id: int,
    ahora: datetime,
    *,
    estricto: bool = False,
    vinculo: tuple[int, Decimal] | None = None,
) -> Decimal:
    """Devuelve al sobre lo aplicado a `tx_id` con un `adjustment` positivo (D4). Sin enlace, o
    con el sobre ya borrado, no hace nada. Con el sobre archivado el dinero no vuelve a él sino a la
    cuenta (D56-5); con `estricto` (cambiar/quitar el enlace) es un 409 (D16). `vinculo`
    evita releerlo si el caller ya lo tiene; lo aplicado a una transacción solo cambia bajo el
    lock de esa transacción, que el caller ya tomó."""
    vinculo = vinculo or vinculos(db, [tx_id]).get(tx_id)
    if vinculo is None:
        return Decimal("0.00")
    fund = _fondo_del_enlace(db, user, vinculo[0])
    if fund is None:
        return Decimal("0.00")
    if fund.status != "active" and estricto:
        raise ConflictError("El sobre está archivado; desarchívalo para cambiar el enlace del gasto.")
    aplicado = vinculo[1]
    if aplicado > 0:
        _devolver(db, user, fund, tx_id, aplicado, ahora)
    return aplicado


def reajustar_gasto(
    db: Session,
    user: models.User,
    tx_id: int,
    nuevo_monto: Decimal,
    ahora: datetime,
    *,
    vinculo: tuple[int, Decimal] | None = None,
) -> Decimal:
    """Reajusta lo aplicado a `tx_id` al cambiar su monto (D5) con un `adjustment` por la
    diferencia, topado por el saldo (D3). Un sobre archivado está en 0: subir el gasto no le quita
    nada, y bajarlo libera la diferencia en la cuenta (D56-5). Devuelve lo aplicado tras el reajuste."""
    vinculo = vinculo or vinculos(db, [tx_id]).get(tx_id)
    if vinculo is None:
        return Decimal("0.00")
    fund = _fondo_del_enlace(db, user, vinculo[0])
    if fund is None:
        return vinculo[1]
    aplicado = vinculo[1]
    delta = delta_reajuste(aplicado, nuevo_monto, _saldo_bloqueado(db, fund.id))
    if delta < 0:
        _devolver(db, user, fund, tx_id, -delta, ahora)
    elif delta > 0:
        db.add(_entrada_de_gasto(fund, user, tx_id, "adjustment", -delta, ahora))
        db.flush()
    return aplicado + delta


def sincronizar_enlace(
    db: Session,
    user: models.User,
    tx: models.Transaction,
    *,
    enviado: bool,
    fund_id: int | None,
    cuenta_id: int,
    tipo: str,
    monto: Decimal,
    ahora: datetime,
) -> int | None:
    """Árbol de decisión del `PUT` de una transacción respecto a su sobre (D5, D16). `enviado` dice
    si el body trajo `fund_id` (ausente conserva el enlace, `None` desvincula). `tx` conserva todavía
    los valores previos a la edición; `cuenta_id`, `tipo` y `monto` son los nuevos. Devuelve el sobre
    destino (el pedido o el conservado), `None` si queda sin sobre.

    Solo reajusta si el monto cambió (una edición ajena al monto no vuelve a cobrar al sobre). Si
    el gasto cambia de sobre, ambos se bloquean en orden de id: dos cambios en sentidos opuestos
    no se interbloquean."""
    vinculo = vinculos(db, [tx.id]).get(tx.id)
    actual = vinculo[0] if vinculo else None
    destino = fund_id if enviado else actual
    if actual is not None and destino == actual:
        if tipo != "expense" or cuenta_id != tx.account_id:
            raise ConflictError(
                "Un gasto pagado con un sobre no puede cambiar de cuenta ni pasar a ingreso: "
                "desvincúlalo primero (fund_id: null)."
            )
        if monto != tx.amount:
            reajustar_gasto(db, user, tx.id, monto, ahora, vinculo=vinculo)
        return destino
    if actual is not None and destino is not None:
        for fid in sorted({actual, destino}):  # lock de ambos sobres en orden de id
            _fondo_del_enlace(db, user, fid)
    if actual is not None:
        devolver_gasto(db, user, tx.id, ahora, estricto=True, vinculo=vinculo)
    if destino is not None:
        fondo = bloquear_para_gasto(db, user, destino, account_id=cuenta_id, tipo=tipo)
        aplicar_gasto(db, user, fondo, tx.id, monto, ahora)
    return destino


def disponibilidad(db: Session, user_id: int, moneda_preferida: str) -> dict[str, list[dict]]:
    """Disponible real por moneda (B11, D1): `accounts_total` (todas las cuentas),
    `committed` (sobres activos) y `free_to_spend` = diferencia. Monedas ordenadas con la
    preferida primero; una moneda que solo está en un lado cuenta como 0 en el otro."""
    cuentas = dict(
        db.query(models.Account.currency, func.sum(models.Account.balance))
        .filter(models.Account.user_id == user_id)
        .group_by(models.Account.currency)
        .all()
    )
    sobres = dict(
        db.query(models.Fund.currency, func.sum(models.FundEntry.amount))
        .join(models.FundEntry, models.FundEntry.fund_id == models.Fund.id)
        .filter(models.Fund.user_id == user_id, models.Fund.status == "active")
        .group_by(models.Fund.currency)
        .all()
    )
    monedas = sorted(set(cuentas) | set(sobres), key=lambda c: (0 if c == moneda_preferida else 1, c))
    cero = Decimal("0.00")
    return {
        "accounts_total": [{"currency": c, "total": cuentas.get(c) or cero} for c in monedas],
        "committed": [{"currency": c, "total": sobres.get(c) or cero} for c in monedas],
        "free_to_spend": [
            {"currency": c, "total": (cuentas.get(c) or cero) - (sobres.get(c) or cero)} for c in monedas
        ],
    }


def comprometido_por_cuenta(db: Session, user_id: int) -> dict[int, Decimal]:
    """Lo apartado en sobres activos, por cuenta (Fase 60): el `committed` de `disponibilidad` sin sumar."""
    return dict(
        db.query(models.Fund.account_id, func.sum(models.FundEntry.amount))
        .join(models.FundEntry, models.FundEntry.fund_id == models.Fund.id)
        .filter(models.Fund.user_id == user_id, models.Fund.status == "active")
        .group_by(models.Fund.account_id)
        .all()
    )
