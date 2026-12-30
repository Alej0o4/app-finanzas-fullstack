# 04 — Sobres (Fase 56)

Status: resolved
Flujo: completo (`docs/specs/fase_56_spec.md`): cambia reglas de `BUSINESS_RULES.md`.
Hallazgos: QA-048 y decisiones 4, 5, 7 y 8.

Cambian cuotas y metas que el dueño ve hoy. Ningún saldo de cuenta puede cambiar.

## Ya decidido con el dueño (2026-12-30)

- **QA-048:** la cuota del mes cuenta solo aportes y retiros manuales en todos los sobres, no solo en los de aporte fijo
  (`solo_manuales=True` en `services/funds.py`).
- **Decisión 7:** retirar ahorro de meses anteriores no infla la cuota. Con aporte fijo de 100.000 y un retiro de 500.000,
  pide 100.000 y no 600.000. Reemplaza D47-3.
- **Decisión 4:** `promedio_gasto_mensual` excluye solo la parte que cubrió el sobre, no el gasto entero. Ejemplo: tres
  meses de 1.200.000 con un gasto de 900.000 del que el sobre cubrió 100.000 dan un promedio de 1.166.667, no de 900.000.
  Reemplaza D11 de la Fase 36.
- **Decisión 5:** un sobre con meta está "pagado" si su saldo es 0 y lo gastado con él llega al 80 % de la meta. Con meta de
  1.200.000: 100.000 gastados, pendiente; 1.100.000, pagado. Sin meta sigue como hoy, y con aporte mensual nunca está
  "pagado" (D47-5).
- **Decisión 8:** al rebajar o borrar un gasto cuyo sobre está archivado, se corrige lo aplicado. El dinero queda libre en la
  cuenta, no en el sobre. Reemplaza esa parte de D16 de la Fase 36.

## Por resolver en la spec

- **Ciclo actual, para la decisión 5.** Si el mismo sobre se reutiliza cada año, los gastos del año pasado no deben contar.
  Falta definir desde cuándo se cuenta. Recomendación: buscar primero una regla que salga de los datos actuales (por ejemplo,
  la última vez que el sobre volvió a recibir aportes tras quedar en 0) y añadir una columna solo si no alcanza.
- **Cómo registrar la decisión 8.** El saldo del sobre es la suma de sus entradas: devolver con un `adjustment` dejaría saldo
  en un sobre archivado. Hace falta que lo aplicado baje y el saldo siga igual, sin que la compensación cuente como retiro
  manual en la cuota.
- **Decisión 7 en sobres con fecha objetivo.** Recomendación: el mismo criterio; lo retirado se reparte entre los meses que
  quedan.
- **Una sola regla de "pagado".** Hoy está dos veces: `_esta_pagado` en `services/funds.py` y
  `frontend/components/funds/fundPresentation.tsx`, que la deduce del saldo y los gastos enlazados. Recomendación: que la
  calcule el backend y la exponga en la respuesta del sobre. Cambia el contrato: van los dos documentos de API.

## Tests

- `backend/tests/test_qa_sobres.py`: los tres `test_bug_*`, `test_control_sobre_con_aporte_fijo_ignora_gastos`,
  `test_info_promedio_excluye_gasto_cubierto_parcialmente` y `test_secuencia_aleatoria_contra_modelo`.
- `backend/tests/test_qa_sobres_huecos.py`: `test_archivado_bajar_subir_categoria_borrar` y
  `test_info_pagado_con_meta_casi_vacia`.

Los `test_info_*` y el de archivado describen la regla vieja: hay que ajustarlos a la nueva.

## Docs

`API_REFERENCE.md`, `API_CONTRACT.md`, `backend/docs/BUSINESS_RULES.md` ("Págate primero", fondo de emergencia, archivados) y `docs/agents/hechos-por-fase.md`.
