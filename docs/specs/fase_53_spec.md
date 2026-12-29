# Fase 53 — Sobres y presupuestos

> **Estado:** aprobada por el dueño (2026-12-29, dos rondas de `/grilling`), implementada (2026-12-29).
> **Rama:** `fase-53-sobres-y-presupuestos`. Con migración: una columna opcional en `fund_entries`.

## Problema

1. Un gasto pagado con un sobre empuja el presupuesto y sus avisos como cualquier otro, aunque esa plata ya estuviera
   apartada (Fase 36, D8). Los avisos suenan por gastos ya previstos.
2. Un aporte o retiro se puede duplicar: si la respuesta se pierde, el reintento lo repite (Fase 35, D7).

## Decisiones del dueño

- **D53-1 — Qué cuenta.** Los presupuestos y sus avisos cuentan solo la parte **no** cubierta por el sobre. Un gasto de 100 con
  80 del sobre cuenta 20. Reemplaza la D8 de la Fase 36.
- **D53-2 — Se muestra lo excluido.** Junto a lo gastado, "+ 80 con sobres".
- **D53-3 — Todos los meses**, también los pasados.
- **D53-4 — Lo demás no cambia.** Total de la categoría, Analítica y resumen semanal siguen con el gasto completo. Los avisos
  ya enviados no se tocan.
- **D53-5 — Aportes y retiros** aceptan una clave de idempotencia opcional, única por usuario, guardada en `fund_entries`.
  El frontend reusa la misma al reintentar. `IdempotencyKey` no cambia.

## Decisiones del agente

- **D53-6 — Contrato.** En `budgets-progress`, `spent` pasa a ser lo que cuenta, para que `spent`, `remaining` y `percentage`
  cuadren entre sí, y se añade `fund_covered`. *Alternativa:* dejar `spent` completo y añadir otro campo; se descartó
  porque cada pantalla que muestra "X de Y" tendría que cambiar de campo, y la que se olvidara mentiría.
- **D53-7 — Misma clave, otros datos: `409`.** Se comparan sobre, tipo, monto y nota contra la entrada guardada, sin hash
  aparte. *Alternativa:* devolver la primera en silencio; se descartó porque ocultaría un aporte que nunca se hizo.
- **D53-8 — La clave cambia si cambias los datos.** En el modal, reintentar lo mismo reusa la clave; tras editar monto o nota
  va una nueva. Si no, corregir el monto tras un error daría siempre `409`.
- **D53-9 — Borrar un sobre** borra su libro, así que sus gastos vuelven a contar completos en el presupuesto. Es lo que ya
  hace la Fase 36 ("quedan como gasto normal"). No se evalúan avisos en ese momento.

- **D53-10 — Tope por gasto.** Lo cubierto nunca supera el monto del gasto. Un gasto de un sobre archivado se puede bajar sin
  tocar el libro (Fase 36, D16), y el exceso descontaría de los demás gastos.

## Modelo

`fund_entries.idempotency_key` `String(255)` nula, con índice único parcial `(user_id, idempotency_key)` donde no es nula.

## Contrato

- `GET /dashboard/budgets-progress`: `spent` sin lo cubierto por sobres; nuevo `fund_covered`.
- `POST /funds/{id}/contributions` y `/withdrawals`: encabezado opcional `Idempotency-Key` (máx. 255). Repetida con los mismos datos
  devuelve el movimiento original; con otros, `409`.

## Pruebas

- Presupuesto con cobertura parcial, total y sin sobre; mes pasado; dos monedas; edición que quita el sobre; borrar el sobre.
- Aviso: no salta por lo cubierto y sí por el resto; quitar el sobre puede dispararlo.
- Categoría, Analítica y resumen semanal intactos.
- Clave: reintento, otros datos, otro sobre, otro usuario, sin clave, retiro que vacía el sobre, concurrencia.

## Orden

1. Modelo, migración y backend con pruebas. 2. Contratos y tipos. 3. Frontend. 4. Navegador, revisión y docs.
