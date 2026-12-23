# Fase 45 — Dashboard más limpio

> **Estado:** implementada (2026-12-22), pendiente de revisión del dueño en la PR.
> **Rama:** `fase-45-dashboard-limpio`. Solo frontend: sin migración ni cambios de contratos de API.
> **Origen:** el dueño notó en el uso diario que el dashboard "se ha llenado". Eligió la opción A
> entre tres maquetas.

## Problem Statement

Cada fase sumó una tarjeta al dashboard: recurrentes (37), CDT y patrimonio (38), disponible real (35).
Hoy son siete bloques apilados a ancho completo, los anillos de presupuesto ocupan una fila por cada
cuatro y las categorías se listan todas. Para llegar a los últimos movimientos hay que bajar mucho.

## Solution

Dos columnas. Arriba, una franja única de pendientes; después balance y disponible real; luego
presupuestos y gastos por categoría lado a lado, en barras y resumidos; al final, los últimos
movimientos. El patrimonio total pasa a `/accounts`.

## User Stories

1. Como dueño, quiero ver mis pendientes en una sola línea, y que no ocupe lugar si no hay ninguno.
2. Como dueño, quiero ver primero los presupuestos más cerca del límite o ya pasados.
3. Como dueño, quiero comparar presupuestos y categorías sin desplazarme entre secciones.
4. Como dueño, quiero desplegar el resto sin salir del dashboard ni perder el mes que estoy mirando.
5. Como dueño, quiero ver mi patrimonio junto a mis cuentas, porque lo miro poco.

## Implementation Decisions

- **D45-1 — Disposición A (dueño).** Orden: encabezado, "Por revisar", balance (2/3) + disponible real (1/3),
  presupuestos | categorías, últimos movimientos. En el celular, una sola columna en ese orden.
- **D45-2 — Patrimonio en Cuentas (dueño).** `NetWorthLine` sale del dashboard y va bajo "Balance Total" en
  `/accounts`. Lee la misma query `dashboard.summary()` del mes en curso, que ya invalidan las mutaciones de
  cuentas, transacciones y CDT.
- **D45-3 — `ReviewStrip`.** Reemplaza `PendingRecurringCard` y `DueCdtCard`, que se eliminan. Como antes, no
  ocupa lugar mientras carga, si falla o si no hay nada.
- **D45-4 — Presupuestos en barras.** `BudgetProgressBars` ordena por `percentage` descendente y muestra 4. Los
  umbrales no cambian (80 % advertencia, 100 % peligro) y el porcentaje no se topa. Muestra gastado y límite, no
  "quedan X": esa cifra no la entrega el backend y el frontend no calcula montos. `BudgetRing` sigue en los
  detalles de cuenta y de categoría.
- **D45-5 — Categorías resumidas.** 5 filas, en el orden del backend. No se muestra la suma de "otras", por la
  misma razón que en D45-4.
- **D45-6 — "Ver N más" despliega en el mismo sitio** en ambas secciones y respeta el mes visible. El enlace
  "Ver presupuestos" solo sale en el mes en curso, porque `/budgets` no lee el mes de la URL.
- **D45-7 — Menos adorno.** Se quitan el subtítulo, los íconos de sección, la flecha y la franja de color del
  balance. El balance conserva el color: verde si es positivo y rojo si es negativo.

## Testing Decisions

Vitest solo cubre `lib/`, y esta fase no agrega lógica ahí. Se verifica en el navegador con el seed, a 1440 y
390 px: mes en curso, mes pasado y mes sin datos, desplegar y plegar, enlaces, y patrimonio en `/accounts`.

## Out of Scope

- Cambios en el backend, en Analítica o en `/budgets`.
- Elegir qué bloques se ven o reordenarlos.

## Orden de ejecución

1. [frontend] `SectionCard`, `ReviewStrip`, `BudgetProgressBars` y límite en `CategoryBreakdownBars` — D45-3 a D45-6.
   Depende de: —
2. [frontend] Componer el dashboard y mover `NetWorthLine` a `/accounts` — D45-1, D45-2, D45-7.
   Depende de: 1
3. [verif] eslint, prettier, tsc, vitest, `pnpm build` y recorrido en el navegador.
   Depende de: 2
4. [docs] `COMPONENTS_GUIDE.md`, `STATE_AND_FETCHING.md`, `ARCHITECTURE.md`, `hechos-por-fase.md`, `CHANGELOG.md`,
   `ROADMAP.md`, `VISION_FINANZAS_RESPONSABLES.md`.
   Depende de: 3

## Decisiones resueltas con el usuario (2026-12-22)

| Pregunta                               | Decisión                                     |
| -------------------------------------- | -------------------------------------------- |
| ¿Qué disposición de las tres maquetas? | La A, dos columnas (D45-1).                  |
| ¿El patrimonio sigue en el dashboard?  | No lo mira a menudo; pasa a Cuentas (D45-2). |

D45-3 a D45-7 las propuso el agente; el dueño las revisa en la PR.
