"""Schemas del dominio sobres (Fase 35 §B8, §B10)."""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import MAX_DIGITS_MONEY, nombre_sin_espacios


class FundKind(str, Enum):
    annual_expense = "annual_expense"
    emergency = "emergency"
    goal = "goal"


class FundStatus(str, Enum):
    active = "active"
    archived = "archived"


class FundCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    kind: FundKind
    account_id: int
    target_amount: Decimal | None = Field(None, gt=0, decimal_places=2, max_digits=MAX_DIGITS_MONEY)
    # Solo el fondo de emergencia: meta = N meses del gasto promedio (D3).
    target_months: int | None = Field(None, ge=1, le=60)
    # Día elegido, interpretado en la zona del usuario (D9).
    target_date: date | None = None
    # Fase 47: aporte mensual fijo, solo sin `target_date` (con fecha, la cuota la calcula el plan).
    monthly_contribution: Decimal | None = Field(None, gt=0, decimal_places=2, max_digits=MAX_DIGITS_MONEY)

    @field_validator("name", mode="after")
    @classmethod
    def _nombre_sin_espacios(cls, v: str) -> str:
        return nombre_sin_espacios(v)

    @model_validator(mode="after")
    def _meta_valida(self):
        if (self.target_amount is None) == (self.target_months is None):
            raise ValueError("Indica `target_amount` o `target_months`, uno solo.")
        if self.target_months is not None and self.kind != FundKind.emergency:
            raise ValueError("`target_months` solo aplica al fondo de emergencia.")
        # A4: un gasto anual sin vencimiento no es un gasto anual.
        if self.kind == FundKind.annual_expense and self.target_date is None:
            raise ValueError("Un gasto anual necesita `target_date` (su fecha de vencimiento).")
        return self


class FundUpdate(BaseModel):
    """Actualización parcial (`model_fields_set`): solo cambian los campos enviados. No se puede
    cambiar `kind` ni la moneda. Enviar `target_date: null` o `monthly_contribution: null` los quita."""

    name: str | None = Field(None, min_length=1, max_length=100)
    account_id: int | None = None
    target_amount: Decimal | None = Field(None, gt=0, decimal_places=2, max_digits=MAX_DIGITS_MONEY)
    target_months: int | None = Field(None, ge=1, le=60)
    target_date: date | None = None
    monthly_contribution: Decimal | None = Field(None, gt=0, decimal_places=2, max_digits=MAX_DIGITS_MONEY)

    @field_validator("name", mode="after")
    @classmethod
    def _nombre_sin_espacios(cls, v: str | None) -> str | None:
        return None if v is None else nombre_sin_espacios(v)


class FundMovement(BaseModel):
    """Body de aportar y de retirar: el monto es siempre positivo; el signo lo pone el tipo."""

    amount: Decimal = Field(..., gt=0, decimal_places=2, max_digits=MAX_DIGITS_MONEY)
    note: str | None = Field(None, max_length=200)

    @field_validator("note", mode="after")
    @classmethod
    def _nota_recortada(cls, v: str | None) -> str | None:
        v = v.strip() if v else v
        return v or None


class FundEntryResponse(BaseModel):
    id: int
    fund_id: int
    amount: Decimal  # con signo: aporte > 0, retiro < 0
    type: Literal["contribution", "withdrawal", "adjustment"]
    occurred_at: datetime
    period: str
    note: str | None = None
    # Fase 36: gasto al que corresponde el movimiento (retiro/ajuste enlazado); `null` si es manual.
    transaction_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


class LinkedExpense(BaseModel):
    """Un gasto pagado con el sobre (Fase 36 D9): `amount` es el total de la transacción y
    `applied_amount` lo que salió del sobre (puede ser menos, D3)."""

    transaction_id: int
    amount: Decimal
    applied_amount: Decimal
    date: datetime | None = None
    description: str | None = None
    category_name: str | None = None


class FundResponse(BaseModel):
    id: int
    name: str
    kind: FundKind
    status: FundStatus
    account_id: int
    currency: str
    balance: Decimal
    # Meta efectiva: la fija, o `target_months x monthly_expense_avg`; `None` si no hay historial.
    target_amount: Decimal | None = None
    target_months: int | None = None
    target_date: date | None = None
    # Fase 47: aporte mensual fijo, o `null`. Con él, `required_contribution` es lo que falta este mes.
    monthly_contribution: Decimal | None = None
    progress_pct: float | None = None
    remaining: Decimal | None = None
    months_remaining: int | None = None
    required_contribution: Decimal | None = None
    # A2: cuota sugerida del mes siguiente con el saldo actual; `None` si no hay fecha, es el
    # último mes o no queda nada por aportar.
    next_month_contribution: Decimal | None = None
    pace: Literal["completed", "on_track", "behind"] | None = None
    monthly_expense_avg: Decimal | None = None
    runway_months: Decimal | None = None
    # Lo apartado en los sobres activos de la cuenta que excede su saldo (D4); 0 si está respaldado.
    backing_shortfall: Decimal
    # Fase 36 (D12): gastos enlazados (vivos) y su monto total; el diálogo de borrar avisa con esto.
    linked_expenses_count: int = 0
    linked_expenses_total: Decimal = Decimal("0.00")
    # Fase 56: activo, en 0 y con gastos por al menos el 80 % de la meta en el ciclo actual.
    is_paid: bool = False
    created_at: datetime | None = None


class SplitProposalItem(BaseModel):
    fund_id: int
    name: str
    kind: FundKind
    suggested: Decimal  # cuota del mes que falta por aportar
    amount: Decimal  # lo que se propone de este ingreso; 0 si no alcanzó


class SplitProposal(BaseModel):
    """Reparto propuesto de un ingreso (Fase 47). `items` vacío = no hay nada que proponer."""

    transaction_id: int
    currency: str
    income: Decimal
    items: list[SplitProposalItem]


class SplitItem(BaseModel):
    fund_id: int
    amount: Decimal = Field(..., gt=0, decimal_places=2, max_digits=MAX_DIGITS_MONEY)


class SplitCreate(BaseModel):
    transaction_id: int
    items: list[SplitItem] = Field(..., min_length=1, max_length=100)

    @field_validator("items", mode="after")
    @classmethod
    def _sin_repetidos(cls, v: list[SplitItem]) -> list[SplitItem]:
        if len({i.fund_id for i in v}) != len(v):
            raise ValueError("Cada sobre puede aparecer una sola vez.")
        return v


class FundDetailResponse(FundResponse):
    entries: list[FundEntryResponse]
    linked_expenses: list[LinkedExpense] = []
