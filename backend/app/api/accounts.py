from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.periods import rango_mes, resolver_mes
from app.core.security import get_current_user
from app.core.timezones import get_zoneinfo
from app.models import models
from app.schemas import schemas
from app.services import funds as funds_service
from app.services import recurring as recurring_service

router = APIRouter()


def _tiene_transferencias(db: Session, account_id: int) -> bool:
    return (
        db.query(models.Transfer.id)
        .filter(or_(models.Transfer.from_account_id == account_id, models.Transfer.to_account_id == account_id))
        .first()
        is not None
    )


@router.post("/", response_model=schemas.AccountResponse)
def crear_cuenta(
    cuenta: schemas.AccountCreate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)
):
    # Fase 16 §16.4 (Decisión 16.4.1): `AccountCreate.balance` es el saldo de apertura —
    # alimenta AMBAS columnas al crear; `opening_balance` queda inmutable tras la creación.
    nueva_cuenta = models.Account(
        **cuenta.model_dump(),
        user_id=current_user.id,
        opening_balance=cuenta.balance,
    )
    db.add(nueva_cuenta)
    db.commit()
    db.refresh(nueva_cuenta)
    return nueva_cuenta


@router.get("/", response_model=list[schemas.AccountResponse])
def obtener_cuentas(
    skip: int = Query(0, ge=0),
    # Tope de 200 (QA-025): más chico que el de transacciones (1000) a propósito — el
    # frontend NUNCA pagina esta lista (la pide entera) y la usa para los selectores de
    # moneda y de cuenta, así que un `limit` enorme solo sirve para que un cliente se
    # descargue la tabla completa en una request.
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return (
        db.query(models.Account)
        .filter(models.Account.user_id == current_user.id)
        .order_by(models.Account.id)  # sin orden, Postgres la devuelve distinta después de cada movimiento
        .offset(skip)
        .limit(limit)
        .all()
    )


# ⚠️ Declarada ANTES de GET /{account_id}: FastAPI resuelve rutas en orden de declaración
# y si esta ruta quedara después, "/accounts/summary" coincidiría con /{account_id} y
# daría 422 al intentar parsear "summary" como int.
@router.get("/summary", response_model=list[schemas.BalanceByCurrency])
def obtener_resumen_saldos(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Saldo total por moneda de TODAS las cuentas del usuario.

    Alimenta accounts/page.tsx: el total debe coincidir con la lista de tarjetas
    (Fase 11 §11.5, Decisión 11.5.1).
    """
    rows = (
        db.query(models.Account.currency, func.sum(models.Account.balance).label("total"))
        .filter(models.Account.user_id == current_user.id)
        .group_by(models.Account.currency)
        .all()
    )
    return [{"currency": r.currency, "total": r.total} for r in rows]


# También antes de GET /{account_id}, por lo mismo que /summary.
@router.get("/availability", response_model=list[schemas.AccountAvailability])
def obtener_disponibilidad(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Sobres, recurrentes pendientes y disponible de cada cuenta (Fase 60)."""
    cuentas = (
        db.query(models.Account).filter(models.Account.user_id == current_user.id).order_by(models.Account.id).all()
    )
    apartado = funds_service.comprometido_por_cuenta(db, current_user.id)
    por_pagar = {
        cuenta.id: monto
        for cuenta, monto in recurring_service.por_pagar_por_cuenta(db, current_user, datetime.now(UTC)).items()
    }
    filas = []
    for cuenta in cuentas:
        comprometido = apartado.get(cuenta.id) or Decimal("0.00")
        pendiente = por_pagar.get(cuenta.id) or Decimal("0.00")
        disponible = cuenta.balance - comprometido
        filas.append(
            {
                "account_id": cuenta.id,
                "currency": cuenta.currency,
                "balance": cuenta.balance,
                "committed": comprometido,
                "free_to_spend": disponible,
                "pending_recurring": pendiente,
                "free_this_month": disponible - pendiente,
            }
        )
    return filas


# ⚠️ Declarado ANTES de GET /{account_id} (mismo criterio de orden que /summary arriba):
# FastAPI resuelve rutas en orden de declaración y el patrón /{account_id}/reconcile es
# más específico que /{account_id}.
@router.post("/{account_id}/reconcile", response_model=schemas.AccountReconcileResponse)
def reconciliar_cuenta(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Reconcilia el saldo de una cuenta (Fase 16 §16.4, Decisión 16.4.2): recalcula
    `balance` desde `opening_balance` + historial de transacciones no eliminadas + transferencias y aplica
    la corrección de inmediato (sin preview — la operación es explícita y no destructiva).
    """
    cuenta = (
        db.query(models.Account)
        .filter(models.Account.id == account_id, models.Account.user_id == current_user.id)
        .first()
    )
    if not cuenta:
        raise NotFoundError("La cuenta no existe o no tienes permisos.")

    neto = (
        db.query(
            func.sum(
                case(
                    (models.Transaction.type == "income", models.Transaction.amount),
                    else_=-models.Transaction.amount,
                )
            )
        )
        .filter(models.Transaction.account_id == account_id, models.Transaction.deleted_at.is_(None))
        .scalar()
    ) or Decimal("0.00")

    # Fase 39 (D1): las transferencias también mueven el saldo (entra `amount_in`, sale `amount_out`),
    # incluidas las que vinculan la cuenta con un CDT.
    entradas = (
        db.query(func.sum(models.Transfer.amount_in)).filter(models.Transfer.to_account_id == account_id).scalar()
    ) or Decimal("0.00")
    salidas = (
        db.query(func.sum(models.Transfer.amount_out)).filter(models.Transfer.from_account_id == account_id).scalar()
    ) or Decimal("0.00")

    saldo_recalculado = cuenta.opening_balance + neto + entradas - salidas
    saldo_anterior = cuenta.balance
    discrepancia = saldo_recalculado - saldo_anterior

    cuenta.balance = saldo_recalculado
    db.commit()

    return {
        "account_id": cuenta.id,
        "previous_balance": saldo_anterior,
        "recalculated_balance": saldo_recalculado,
        "discrepancy": discrepancia,
        "opening_balance": cuenta.opening_balance,
    }


# ⚠️ Declarado antes de GET /{account_id}: agrupa las sub-rutas de una cuenta puntual
# junto a /{account_id}/reconcile, por legibilidad (Hallazgo 8 del spec de Fase 17);
# con dos segmentos no colisiona con /{account_id} (de un segmento) — mismo criterio
# de orden documentado arriba para /summary.
@router.get("/{account_id}/monthly-summary", response_model=schemas.AccountMonthlySummary)
def obtener_resumen_mensual_cuenta(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Balance del mes de una sola cuenta (Fase 17 §17.1.4, Decisión 17.1.4).
    Actualizado Fase 30 B2: usa `core.periods.rango_mes` para el techo del mes en
    curso = "ahora", igual que `dashboard/summary`. Fase 31 (B9): mismo criterio que
    `DashboardSummary.monthly_flow_balance` desde esta fase — tampoco depende de
    ningún valor declarado por el usuario, y el balance nunca es `null`.

    `ingreso_del_mes - gasto_del_mes` calculado SOLO con transacciones reales de esa
    cuenta en el mes en curso (no eliminadas). Misma verificación de pertenencia que
    `reconciliar_cuenta` (404 si no existe o no es del usuario).
    """
    cuenta = (
        db.query(models.Account)
        .filter(models.Account.id == account_id, models.Account.user_id == current_user.id)
        .first()
    )
    if not cuenta:
        raise NotFoundError("La cuenta no existe o no tienes permisos.")

    # Fase 34 B8: "este mes" es el de la zona del usuario (el mismo que el dashboard).
    tz = get_zoneinfo(current_user.timezone)
    ahora = datetime.now(UTC)
    year, month, _ = resolver_mes(None, None, ahora, tz)
    primer_dia, limite = rango_mes(year, month, ahora, tz)

    def _total(tipo: str) -> Decimal:
        """Suma del mes de las transacciones de un tipo, ignorando borradas (mismo
        criterio `deleted_at.is_(None)` que reconciliar_cuenta — Fase 16 §16.4)."""
        return (
            db.query(func.sum(models.Transaction.amount))
            .filter(
                models.Transaction.account_id == account_id,
                models.Transaction.type == tipo,
                models.Transaction.date >= primer_dia,
                models.Transaction.date < limite,
                models.Transaction.deleted_at.is_(None),
            )
            .scalar()
        ) or Decimal("0.00")

    ingreso = _total("income")
    gasto = _total("expense")

    return {
        "currency": cuenta.currency,
        "monthly_income": ingreso,
        "monthly_expense": gasto,
        "monthly_flow_balance": ingreso - gasto,
    }


@router.get("/{account_id}", response_model=schemas.AccountResponse)
def obtener_cuenta(
    account_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)
):
    cuenta = db.query(models.Account).filter(models.Account.id == account_id).first()

    # Usamos tu misma lógica de validación para mantener coherencia
    if not cuenta or cuenta.user_id != current_user.id:
        raise NotFoundError("La cuenta no existe o no tienes permisos.")

    return cuenta


@router.put("/{account_id}", response_model=schemas.AccountResponse)
def actualizar_cuenta(
    account_id: int,
    cuenta_actualizada: schemas.AccountUpdate,  # 🔒 Usamos el nuevo molde restrictivo
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> models.Account:
    # Fase 35: FOR UPDATE serializa el cambio de moneda con crear/mover un sobre sobre la cuenta.
    cuenta = db.query(models.Account).filter(models.Account.id == account_id).with_for_update().first()
    if not cuenta or cuenta.user_id != current_user.id:
        raise NotFoundError("La cuenta a actualizar no existe o no tienes permisos.")

    # Fase 24 §24.3 (Decisión C1): actualización parcial real — solo se aplican los
    # campos presentes en el body, no los defaults del schema (antes, un PUT que
    # omitía `highlighted` lo reseteaba a False en cada edición, Hallazgo 4).
    campos_enviados = cuenta_actualizada.model_fields_set

    if "type" in campos_enviados and cuenta_actualizada.type == "credit" and cuenta.type != "credit":
        funds_service.validar_paso_a_credito(db, cuenta.id)

    if "name" in campos_enviados:
        cuenta.name = cuenta_actualizada.name
    if "type" in campos_enviados:
        cuenta.type = cuenta_actualizada.type
    if "highlighted" in campos_enviados:
        cuenta.highlighted = cuenta_actualizada.highlighted

    # Fase 24 §24.3 (Decisión C2/C4): el guard solo dispara si el valor cambia de
    # verdad Y la cuenta tiene transacciones activas — mismo status/estilo de mensaje
    # que `eliminar_cuenta` (el filtro global de soft-delete ya excluye borradas).
    if "currency" in campos_enviados and cuenta_actualizada.currency != cuenta.currency:
        tiene_transacciones = db.query(models.Transaction).filter(models.Transaction.account_id == account_id).first()
        if tiene_transacciones:
            raise BadRequestError("No se puede cambiar la moneda de una cuenta con transacciones asociadas.")
        # Fase 35: el sobre hereda la moneda de su cuenta al crearse y no la sigue si cambia.
        if db.query(models.Fund).filter(models.Fund.account_id == account_id).first():
            raise BadRequestError("No se puede cambiar la moneda de una cuenta que respalda sobres.")
        # Fase 37: la moneda de una regla recurrente es la de su cuenta (no se guarda en la regla).
        if (
            db.query(models.RecurringRule)
            .filter(models.RecurringRule.account_id == account_id, models.RecurringRule.user_id == current_user.id)
            .first()
        ):
            raise BadRequestError("No se puede cambiar la moneda de una cuenta con reglas recurrentes.")
        # Fase 39: cada transferencia guarda la moneda de sus cuentas al crearse.
        if _tiene_transferencias(db, account_id):
            raise BadRequestError("No se puede cambiar la moneda de una cuenta con transferencias.")
        cuenta.currency = cuenta_actualizada.currency

    db.commit()
    db.refresh(cuenta)
    return cuenta


@router.patch("/{account_id}/highlighted", response_model=schemas.AccountResponse)
def toggle_destacada(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    cuenta = db.query(models.Account).filter(models.Account.id == account_id).first()
    if not cuenta or cuenta.user_id != current_user.id:
        raise NotFoundError("La cuenta no existe o no tienes permisos.")

    cuenta.highlighted = not cuenta.highlighted
    db.commit()
    db.refresh(cuenta)
    return cuenta


@router.delete("/{account_id}")
def eliminar_cuenta(
    account_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)
):
    # Fase 35: FOR UPDATE serializa el borrado con crear/mover un sobre sobre esta cuenta
    # (esos toman el mismo lock), así no queda un sobre activo sobre una cuenta borrada.
    cuenta = db.query(models.Account).filter(models.Account.id == account_id).with_for_update().first()
    if not cuenta or cuenta.user_id != current_user.id:
        raise NotFoundError("La cuenta a eliminar no existe o no tienes permisos.")

    tiene_transacciones = db.query(models.Transaction).filter(models.Transaction.account_id == account_id).first()
    if tiene_transacciones:
        raise BadRequestError("No se puede eliminar la cuenta porque tiene transacciones asociadas.")

    # Fase 35 (D4): una cuenta con sobres activos quedaría sin respaldo para lo apartado.
    tiene_sobres = (
        db.query(models.Fund).filter(models.Fund.account_id == account_id, models.Fund.status == "active").first()
    )
    if tiene_sobres:
        raise BadRequestError("No se puede eliminar la cuenta porque respalda sobres activos.")

    # Fase 37: una regla recurrente (activa o pausada) apunta a esta cuenta.
    tiene_reglas = (
        db.query(models.RecurringRule)
        .filter(models.RecurringRule.account_id == account_id, models.RecurringRule.user_id == current_user.id)
        .first()
    )
    if tiene_reglas:
        raise ConflictError(
            "No se puede eliminar la cuenta porque tiene reglas recurrentes. Elimínalas o cámbialas de cuenta primero."
        )

    # Fase 39 (D17): borrarla alteraría el saldo de la otra cuenta (o del CDT) de cada transferencia.
    if _tiene_transferencias(db, account_id):
        raise ConflictError(
            "No se puede eliminar la cuenta porque tiene transferencias. Elimínalas primero (las de un CDT, desde el CDT)."
        )

    cuenta.deleted_at = datetime.now(UTC)
    db.commit()
    return {"estado": "OK", "mensaje": "Cuenta eliminada exitosamente."}
