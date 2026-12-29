"""Schemas del dominio dashboard (Fase 25 §25.2)."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


# --- DASHBOARD ---
class BalanceByCurrency(BaseModel):
    currency: str
    total: Decimal


class DashboardSummary(BaseModel):
    balances: list[BalanceByCurrency]
    monthly_income_by_currency: list[BalanceByCurrency]
    monthly_expense_by_currency: list[BalanceByCurrency]
    # 🆕 Fase 36 (D9): de `monthly_expense_by_currency`, lo planeado (gastos pagados con un sobre,
    # monto total de la transacción). Desglose: no cambia el gasto. Sin default, igual que
    # `monthly_flow_basis`: el handler devuelve un dict plano.
    planned_expense: list[BalanceByCurrency]
    # 🔁 Fase 31 (Decisión B9, Q9/Q14): ingreso real - gasto real en la moneda preferida,
    # igual en el mes en curso que en un mes cerrado. Nunca `None` (User Story 34): sin
    # filas vale 0.00, y puede ser negativo (a principio de mes, antes de cobrar). Antes
    # de esta fase era `Decimal | None` con dos bases distintas según el mes — ver
    # `monthly_flow_basis` abajo.
    monthly_flow_balance: Decimal
    # 🆕 Fase 47 (D47-17): % del ingreso real del mes que no se gastó, a un decimal, con las mismas
    # cifras de `monthly_flow_balance`. `null` sin ingresos; puede ser negativo. Sin default.
    savings_rate: float | None
    # 🆕 Fase 29 (Decisiones B2/B6) — SIN default a propósito. `obtener_resumen` devuelve
    # un dict plano, no una instancia de este schema, así que un default aquí no
    # "protegería" al handler: lo ocultaría en silencio. Sin default, si el handler dejara
    # de setear el campo, el 422 de validación de Pydantic lo hace visible de inmediato.
    # 🔁 Fase 31 (Decisión B9): el tipo se estrecha a `Literal["actual"]` — ya no hay una
    # base "declared", así que el campo queda `deprecated` (sale como `deprecated: true`
    # en OpenAPI) pero se conserva, sin default, por el mismo motivo de arriba: un
    # cliente que siga leyéndolo ve siempre "actual", nunca un campo ausente.
    monthly_flow_basis: Literal["actual"] = Field(deprecated=True)
    # 🆕 Fase 29 (B2): mes UTC "YYYY-MM" de la transacción más antigua del usuario, o
    # `null` si no tiene ninguna. Es el límite inferior del `◀` del dashboard, que
    # gobierna la página entera — por eso se calcula sobre TODAS las cuentas.
    first_transaction_month: str | None = None
    # 🆕 Fase 35 (B11, D1): disponible real por moneda, preferida primero. Sin default, por la
    # misma razón que `monthly_flow_basis`: el handler devuelve un dict plano. Son una foto de
    # HOY (no dependen de `?year=&month=`) sobre TODAS las cuentas:
    # `free_to_spend = accounts_total - committed` (Σ saldos de sobres activos). Puede ser negativo.
    accounts_total: list[BalanceByCurrency]
    committed: list[BalanceByCurrency]
    free_to_spend: list[BalanceByCurrency]
    # 🆕 Fase 46 (D46-1 a D46-3): gastos recurrentes sin resolver hasta fin de mes (menos lo que ya
    # cubre su sobre) y `free_this_month = free_to_spend - pending_recurring`. Foto de HOY, con las
    # mismas monedas y el mismo orden que `free_to_spend`.
    pending_recurring: list[BalanceByCurrency]
    free_this_month: list[BalanceByCurrency]
    # 🆕 Fase 38 (D5): CDT vigentes (capital + interés causado a hoy) y patrimonio total
    # `net_worth = accounts_total + cdt_total`, por moneda. Foto de HOY, sin default (dict plano).
    # El CDT no entra en `committed` ni en `free_to_spend`.
    cdt_total: list[BalanceByCurrency]
    net_worth: list[BalanceByCurrency]
    # 🆕 Fase 29 (B7): monedas distintas con gasto en el mes pedido, sobre TODAS las
    # cuentas (el mismo universo que las barras que filtra el chip), con la preferida
    # primero. La preferida NO se agrega si no tiene gasto: el front la suma a las
    # opciones para que el chip nunca quede sin nada que mostrar.
    expense_currencies: list[str] = []


class BudgetProgress(BaseModel):
    budget_id: int
    category_id: int  # Fase 40 (D9): aditivo; la vista de categoría busca su presupuesto por id
    category_name: str
    category_icon: str | None = None
    amount_limit: Decimal  # 🔁 antes: float
    spent: Decimal  # lo que consume el presupuesto: sin lo que cubrieron los sobres (Fase 53)
    fund_covered: Decimal  # Fase 53 (D53-2): lo que pagaron los sobres, fuera de `spent`
    remaining: Decimal  # Fase 45 (D45-4): amount_limit - spent; negativo si se pasó del límite
    percentage: float  # ✅ se queda float, es un porcentaje calculado, no dinero
    currency: str


class CashflowData(BaseModel):
    date_label: str
    income: Decimal
    expense: Decimal
    net: Decimal  # Fase 42 (D42-2): income - expense del bucket, calculado en el backend

    class Config:
        from_attributes = True


class CategoryDistributionData(BaseModel):
    category_id: int
    category_name: str
    category_icon: str | None = None  # 🆕 Fase 24 §24.4 — mismo campo que BudgetProgress
    total: Decimal
    rest_total: Decimal  # Fase 45 (D45-5): suma de `total` de las filas que siguen a esta

    class Config:
        from_attributes = True


class CategoryMonthlyAverage(BaseModel):
    """Respuesta de GET /dashboard/category-monthly-average (Fase 42, D42-1)."""

    category_id: int
    average: Decimal | None  # None si no hay movimientos previos al mes visto
    months: int  # meses calendario completos usados como divisor (0..6)


# --- CASH FLOW SERIES (Fase 30 B1) ---
class CashflowSeries(BaseModel):
    """Respuesta de GET /dashboard/cashflow-series a partir de Fase 30.

    Antes devolvía `list[CashflowData]`. Ahora devuelve un objeto con los buckets y
    los totales del período calculados en Python (misma suma que los buckets), para
    que el frontend no tenga que sumar en cliente (Q6).
    """

    buckets: list[CashflowData]
    total_income: Decimal
    total_expense: Decimal
    # Fase 36 (D9): parte de `total_expense` pagada con un sobre. Desglose, no resta nada.
    planned_expense: Decimal
    net: Decimal
    # Fase 49 (D49-3): % de `total_income` que no se gastó, a un decimal. `null` sin ingresos.
    savings_rate: float | None
