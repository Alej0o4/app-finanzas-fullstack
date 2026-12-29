# Fase 52 — Recurrentes pagados a mano

> **Estado:** aprobada por el dueño (2026-12-29, dos rondas de `/grilling`), implementada (2026-12-29).
> **Rama:** `fase-52-recurrentes-pagados`. Con migración: dos columnas opcionales en `transactions`.
> **Origen:** `docs/TODO.md` ("Libre este mes" resta dos veces un recurrente pagado a mano). La Fase 48 sigue reservada.

## Problem Statement

Si registro el arriendo a mano en vez de confirmarlo desde "Por confirmar", la app no sabe que es el mismo: el gasto ya
bajó el saldo y la regla sigue restando en "Libre este mes". Antes del vencimiento ni siquiera puedo saltar la ocurrencia.

## Solution

Al guardar un movimiento parecido a un recurrente pendiente, la app pregunta si es ese pago. En Recurrentes, "Ya lo
pagué" permite elegir el movimiento. En los dos casos la ocurrencia queda resuelta sin crear otra transacción.

## Implementation Decisions

- **D52-1 — Nunca se enlaza sin confirmar (dueño).** La app sugiere; el dueño decide.
- **D52-2 — Parecido (dueño).** Mismo tipo, cuenta y categoría, monto a ±25 % del de la regla y fecha a 10 días o menos
  de la ocurrencia (3 si es semanal).
- **D52-3 — Qué ocurrencia.** Siempre la más antigua sin resolver de una regla activa, vencida o que venza hasta el último
  día del mes en curso. Gastos e ingresos.
- **D52-4 — Elección manual (dueño).** El botón también ofrece otros movimientos del mismo tipo y moneda, desde el
  primer día del mes de la ocurrencia. Hasta 100, primero los parecidos.
- **D52-5 — Vínculo guardado (dueño).** `transactions.recurring_rule_id` y `recurring_occurrence`. También lo guarda
  "Confirmar". Un movimiento enlazado no se vuelve a sugerir ni a enlazar (`409`).
- **D52-6 — Sin deshacer (dueño).** Borrar el movimiento no reabre la ocurrencia, igual que con "Confirmar". Borrar la
  regla deja el movimiento intacto y sin vínculo (`ON DELETE SET NULL`).
- **D52-7 — No cambia nada más (dueño).** Ni el monto de la regla, ni el saldo, ni el sobre. Si la regla usa un sobre y el
  gasto no, el diálogo lo avisa.
- **D52-8 — API.** `GET /recurring/match/{transaction_id}` (la regla parecida o `null`),
  `GET /recurring/{id}/payment-candidates` y `POST /recurring/{id}/link` con `occurrence_date` y `transaction_id`.
  `RecurringResponse` gana `can_link`. Locks: regla → transacción.
- **D52-9 — Aviso al guardar (dueño).** Un diálogo después de guardar, en los dos formularios. Si el ingreso también se
  puede repartir en sobres, primero sale este y luego el del reparto. Si la consulta falla, no se muestra nada.
- **D52-10 — Botón.** En "Por confirmar" y, si aún no vence y `can_link`, en la tarjeta de la regla: "Ya lo pagué" o "Ya lo recibí".

## Decisiones tomadas por el agente

- **Varias reglas parecidas:** se propone la de monto más cercano; a igual monto, la de fecha más cercana. Mostrar una
  lista convertiría un aviso rápido en otro formulario, y el botón cubre el caso raro.
- **`ON DELETE SET NULL`** además de soltar el vínculo al borrar la regla: así el borrado de usuario no lo repite. El
  `UPDATE` explícito hace falta en SQLite (suite sin Docker) y conserva `updated_at`.
- **Editar un movimiento enlazado** a otro tipo u otra moneda suelta el vínculo, sin reabrir la ocurrencia: ya no puede ser
  ese pago. Se prefirió a rechazar la edición, que obligaría a borrarlo y volverlo a crear.
- **El vínculo no se muestra en la lista de movimientos.** No cambia ninguna decisión del dueño y agregaría ruido.

## Testing Decisions

- **Por la API:** "Libre este mes" deja de restar tras enlazar; límites de monto y fecha; semanal; ingreso; regla pausada;
  ocurrencia del mes siguiente; movimiento ajeno, borrado, de otra moneda u otro tipo; doble enlace; confirmar guarda el
  vínculo; borrar la regla; borrar el usuario.
- **Concurrencia:** dos enlaces simultáneos de la misma ocurrencia resuelven una sola.
- **Navegador:** los dos formularios, el botón y la cola con el reparto, a 1280 y 390 px.

## Out of Scope

- Enlazar pagos de ocurrencias del mes siguiente o deshacer un enlace.

## Orden de ejecución

1. [backend] Migración, servicio, rutas y tests — D52-1 a D52-8.
   Depende de: —
2. [docs] `API_REFERENCE.md`, `API_CONTRACT.md` y tipos generados — D52-8.
   Depende de: 1
3. [frontend] Diálogo al guardar, modal del botón y módulo compartido de presentación — D52-9, D52-10.
   Depende de: 2
4. [verif] `/run-tests`, build, navegador y revisión de código.
   Depende de: 3
5. [docs] `BUSINESS_RULES.md`, `STATE_AND_FETCHING.md`, `hechos-por-fase.md`, `TODO.md` y `CHANGELOG.md`.
   Depende de: 4
