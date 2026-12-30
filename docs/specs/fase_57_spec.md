# Fase 57 — Presupuestos y avisos

> **Estado:** aprobada por el dueño (2026-12-30, ticket `.scratch/qa-2026-12-29/issues/05-presupuestos.md`).
> **Rama:** `fase-57-presupuestos`. Backend, con migración (`pg_dump` previo), y un texto del formulario.

## Problema

Mirar un mes en Presupuestos congela sus montos o crea presupuestos en meses cerrados (QA-047). Cambiar un recurrente hace
reaparecer el original (QA-053). Los avisos se repiten, se callan o confunden (QA-054, QA-055, QA-056 y decisiones 6 y 11).

## Decisiones del dueño

- **D57-1 — El límite se propaga.** Al cambiar el límite de un presupuesto recurrente, lo reciben los meses posteriores ya generados
  de su serie (categoría y moneda) que conserven el monto anterior. Los ajustados a mano no se tocan.
- **D57-2 — Meses cerrados.** Abrir un mes ya cerrado no crea presupuestos.
- **D57-3 — Lápida al mover.** Cambiar la categoría, la moneda o el mes de una fila recurrente deja una lápida en su lugar de origen, como
  al borrarla (QA-024). La serie de origen sigue en los meses siguientes.
- **D57-4 — Memoria del aviso.** El umbral ya avisado se guarda en el presupuesto. Vaciar la bandeja no repite avisos. Vuelve a 0
  si cambia la categoría, la moneda, el mes o el límite.
- **D57-5 — Gastos con fecha futura.** El job horario reevalúa los presupuestos del mes en curso.
- **D57-6 — Texto.** El aviso nombra el mes cuando no es el actual, y el porcentaje se trunca.
- **D57-7 — Resumen semanal.** No dice "no registraste gastos" si los hubo en otra moneda.

## Decisiones del agente

- **D57-8 — Columna.** `budgets.alerted_threshold` (`Integer`, `NOT NULL`, 0 por defecto): 0, 80 o 100. No sale en la API.
- **D57-9 — Datos existentes.** La migración la rellena con el mayor umbral entre los avisos de cada presupuesto.
- **D57-10 — Un solo aviso.** El motor marca el umbral con un `UPDATE` condicionado a que siga siendo menor y a que el presupuesto no
  haya cambiado desde que se evaluó. Solo quien lo marca crea el aviso, en el mismo commit. Se elimina el índice único
  `uq_notifications_budget_type_active`: impediría avisar otra vez después de cambiar el límite.
- **D57-11 — Guarda única.** La condición de D57-2 va dentro de `ensure_recurring_budgets_for_period`, con el mes actual en la zona del
  usuario. *(Recomendación del ticket.)* Sobran las de quienes la llaman.
- **D57-12 — Cuándo se propaga.** Solo si la fila era y sigue siendo recurrente, y no cambió de categoría, moneda ni mes. Las filas que
  reciben el límite reinician su aviso. Vale también al editar un mes cerrado.
- **D57-13 — Job aparte.** `budget_alerts`, al arrancar y cada hora, con el mismo registro que el resumen semanal. El fallo de un usuario
  no detiene a los demás.
- **D57-14 — Texto del resumen.** "La semana pasada no registraste gastos en COP, pero sí en USD." *(Recomendación del ticket.)*
- **D57-15 — Comparación exacta.** El umbral se decide con `Decimal`: 79,999 % no es 80 %.
- **D57-16 — Texto del formulario.** "Repetir cada mes" explica que cambiar el monto también lo cambia en los meses siguientes ya creados.
- **D57-17 — Sin lápida al adelantar.** Si la fila solo pasa a un mes anterior, su mes de origen no lleva lápida: la propia serie lo
  genera. Así, deshacer un cambio de mes equivocado no deja un mes sin presupuesto. *(Sale de la revisión.)*
- **D57-18 — Fin de la serie.** El límite no se propaga más allá del primer mes posterior que no se repite: un recurrente que
  empiece después es otra serie. *(Sale de la revisión.)*
- **D57-19 — Bloqueo al editar.** `PUT` lee la fila con `FOR UPDATE`, para no perder el reinicio del aviso si el job la marca a la
  vez. *(Sale de la revisión.)*

## Límites aceptados

- Si vaciaste la bandeja antes de desplegar, no queda rastro de esos avisos: un presupuesto del mes que siga pasado avisa una vez más.
- Un gasto con fecha del último día del mes no avisa si el equipo estuvo apagado hasta el mes siguiente.
- Como el job reevalúa cada hora, bajar el límite por debajo de lo gastado avisa en menos de una hora, sin registrar nada.
- Mover una fila **no** recurrente no deja lápida: si un mes anterior de la serie se repite, el original reaparece.

## Contrato

No cambian los campos. Sí el comportamiento de `PUT /budgets/{id}` (D57-1, D57-3) y de `GET /budgets/?month=&year=` (D57-2).

## Pruebas

- Propagación: el monto anterior, uno ajustado a mano, otra moneda u otra categoría, corte de la serie y cambio de categoría a la vez.
- Mes cerrado, también con la zona del usuario. Lápida al mover categoría, moneda y mes, y mes siguiente generado.
- Avisos: bandeja vacía, cambio de límite, mes, categoría y moneda, 80 y luego 100, fecha futura con el job, dos evaluaciones a la vez en
  Postgres, presupuesto editado durante la evaluación, un usuario que falla.
- Texto: mes cerrado, 99,6 %, 79,999 %. Resumen semanal con gasto solo en otra moneda.
- Migración: relleno y vuelta atrás. Navegador: cambiar el límite de diciembre con enero ya abierto.

## Orden de ejecución

1. `[backend]` Columna, índice y migración, con prueba (D57-4, D57-8, D57-9, D57-10). Depende de: —
2. `[backend]` Recurrencia: `core/budget_recurrence.py` y `api/budgets.py` (D57-1 a D57-3, D57-11, D57-12, D57-17 a D57-19). Depende de: 1
3. `[backend]` Avisos y job: `core/budget_alerts.py` y `main.py` (D57-4 a D57-6, D57-10, D57-13, D57-15). Depende de: 1
4. `[backend]` Resumen semanal: `core/weekly_summary.py` (D57-7, D57-14). Depende de: —
5. `[frontend]` Texto de `budgets/page.tsx` (D57-16). Depende de: 2
6. `[docs]` `BUSINESS_RULES.md`, `API_REFERENCE.md`, `API_CONTRACT.md`, `hechos-por-fase.md`, changelog, TODO y ticket. Depende de: 2, 3, 4
7. `[verif]` Navegador, `/run-tests`, revisión y `/analyze-spec 57 cierre`. Depende de: 5, 6
