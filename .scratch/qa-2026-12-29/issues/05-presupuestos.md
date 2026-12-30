# 05 — Presupuestos y avisos (Fase 57)

Status: resolved
Blocked by: 02
Flujo: completo (`docs/specs/fase_57_spec.md`), con migración (skill `alembic-migration`).
Hallazgos: QA-047, QA-053, QA-054, QA-055, QA-056 y decisiones 6 y 11.

## Ya decidido con el dueño (2026-12-30)

- **QA-047:** al cambiar el límite de un presupuesto recurrente, se propaga a los meses posteriores ya generados de la misma
  serie que conserven el monto anterior. Los que se ajustaron a mano no se tocan. Además, abrir un mes ya cerrado no crea
  presupuestos.
- **QA-053:** al cambiar categoría, moneda o mes de una fila recurrente queda una lápida en la serie de origen, para que no
  reaparezca ese mes. Mismo mecanismo que QA-024 (`core/budget_recurrence.py`).
- **QA-054 y decisión 6:** el umbral ya avisado se guarda en el presupuesto, no en la fila de `notifications`. Se reinicia si
  cambia la categoría, la moneda, el mes o el límite. Vaciar la bandeja no repite avisos.
- **QA-055:** el job horario reevalúa los presupuestos del mes, para avisar de gastos con fecha futura cuando llega su día.
- **QA-056:** el aviso nombra el mes cuando no es el actual, y el porcentaje se trunca en vez de redondearse.
- **Decisión 11:** el resumen semanal no dice "no registraste gastos" si los hubo en otra moneda.

## Por resolver en la spec

- **Datos existentes.** La migración debe rellenar el umbral con los avisos ya enviados; si no, el primer arranque los repite.
- **Meses cerrados.** `ensure_recurring_budgets_for_period` la llaman `api/budgets.py`, `api/dashboard.py` y
  `core/budget_alerts.py`, que ya se protege. Recomendación: la condición va dentro de la función, con el mes actual en la
  zona del usuario.
- **Texto de la decisión 11.** Recomendación: decir que no hubo gastos en la moneda principal pero sí en otras.
- **Concurrencia.** El job y un gasto pueden cruzar el umbral a la vez: el aviso debe seguir saliendo una sola vez.

## Tests

- `backend/tests/test_qa_cifras.py`: `test_h1_*`, `test_h1b_*`, `test_h2_*`, `test_h3_*` y `test_h5_*`.
- `backend/tests/test_qa_perifericos.py`: `test_aviso_borrado_*`, `test_subir_el_limite_*`, `test_presupuesto_movido_*`,
  `test_aviso_de_un_mes_cerrado_*`, `test_el_aviso_del_80_*` y `test_gasto_con_fecha_futura_*`.

La decisión 11 no tiene test: hay que escribirlo.

## Docs

`BUSINESS_RULES.md` acepta hoy que el `GET` cree filas porque "la app no lo llama con período"; ya no es cierto. También
`API_REFERENCE.md` y `API_CONTRACT.md`. Avisar en el PR que desplegarlo exige un `pg_dump` previo.
