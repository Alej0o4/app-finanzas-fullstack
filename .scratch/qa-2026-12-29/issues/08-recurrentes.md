# 08 — Recurrentes (Fase 59)

Status: resolved
Blocked by: 02
Flujo: completo (`docs/specs/fase_59_spec.md`), con migración (skill `alembic-migration`).
Hallazgos: QA-065 y decisiones 3 y 12.

## Ya decidido con el dueño (2026-12-30)

- **Decisión 3:** antes de reanudar una regla, avisar cuántas ocurrencias vencidas se descartan y pedir confirmación. Si no hay
  ninguna, se reanuda sin preguntar. Reanudar sigue saltando a la primera ocurrencia desde hoy (D11 de la Fase 37).
- **Decisión 12:** la regla guarda la descripción del cargo del que salió la sugerencia. Renombrarla no hace volver la
  sugerencia.
- **QA-065:** los nombres de más de 100 caracteres se comparan recortados en los dos lados.

## Por resolver en la spec

- **De dónde sale el número de la decisión 3.** Lo calcula el backend. Recomendación: un campo en la respuesta de la regla
  pausada, sin endpoint nuevo.
- **Reglas que ya existen.** No se sabe de qué cargo salieron. Recomendación: rellenar la columna con el nombre actual; una
  regla ya renombrada seguiría sugiriéndose y se acepta.
- **Reglas creadas a mano.** Recomendación: guardan su nombre inicial, así renombrarlas tampoco crea sugerencias.

No entra recordar las sugerencias descartadas: es otro ítem del backlog.

## Tests

`backend/tests/test_qa_recurrentes_cdt.py`: `test_sonda_sugerencia_descripcion_larga`,
`test_sugerencia_vuelve_al_renombrar_la_regla` y `test_sonda_pausar_y_reanudar_descarta_atrasadas`. Revisar si los dos últimos
afirman la conducta vieja y ajustarlos.

## Docs

`API_REFERENCE.md`, `API_CONTRACT.md` y `BUSINESS_RULES.md`. Avisar en el PR que desplegarlo exige un `pg_dump` previo.
