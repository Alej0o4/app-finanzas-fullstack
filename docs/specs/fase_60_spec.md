# Fase 60 — Sobres y comprometido por cuenta

> **Estado:** aprobada por el dueño (2026-12-30).
> **Rama:** `fase-60-sobres-por-cuenta`. Backend, sin migración, y frontend.

## Problema

El dashboard dice cuánto del dinero está apartado en sobres y cuánto falta por pagar este mes, pero solo por moneda. En `/accounts` y en
el detalle de una cuenta se ve el saldo completo, rotulado "Saldo disponible" aunque parte esté comprometida. Además, el historial del
detalle ocupa 20 filas y sus anillos de presupuesto no llevan a ningún lado, a diferencia de las barras del dashboard.

## Decisiones resueltas con el usuario (2026-12-30)

- **D60-1 — Comprometido como en el dashboard:** sobres activos **y** recurrentes pendientes del mes, con las mismas reglas.
- **D60-2 — El saldo sigue en grande** en el detalle de cuenta, y debajo va el desglose hasta "Libre este mes".
- **D60-3 — Desglose completo en cada tarjeta** de `/accounts`, solo si la cuenta tiene algo apartado o pendiente.
- **D60-4 — Historial de 5 movimientos** con opción de ver más.
- **D60-5 — Los anillos de presupuesto del detalle de cuenta enlazan** al detalle de la categoría, con mes y moneda, como en el dashboard.
  Las tarjetas de `/budgets` ya lo hacen (D43-8).

## Decisiones del agente

- **D60-6 — `GET /accounts/availability`:** una fila por cuenta con `account_id`, `currency`, `balance`, `committed`, `free_to_spend`,
  `pending_recurring` y `free_this_month`. Endpoint propio, y no campos de `AccountResponse`, que también responden `POST` y `PUT`.
- **D60-7 — Una sola regla para lo pendiente:** `por_pagar_por_cuenta` hace el cálculo y `por_pagar_este_mes` lo suma por moneda. Cuadra
  porque un sobre solo paga reglas de su cuenta (D46-9). La suma de las filas es la cifra del dashboard en cada moneda.
- **D60-8 — La query cuelga de `['dashboardSummary']`:** todo lo que cambia sobres, recurrentes o saldos ya invalida ese prefijo.
- **D60-9 — "Saldo disponible" pasa a "Saldo en cuenta".** Lo disponible es otra cifra, y va debajo.
- **D60-10 — Qué filas se ven:** con sobres, "− Apartado en sobres" y "= Disponible real"; con recurrentes, "− Recurrentes pendientes" y
  "= Libre este mes". Sin ninguno, nada. Un resultado negativo va en rojo.
- **D60-11 — "Balance Total" de `/accounts`** lleva el mismo desglose por moneda, con las cifras de `dashboard/summary` que la página ya pide.
- **D60-12 — "Ver más" despliega los 20** que la página ya trae, sin otra petición. El enlace "Ver todos los movimientos (N)" se queda.
- **D60-13 — Si el desglose falla,** la cuenta se ve igual que antes: el saldo no depende de él. En el detalle se ofrece reintentar.

## Fuera de alcance

- Listar qué sobres y qué recurrentes tiene cada cuenta: "Apartado en sobres" y "Recurrentes pendientes" enlazan a `/funds` y `/recurring`.
- El historial de `/categories/[id]`, que tiene su propia paginación.

## Pruebas

- D60-1, D60-6: sin sobres, con sobre, disponible negativo, sobre archivado, cuenta ajena.
- D60-7: varias cuentas y monedas, y una regla pagada con sobre: la suma de las filas es la del dashboard.
- D60-2, D60-9, D60-10, D60-13: componente del desglose y detalle de cuenta.
- D60-3, D60-11: tarjeta con y sin compromisos.
- D60-4, D60-12: 5 filas, desplegar, plegar; sin botón con 5 o menos.
- D60-5: destino del enlace.
- D60-8: invalidar `dashboard.summary()` refresca el desglose.

## Orden de ejecución

1. `[backend]` `services/recurring.py`, `services/funds.py`, `schemas/accounts.py`, `api/accounts.py` y tests (D60-1, D60-6, D60-7). Depende de: —
2. `[frontend]` Tipos, `queryKeys`, `useAccountsAvailability` y `AccountAvailability` (D60-8, D60-10). Depende de: 1
3. `[frontend]` `accounts/page.tsx` (D60-3, D60-11, D60-13). Depende de: 2
4. `[frontend]` `accounts/[id]/page.tsx`: desglose, historial y anillos (D60-2, D60-4, D60-5, D60-9, D60-12, D60-13). Depende de: 2
5. `[docs]` `API_REFERENCE.md`, `API_CONTRACT.md`, `STATE_AND_FETCHING.md`, `BUSINESS_RULES.md`, `hechos-por-fase.md`, changelog y roadmap. Depende de: 3, 4
6. `[verif]` Navegador, `/run-tests`, revisión y `/analyze-spec 60 cierre`. Depende de: 5
