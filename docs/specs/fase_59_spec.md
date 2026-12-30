# Fase 59 — Recurrentes: reanudar y sugerencias

> **Estado:** aprobada por el dueño (2026-12-30, ticket `.scratch/qa-2026-12-29/issues/08-recurrentes.md`).
> **Rama:** `fase-59-recurrentes`. Backend, con migración (`pg_dump` previo), y frontend.

## Problema

Reanudar una regla descarta sus ocurrencias vencidas sin decirlo, incluidas las de antes de la pausa (decisión 3). Una sugerencia
aceptada vuelve si se renombra la regla (decisión 12) o si la descripción del cargo pasa de 100 caracteres (QA-065).

## Decisiones del dueño

- **D59-1 — Avisar al reanudar.** Si hay ocurrencias vencidas, se dice cuántas se descartan y se pide confirmación. Si no hay, se
  reanuda sin preguntar. Reanudar sigue saltando a la primera ocurrencia desde hoy (D11 de la Fase 37).
- **D59-2 — La regla recuerda su cargo.** Guarda la descripción del cargo del que salió la sugerencia. Renombrarla no la hace volver.
- **D59-3 — Nombres largos.** La comparación recorta los dos lados a 100 caracteres.

## Decisiones del agente

- **D59-4 — El número viene del backend.** `RecurringResponse.resume_discards`: ocurrencias desde `next_date` hasta ayer. La de hoy no
  cuenta, porque reanudar la conserva. Es 0 en una regla activa.
- **D59-5 — `recurring_rules.source_name`**, `String(100)` y `NOT NULL`. La migración la rellena con el nombre actual: una regla ya
  renombrada seguirá sugiriéndose.
- **D59-6 — Quién la escribe.** `POST /recurring/` acepta `source_name` opcional y el formulario manda el nombre de la sugerencia, porque
  se puede cambiar antes de guardar. Sin él se guarda el nombre inicial. `PUT` no la acepta.
- **D59-7 — Cuenta como ya recurrente** si coincide `source_name` o el nombre actual. Así, poner a una regla el nombre de un cargo
  sigue ocultando su sugerencia.
- **D59-8 — Agrupar por el nombre recortado.** Dos descripciones que solo difieren después del carácter 100 son el mismo cargo: si no,
  aceptar una ocultaría también la otra. Los espacios repetidos se unen antes de recortar.
- **D59-9 — Lo que pagó una regla no se sugiere.** Confirmar guarda el gasto con el nombre que la regla tenga ese día. Tras varios
  cambios de nombre, los intermedios no están en `name` ni en `source_name`: se descarta el grupo si su último cargo está enlazado a una
  regla. *(Sale de la revisión.)*

## Fuera de alcance

- Recordar las sugerencias descartadas (backlog).
- Mover la regla a otra cuenta: la comparación sigue siendo por cuenta, y la sugerencia vuelve en la cuenta del cargo.

## Pruebas

- D59-1: test de la tarjeta (confirma con el número, cancelar no reanuda, sin vencidas no pregunta).
- D59-2, D59-6, D59-7: renombrar la regla, y aceptar la sugerencia con otro nombre, no la hacen volver.
- D59-3, D59-8: descripción de más de 100 caracteres, con y sin espacios repetidos.
- D59-9: dos pagos confirmados y la regla renombrada dos veces.
- D59-4: tres vencidas; vencida hoy; activa.
- D59-5: migración de ida y vuelta con una regla existente.

## Orden de ejecución

1. `[backend]` Columna y migración, con prueba (D59-5). Depende de: —
2. `[backend]` `schemas/recurring.py` y `services/recurring.py` (D59-2 a D59-4, D59-6 a D59-9). Depende de: 1
3. `[frontend]` `RecurringRuleCard`, `RecurringFormModal`, `types/api.ts` y tipos generados (D59-1, D59-4, D59-6). Depende de: 2
4. `[docs]` `API_REFERENCE.md`, `API_CONTRACT.md`, `BUSINESS_RULES.md`, `hechos-por-fase.md`, changelog, TODO y ticket. Depende de: 2, 3
5. `[verif]` Navegador, `/run-tests`, revisión y `/analyze-spec 59 cierre`. Depende de: 4
