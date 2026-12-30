from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.budget_recurrence import ensure_recurring_budgets_for_period
from app.core.database import get_db
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.security import get_current_user
from app.core.timezones import get_zoneinfo
from app.models import models
from app.schemas import schemas

router = APIRouter()


def _posteriores_de_la_serie(db: Session, fila: models.Budget):
    """Las filas activas y recurrentes de los meses siguientes, de la misma categoría y moneda. `deleted_at
    IS NULL` explícito: el filtro global no aplica a `update()` en bloque (mismo criterio que
    `services/ledger.py`)."""
    return db.query(models.Budget).filter(
        models.Budget.user_id == fila.user_id,
        models.Budget.category_id == fila.category_id,
        models.Budget.currency == fila.currency,
        models.Budget.deleted_at.is_(None),
        models.Budget.is_recurring.is_(True),
        (models.Budget.year > fila.year) | ((models.Budget.year == fila.year) & (models.Budget.month > fila.month)),
    )


def _fin_de_la_serie(db: Session, fila: models.Budget) -> tuple[int, int] | None:
    """`(año, mes)` de la primera fila posterior que no se repite: ahí termina la serie, y una fila recurrente
    más adelante es otra (D57-18)."""
    corte = (
        db.query(models.Budget.year, models.Budget.month)
        .filter(
            models.Budget.user_id == fila.user_id,
            models.Budget.category_id == fila.category_id,
            models.Budget.currency == fila.currency,
            models.Budget.deleted_at.is_(None),
            models.Budget.is_recurring.is_(False),
            tuple_(models.Budget.year, models.Budget.month) > (fila.year, fila.month),
        )
        .order_by(models.Budget.year, models.Budget.month)
        .first()
    )
    return tuple(corte) if corte else None


@router.post("/", response_model=schemas.BudgetResponse)
def crear_presupuesto(
    presupuesto: schemas.BudgetCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    categoria = (
        db.query(models.Category)
        .filter(
            models.Category.id == presupuesto.category_id,
            or_(models.Category.user_id.is_(None), models.Category.user_id == current_user.id),
        )
        .first()
    )
    if not categoria:
        raise NotFoundError("La categoría asignada no existe.")

    presupuesto_existente = (
        db.query(models.Budget)
        .filter(
            models.Budget.user_id == current_user.id,
            models.Budget.category_id == presupuesto.category_id,
            models.Budget.month == presupuesto.month,
            models.Budget.year == presupuesto.year,
            # Fase 17 §17.2.5: la unicidad es por (categoría, mes, año) POR moneda —
            # sin este filtro el pre-chequeo rechazaría un segundo presupuesto en otra
            # moneda para el mismo período aunque el índice de la base ya lo permita.
            models.Budget.currency == presupuesto.currency,
        )
        .first()
    )

    if presupuesto_existente:
        raise BadRequestError("Ya existe un presupuesto para esta categoría, moneda, mes y año.")

    nuevo_presupuesto = models.Budget(**presupuesto.model_dump(), user_id=current_user.id)
    try:
        db.add(nuevo_presupuesto)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise BadRequestError("Ya existe un presupuesto para esta categoría, moneda, mes y año.") from None
    db.refresh(nuevo_presupuesto)
    return nuevo_presupuesto


@router.get("/", response_model=list[schemas.BudgetResponse])
def obtener_presupuestos(
    # Rangos copiados de `BudgetBase.month/year` (`app/schemas/budgets.py`), que es la
    # frontera donde el mismo dato entra por el body de POST/PUT. Aquí se repiten porque
    # acá también es entrada de usuario: `?month=13&year=99999` pasaba de largo, la
    # generación perezosa clonaba las plantillas recurrentes a ese período basura, y como
    # esas filas no se podían serializar (QA-023) el endpoint quedaba en 500 permanente —
    # la página de presupuestos, en skeleton eterno. Mismo criterio que `MAX_DIGITS_MONEY`
    # para el dinero: el límite se declara en el schema, no se deja que la base lo rechace.
    #
    # Por qué NO `core/periods.resolver_mes`, que es lo que usan los endpoints del
    # dashboard: es más estricto de lo que este endpoint necesita en dos puntos.
    #   (a) `resolver_mes` rechaza los meses FUTUROS, y el presupuesto anticipado es un
    #       caso válido: `core/budget_alerts.py` evalúa umbrales de meses futuros de
    #       presupuestos ya creados (se disparan con la fecha de la transacción).
    #   (b) `resolver_mes` exige mandar `year` y `month` juntos o ninguno. Este endpoint
    #       hoy tolera `month` solo o `year` solo, y los filtros son opcionales y
    #       combinables (`backend/docs/BUSINESS_RULES.md`, sección "Presupuestos"): se
    #       filtra por lo que venga y solo se genera cuando vienen los dos.
    month: int | None = Query(None, ge=1, le=12, description="Mes del período a listar, entre 1 y 12"),
    year: int | None = Query(None, ge=2020, le=2100, description="Año del período a listar"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Generación perezosa (Fase 8 §3): solo cuando el caller pide un período concreto.
    # Sin filtros se devuelve el historial completo sin generar nada nuevo — no hay un
    # período que "asegurar".
    if month is not None and year is not None:
        ensure_recurring_budgets_for_period(db, current_user.id, month, year, get_zoneinfo(current_user.timezone))

    query = db.query(models.Budget).filter(models.Budget.user_id == current_user.id)

    if month is not None:
        query = query.filter(models.Budget.month == month)
    if year is not None:
        query = query.filter(models.Budget.year == year)

    return query.all()


@router.delete("/{budget_id}")
def eliminar_presupuesto(
    budget_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)
):
    presupuesto = db.query(models.Budget).filter(models.Budget.id == budget_id).first()
    if not presupuesto or presupuesto.user_id != current_user.id:
        raise NotFoundError("El presupuesto no existe o no tienes permisos.")

    presupuesto.deleted_at = datetime.now(UTC)
    db.commit()
    return {"estado": "OK", "mensaje": "Presupuesto eliminado exitosamente."}


@router.put("/{budget_id}", response_model=schemas.BudgetResponse)
def actualizar_presupuesto(
    budget_id: int,
    presupuesto_actualizado: schemas.BudgetBase,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> models.Budget:
    # `FOR UPDATE`: si el job de avisos marcara el umbral entre esta lectura y el commit, el límite nuevo
    # se quedaría con lo ya avisado del anterior y no avisaría.
    presupuesto_db = (
        db.query(models.Budget)
        .filter(models.Budget.id == budget_id, models.Budget.user_id == current_user.id)
        .with_for_update()
        .first()
    )

    if not presupuesto_db:
        raise NotFoundError("Presupuesto no encontrado.")

    # Validamos que la nueva categoría exista
    categoria = (
        db.query(models.Category)
        .filter(
            models.Category.id == presupuesto_actualizado.category_id,
            or_(models.Category.user_id.is_(None), models.Category.user_id == current_user.id),
        )
        .first()
    )
    if not categoria:
        raise NotFoundError("La nueva categoría asignada no existe.")

    era_recurrente = presupuesto_db.is_recurring
    limite_anterior = presupuesto_db.amount_limit
    origen = {campo: getattr(presupuesto_db, campo) for campo in ("category_id", "currency", "month", "year")}

    # Actualizamos los datos
    presupuesto_db.amount_limit = presupuesto_actualizado.amount_limit
    presupuesto_db.month = presupuesto_actualizado.month
    presupuesto_db.year = presupuesto_actualizado.year
    presupuesto_db.category_id = presupuesto_actualizado.category_id
    # Fase 17 §17.2.5: `currency` se asignaba en silencio desde Fase 11 pero el handler
    # nunca la aplicaba — mismo patrón de bug que AccountUpdate.currency (docs/archive/TODO_resueltos.md).
    presupuesto_db.currency = presupuesto_actualizado.currency
    presupuesto_db.is_recurring = presupuesto_actualizado.is_recurring

    se_movio = any(getattr(presupuesto_db, campo) != valor for campo, valor in origen.items())
    cambio_el_limite = presupuesto_db.amount_limit != limite_anterior
    if se_movio or cambio_el_limite:
        presupuesto_db.alerted_threshold = 0  # D57-4: lo ya avisado era de otro presupuesto

    # Editar la moneda puede chocar con el índice único ensanchado (otro presupuesto
    # activo para la misma categoría/período en la moneda nueva) — sin este try/except
    # ese choque terminaría en un 500 no manejado (Fase 17 §17.2.5). Incluye el corte de
    # abajo: su `update()` autoflushea la fila editada, y ahí es donde salta el choque.
    try:
        # Desmarcar "Repetir cada mes" (True → False) significa "de aquí en adelante no
        # repitas": las filas activas posteriores de la misma serie (categoría y moneda
        # resultantes) dejan de ser recurrentes, sin tocar montos.
        if era_recurrente and not presupuesto_db.is_recurring:
            _posteriores_de_la_serie(db, presupuesto_db).update(
                {"is_recurring": False, "updated_at": datetime.now(UTC)}, synchronize_session=False
            )
        elif era_recurrente and cambio_el_limite and not se_movio:
            # D57-1: los meses ya generados copiaron el límite anterior; uno ajustado a mano ya no coincide.
            posteriores = _posteriores_de_la_serie(db, presupuesto_db).filter(
                models.Budget.amount_limit == limite_anterior
            )
            corte = _fin_de_la_serie(db, presupuesto_db)
            if corte is not None:
                posteriores = posteriores.filter(tuple_(models.Budget.year, models.Budget.month) < corte)
            posteriores.update(
                {
                    "amount_limit": presupuesto_db.amount_limit,
                    "alerted_threshold": 0,
                    "updated_at": datetime.now(UTC),
                },
                synchronize_session=False,
            )
        misma_serie = all(getattr(presupuesto_db, campo) == origen[campo] for campo in ("category_id", "currency"))
        se_adelanto = misma_serie and (presupuesto_db.year, presupuesto_db.month) < (origen["year"], origen["month"])
        if era_recurrente and se_movio and not se_adelanto:
            # D57-3: lápida en el lugar de origen; sin ella la generación perezosa lo recrearía (QA-024).
            # Si solo pasó a un mes anterior no va (D57-17): el mes de origen le toca ahora a la propia serie.
            db.add(
                models.Budget(
                    **origen,
                    amount_limit=limite_anterior,
                    is_recurring=True,
                    user_id=current_user.id,
                    deleted_at=datetime.now(UTC),
                )
            )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise BadRequestError("Ya existe un presupuesto para esta categoría, moneda, mes y año.") from None
    db.refresh(presupuesto_db)
    return presupuesto_db
