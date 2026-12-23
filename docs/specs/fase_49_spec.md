# Fase 49 — Tasa de ahorro en Analítica

> **Estado:** aprobada por el dueño (2026-12-23), implementada (2026-12-23).
> **Rama:** `fase-49-ahorro-analitica`. Sin migración; un campo aditivo en la API.
> **Origen:** pedido del dueño. La Fase 48 sigue reservada para el cierre de mes.

## Problem Statement

La tasa de ahorro (Fase 47) solo sale en el dashboard, un mes a la vez. No se puede ver la de una semana, un año o un
rango libre, ni la de una sola cuenta.

## Solution

La tarjeta "Balance Neto" de Analítica muestra debajo la misma frase del dashboard, para el período, la cuenta y la moneda
elegidos.

## Implementation Decisions

- **D49-1 — Misma definición (dueño).** `savings_rate = (ingresos − gastos) / ingresos × 100`, a un decimal; `null` sin
  ingresos; puede ser negativa. Aportar a un sobre no la cambia; gastar de él sí la baja. Una sola función la calcula para
  `/dashboard/summary` y `/dashboard/cashflow-series`.
- **D49-2 — Totales del período.** Sale de `total_income` y `total_expense`, no del promedio de los buckets. Con
  `account_id`, solo cuenta esa cuenta.
- **D49-3 — API.** `savings_rate` (número o `null`) en la raíz de `CashflowSeries`. Los buckets no cambian.
- **D49-4 — Tarjeta.** Los textos del dashboard, compartidos en `lib/savings.ts`. Sin ingresos no aparece nada.

## Testing Decisions

- **Backend (D49-1 a D49-3), por la API:** positiva, negativa, cero, sin ingresos, rango vacío, otra moneda, por cuenta,
  varios meses, aporte a un sobre y gasto con él, e igualdad con `/dashboard/summary` en el mismo mes.
- **Frontend (D49-4):** vitest de la frase; la tarjeta, en el navegador a 1440 y 390 px.

## Out of Scope

- Gráfico de ahorro por mes: el dueño lo dejó para después (backlog de `docs/ROADMAP.md`).
- Meta de ahorro y puntaje mensual (Fase 48).

## Orden de ejecución

1. [backend] Función compartida, campo y tests — D49-1, D49-2, D49-3.
   Depende de: —
2. [docs] `API_REFERENCE.md`, `API_CONTRACT.md` y tipos del frontend — D49-3.
   Depende de: 1
3. [frontend] Frase compartida con vitest y tarjeta — D49-4.
   Depende de: 2
4. [verif] `/run-tests`, `pnpm build`, navegador y revisión de código.
   Depende de: 3
5. [docs] `BUSINESS_RULES.md`, `COMPONENTS_GUIDE.md`, `hechos-por-fase.md`, `CHANGELOG.md` y `ROADMAP.md`.
   Depende de: 4
