# Fase 47 — "Págate primero"

> **Estado:** aprobada por el dueño (2026-12-23), implementada (2026-12-23).
> **Rama:** `fase-47-pagate-primero`. Con migración (una columna) y cambios en la API.
> **Origen:** `docs/VISION_FINANZAS_RESPONSABLES.md` §2.6.

## Problem Statement

1. Apartar dinero depende de acordarse de entrar a cada sobre y aportar.
2. Solo los sobres con fecha objetivo sugieren un aporte. El fondo de emergencia y las metas sin fecha no sugieren nada.
3. Nada en la app dice qué parte de los ingresos del mes se ahorró.

## Solution

1. Después de guardar un ingreso, un diálogo propone repartirlo en los sobres de esa cuenta, con montos editables.
2. Un sobre sin fecha puede llevar un aporte mensual fijo.
3. El dashboard muestra la tasa de ahorro del mes bajo el balance.

## User Stories

1. Como dueño, quiero que al registrar un ingreso la app me proponga cuánto apartar en cada sobre.
2. Como dueño, quiero cambiar los montos, dejar un sobre por fuera o decir "Ahora no".
3. Como dueño, quiero la misma propuesta al confirmar un ingreso recurrente.
4. Como dueño, quiero fijar cuánto aportar al mes a mi fondo de emergencia, para que también entre en el reparto.
5. Como dueño, quiero que el segundo ingreso del mes solo proponga lo que falta.
6. Como dueño, quiero que, si el ingreso no alcanza, el fondo de emergencia vaya primero.
7. Como dueño, quiero ver qué porcentaje de mis ingresos del mes no gasté.

## Implementation Decisions

### Aporte mensual fijo

- **D47-1 — Columna (dueño).** `funds.monthly_contribution`, `Numeric(14,2)`, nullable, CHECK `> 0`. Se acepta al crear y
  al editar; `null` lo quita.
- **D47-2 — Aporte mensual o fecha.** Los dos a la vez son `422`, evaluado sobre el estado final de la edición. En el
  formulario, el campo solo se ve sin fecha objetivo; poner una fecha lo quita.
- **D47-3 — Cuota del mes.** *(Reemplazada por D56-1, D56-2 y D56-6.)* `min(aporte − neto manual del mes, lo que falta para la meta)`; `null` si no es positiva. El
  neto manual son los aportes menos los retiros del mes, **sin** las entradas de gastos pagados con el sobre: usar el
  fondo de emergencia no infla la cuota. Sin meta calculable no hay tope.
- **D47-4 — Mismos campos.** Se devuelve en `required_contribution`; `next_month_contribution` es
  `min(aporte, lo que falta)`. Los sobres con fecha no cambian.
- **D47-5 — "Pagado".** Un sobre con aporte mensual nunca se muestra como "Pagado": si se vacía, hay que reponerlo.

### Reparto

- **D47-6 — Cuándo (dueño).** Después de guardar un ingreso (modal completo, captura rápida y `/capture`) o de confirmar
  un ingreso recurrente. El ingreso ya está guardado: si la propuesta falla o viene vacía, no se muestra nada.
- **D47-7 — Qué ingresos.** Los del mes en curso (zona del usuario) con categoría de ingreso. Un ingreso en una categoría
  de gasto es un reembolso y no propone. Las transferencias y la redención de un CDT tampoco.
- **D47-8 — Qué sobres (dueño).** Los activos respaldados por la cuenta del ingreso, con cuota pendiente y no "pagados"
  (saldo 0 con gastos enlazados y sin aporte mensual).
- **D47-9 — Cuánto (dueño).** Toda la cuota pendiente del mes. Un segundo ingreso propone solo lo que falte.
- **D47-10 — Prioridad (dueño).** Fondo de emergencia, luego sobres con fecha (la más cercana primero) y al final sobres sin
  fecha; a igualdad, por id. Se asigna en ese orden hasta agotar el ingreso. Los que no alcanzan salen en 0.
- **D47-11 — `GET /funds/split-proposal?transaction_id=`.** Devuelve `transaction_id`, `currency`, `income` e `items`
  (`fund_id`, `name`, `kind`, `suggested` = cuota pendiente, `amount` = monto propuesto). Un ingreso que no califica da
  `items: []`. Transacción ajena, inexistente o borrada: `404`.
- **D47-12 — `POST /funds/split`.** Body `{transaction_id, items: [{fund_id, amount}]}`. Crea un `contribution` por sobre, o
  ninguno. `422` si el ingreso no califica, si la suma lo supera, si un sobre se repite o si es de otra cuenta; `404` si es
  ajeno; `409` si está archivado. Acepta sobres de la cuenta que no estaban en la propuesta. Responde `204`. Acepta
  `Idempotency-Key`: repetir la clave con el mismo reparto no aporta otra vez; con otros montos, `409`.
- **D47-13 — Locks.** Transacción → sobres por id. Compatible con transacción → sobre → cuentas.
- **D47-14 — Sin vínculo.** Los aportes no guardan el ingreso: borrarlo no los deshace. Si la cuenta queda corta, sale el
  aviso de "sobre sin respaldo".
- **D47-15 — Diálogo.** `IncomeSplitDialog`, montado en el layout del dashboard y abierto desde un store de UI con el id del
  ingreso, para sobrevivir al cierre del formulario y a la redirección desde `/capture`. Un monto vacío o en 0 omite el
  sobre. Muestra cuánto se aparta y cuánto queda del ingreso: es la suma de lo que se está escribiendo, y el backend valida.
- **D47-16 — Invalidaciones.** Repartir invalida `funds.all()`, `funds.details()` y `dashboard.summary()`.

### Tasa de ahorro

- **D47-17 — Cálculo (dueño).** `savings_rate = (ingresos − gastos) / ingresos × 100`, a un decimal, en
  `GET /dashboard/summary`. Moneda principal y las mismas cifras de `monthly_flow_balance`. `null` sin ingresos; puede ser
  negativa. Un gasto pagado con sobre cuenta como gasto.
- **D47-18 — Dónde.** Una línea bajo el balance del mes, también en meses cerrados. Positiva: "Ahorraste el 23 % de tus
  ingresos". Negativa: "Gastaste un 30 % más de lo que ingresaste". Sin ingresos no aparece.

### Migración

- **D47-19.** Una revisión aditiva con `downgrade`. Antes de desplegar, `pg_dump`.

## Testing Decisions

Los tests ejercitan la API, como los de sobres; la asignación por prioridad, además, como función pura.

- **Cuota (D47-1 a D47-5):** parcial, cumplida, tope por meta, emergencia sin historial, retiro manual, gasto del sobre en
  el mes; aporte y fecha juntos al crear y al editar; quitar el aporte.
- **Propuesta (D47-7 a D47-11):** orden y prioridad con ingreso insuficiente; segundo ingreso; reembolso, gasto, mes pasado,
  otra cuenta, archivado y pagado; transacción ajena; una zona donde el día UTC y el local caen en meses distintos.
- **Reparto (D47-12 a D47-14):** crea todo; no crea nada si un sobre falla; suma mayor al ingreso; repetido; saldo de la
  cuenta intacto. Concurrencia: repartos cruzados y reparto contra borrado de un sobre.
- **Tasa (D47-17):** positiva, negativa, sin ingresos, otra moneda ignorada.
- **Seed:** el fondo de emergencia lleva aporte mensual.
- **Frontend:** vitest para el resumen de lo escrito (función pura en `lib/`). Lo demás, en el navegador a 1440 y 390 px.

## Out of Scope

- Reparto automático sin confirmar, porcentajes por ingreso y transferencias entre cuentas para respaldar un sobre.
- Reabrir la propuesta tras "Ahora no": queda "Aportar" en cada sobre.
- Historial de la tasa de ahorro (cierre de mes, Fase 48).

## Orden de ejecución

1. [backend] Columna, migración, esquemas y cuota mensual, con tests — D47-1 a D47-4, D47-19.
   Depende de: —
2. [backend] Propuesta y reparto, con tests y concurrencia — D47-7 a D47-14.
   Depende de: 1
3. [backend] `savings_rate` y seed, con tests — D47-17.
   Depende de: 1
4. [docs] `API_REFERENCE.md`, `API_CONTRACT.md`, `types/api.ts` y tipos generados — D47-1, D47-11, D47-12, D47-17.
   Depende de: 2, 3
5. [frontend] Campo del sobre y estado "Pagado" — D47-2, D47-5.
   Depende de: 4
6. [frontend] Diálogo, store e invalidaciones — D47-6, D47-15, D47-16.
   Depende de: 5
7. [frontend] [P] Tasa de ahorro en el dashboard — D47-18.
   Depende de: 4
8. [verif] `/run-tests`, `pnpm build`, navegador y revisión de código.
   Depende de: 6, 7
9. [docs] `BUSINESS_RULES.md`, `STATE_AND_FETCHING.md`, `hechos-por-fase.md`, `CHANGELOG.md`, `ROADMAP.md`, `TODO.md` y
   la visión.
   Depende de: 8

## Decisiones resueltas con el usuario (2026-12-23)

| Pregunta | Decisión |
| --- | --- |
| ¿Cuándo aparece la propuesta? | Diálogo tras guardar (D47-6). |
| ¿Cómo entran los sobres sin fecha? | Aporte mensual fijo (D47-1). |
| ¿Qué sobres se proponen? | Los de la cuenta del ingreso (D47-8). |
| ¿Qué mide la tasa de ahorro? | Lo que no se gastó (D47-17). |
| ¿Y con varios ingresos al mes? | El primero propone todo lo que falta (D47-9). |
| ¿Quién recibe primero si no alcanza? | El fondo de emergencia (D47-10). |

Las demás las propuso el agente y el dueño las aprobó con el plan el 2026-12-23.

## Desviaciones y hallazgos de la implementación

Los cuatro salieron de la revisión de código:

- **Idempotencia en `POST /funds/split`:** si se perdía la respuesta, reintentar aportaba dos veces. Reutiliza
  `idempotency_keys`, sin otra migración. Por eso responde `204` y no las entradas.
- **Cola en el store:** confirmar dos ingresos recurrentes seguidos perdía la primera propuesta.
- **Propuesta vacía o fallida:** se quita de la cola; antes el diálogo podía salir mucho después.
- **Cierre bloqueado durante el envío:** cerrar con la petición en curso ocultaba si había funcionado.
