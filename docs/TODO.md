# TODO — Oikos

> Solo lo que se piensa arreglar. Al resolver un ítem **se borra de aquí** y se cuenta en `docs/CHANGELOG.md`.
> Las ideas de features van en el backlog de [ROADMAP.md](ROADMAP.md) y los límites aceptados, en la spec de su fase y
> en `backend/docs/BUSINESS_RULES.md`. Lo cerrado hasta el 2026-12-28 está en
> [archive/TODO_resueltos.md](archive/TODO_resueltos.md).

## Problemas reales

Los hallazgos de la [evaluación de QA del 2026-12-29](QA_2026-12-29.md), un ticket por PR. Orden, dependencias y cómo
empezar cada uno: [plan](../.scratch/qa-2026-12-29/plan.md).

- [ ] [01](../.scratch/qa-2026-12-29/issues/01-formularios.md) Formularios que registran mal el dinero: QA-044, QA-045, QA-046, QA-049.
- [ ] [02](../.scratch/qa-2026-12-29/issues/02-backups.md) Backups y restauración: QA-043, QA-050.
- [ ] [03](../.scratch/qa-2026-12-29/issues/03-decimales.md) Decimales y miles (Fase 55): QA-059 y decisión 1.
- [ ] [04](../.scratch/qa-2026-12-29/issues/04-sobres.md) Sobres (Fase 56): QA-048 y decisiones 4, 5, 7 y 8.
- [ ] [05](../.scratch/qa-2026-12-29/issues/05-presupuestos.md) Presupuestos y avisos (Fase 57): QA-047, QA-053, QA-054, QA-055, QA-056 y decisiones 6 y 11.
- [ ] [06](../.scratch/qa-2026-12-29/issues/06-reintentos.md) Reintentos y ediciones simultáneas (Fase 58): QA-051, QA-052, QA-060 y decisiones 2, 9 y 10.
- [ ] [07](../.scratch/qa-2026-12-29/issues/07-pantallas.md) Pantallas y caché: QA-058, QA-061, QA-062, QA-063, QA-064, QA-069, QA-070.
- [ ] [08](../.scratch/qa-2026-12-29/issues/08-recurrentes.md) Recurrentes (Fase 59): QA-065 y decisiones 3 y 12.
- [ ] [09](../.scratch/qa-2026-12-29/issues/09-ajustes.md) Ajustes menores: QA-057, QA-066, QA-067, QA-068.

## Limpieza de código y detalles menores

Para cuando se toque ese código.

- [ ] `HoverSector` y `HoverBar` repiten el tween de hover: extraer `useHoverTween(isHovered, px)` si aparece un tercer
  gráfico interactivo.
