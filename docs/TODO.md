# TODO — Oikos

> Solo lo que se piensa arreglar. Al resolver un ítem **se borra de aquí** y se cuenta en `docs/CHANGELOG.md`.
> Las ideas de features van en el backlog de [ROADMAP.md](ROADMAP.md) y los límites aceptados, en la spec de su fase y
> en `backend/docs/BUSINESS_RULES.md`. Lo cerrado hasta el 2026-12-28 está en
> [archive/TODO_resueltos.md](archive/TODO_resueltos.md).

## Problemas reales

Nada pendiente. Los hallazgos de la [evaluación de QA del 2026-12-29](QA_2026-12-29.md) están corregidos
([plan](../.scratch/qa-2026-12-29/plan.md)).

## Limpieza de código y detalles menores

Para cuando se toque ese código.

- [ ] `HoverSector` y `HoverBar` repiten el tween de hover: extraer `useHoverTween(isHovered, px)` si aparece un tercer
  gráfico interactivo.
