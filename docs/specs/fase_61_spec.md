# Fase 61 — Analítica responde a las categorías ocultas

> **Estado:** aprobada por el dueño (2026-12-30).
> **Rama:** `fase-61-analitica-categorias`, sobre `fase-60-sobres-por-cuenta`. Backend, sin migración, y frontend.

## Problema

En Analítica se puede ocultar una categoría desde la leyenda de la dona, pero solo cambia la dona: ingresos, gastos, balance, tasa de ahorro
y flujo de caja siguen contándola. No se puede responder "¿cómo sería mi mes sin arriendo?".

## Decisiones resueltas con el usuario (2026-12-30)

- **D61-1 — Ocultar una categoría la quita de toda la página:** ingresos, gastos, planeado, balance, tasa de ahorro y flujo de caja.
- **D61-2 — Se quitan todos sus movimientos,** gastos e ingresos (p. ej. los reembolsos).
- **D61-3 — Se olvida al recargar.** No va en la URL ni en `localStorage`, para no volver otro día a cifras incompletas.
- **D61-4 — Con la referencia "Mi ingreso total",** el porcentaje de la dona usa el ingreso ya filtrado.
- **D61-5 — "Ver en Transacciones" del panel de una barra se queda** y una nota dice que ahí sí salen las categorías ocultas.

## Decisiones del agente

- **D61-6 — `exclude_category_id`, repetible,** en `GET /dashboard/cashflow-series` y `GET /transactions/`. Resta el backend, no el cliente.
  Un id inexistente o ajeno no filtra nada: no es un error.
- **D61-7 — `category-distribution` no lo recibe.** La leyenda necesita las ocultas, tachadas, para poder restaurarlas.
- **D61-8 — Aviso sobre las tarjetas:** "Sin contar: Arriendo, Mercado · Mostrar todas". Nombra también las ocultas que no salen en la dona
  actual (otro tipo o período), que si no serían imposibles de restaurar.
- **D61-9 — "Bruto" ya no borra lo oculto.** Antes lo hacía al tocarlo; ahora cambiaría todas las cifras sin decirlo.
- **D61-10 — Sin parpadeo:** al ocultar o mostrar, las cifras anteriores siguen a la vista hasta que llegan las nuevas, atenuadas y
  con el aviso en "Actualizando las cifras…" *(sale de la revisión)*. Al cambiar de período,
  cuenta o moneda no: ahí va el hueco de carga (QA-058).
- **D61-11 — La lista del panel de una barra también excluye las ocultas,** para que cuadre con su total. Si la barra se queda sin
  movimientos, el panel se cierra (D42-8).
- **D61-12 — El panel de una categoría no cambia:** muestra esa categoría aunque esté oculta.

## Fuera de alcance

- Excluir categorías en `/transactions` y en el dashboard.
- El filtro "solo estas categorías" del backlog, que sigue ahí.

## Pruebas

- D61-1, D61-2, D61-6: excluir una y varias, con reembolso, planeado, tasa de ahorro sin ingresos, cuenta y moneda; `total` y paginación de
  `/transactions/`; id ajeno.
- D61-1, D61-4, D61-7 a D61-10: página de Analítica: parámetro enviado, aviso, restaurar, "Bruto", valores anteriores a la vista.
- D61-5, D61-11, D61-12: panel de una barra y de una categoría con ocultas.
- D61-3: en el navegador.

## Orden de ejecución

1. `[backend]` `api/dashboard.py`, `api/transactions.py` y tests (D61-1, D61-2, D61-6, D61-7). Depende de: —
2. `[frontend]` `queryKeys`, `analytics/page.tsx`, `HiddenCategoriesNotice` y `CategoryDonutChart` (D61-1, D61-3, D61-4, D61-8 a D61-10). Depende de: 1
3. `[frontend]` `AnalyticsDetailPanel` y `useAnalyticsDetail` (D61-5, D61-11, D61-12). Depende de: 2
4. `[docs]` `API_REFERENCE.md`, `API_CONTRACT.md`, `STATE_AND_FETCHING.md`, `COMPONENTS_GUIDE.md`, `BUSINESS_RULES.md`, `hechos-por-fase.md`, changelog y
   roadmap. Depende de: 3
5. `[verif]` Navegador, `/run-tests`, revisión y `/analyze-spec 61 cierre`. Depende de: 4
