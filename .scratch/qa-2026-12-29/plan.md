# Plan de corrección del QA del 2026-12-29

Corrige los 28 hallazgos (QA-043 a QA-070) y las 12 decisiones de diseño de la sección 4 de
[`docs/QA_2026-12-29.md`](../../docs/QA_2026-12-29.md). Aprobado por el dueño el 2026-12-30. Son nueve PR, un ticket por PR,
pensados para hacerse uno por conversación.

En los tickets, "decisión N" es el número de la sección 4 del informe.

## Cómo empezar un PR en una conversación nueva

> Implementa el ticket `.scratch/qa-2026-12-29/issues/01-formularios.md`.

1. Leer el ticket, este archivo y las secciones del informe que el ticket cita. El informe tiene pasos, causa con
   archivo y línea, y arreglo propuesto; las líneas son de `d29d729` y pueden haberse movido.
2. Seguir el flujo de `docs/WORKFLOW.md` que indica el ticket (corto o completo), en una rama desde `main` actualizado.
3. En flujo completo, la spec sale del ticket. Lo que está en "Ya decidido" no se vuelve a preguntar; lo que está en "Por
   resolver en la spec" lleva una recomendación, y al dueño solo se le pregunta si cambia algo que él notaría.
4. Al cerrar: `Status: resolved` en el ticket, borrar su línea de `docs/TODO.md` y contarlo en `docs/CHANGELOG.md`.

## Orden

| Ticket | Tema | Flujo | Migración | Depende de |
|---|---|---|---|---|
| [01](issues/01-formularios.md) | Formularios que registran mal el dinero | Corto | No | — |
| [02](issues/02-backups.md) | Backups y restauración | Corto | No | — |
| [03](issues/03-decimales.md) | Decimales y miles (Fase 55) | Completo | No | — |
| [04](issues/04-sobres.md) | Sobres (Fase 56) | Completo | A definir | — |
| [05](issues/05-presupuestos.md) | Presupuestos y avisos (Fase 57) | Completo | Sí | 02 |
| [06](issues/06-reintentos.md) | Reintentos y ediciones simultáneas (Fase 58) | Completo | Sí | 01, 02 |
| [07](issues/07-pantallas.md) | Pantallas y caché | Corto | No | 01 |
| [08](issues/08-recurrentes.md) | Recurrentes (Fase 59) | Completo | Sí | 02 |
| [09](issues/09-ajustes.md) | Ajustes menores | Corto | No | — |

El orden es por probabilidad y daño. El 02 va antes de cualquier migración: desplegarla exige un `pg_dump`, y hoy
restaurarlo no funciona. Los que llevan migración se hacen de uno en uno, para no crear dos cabezas de Alembic.

## Tests que reproducen los bugs

Están en la rama `qa/reproducciones-2026-12-29`, que no se mergea. Cada ticket nombra los suyos. Para verlos:

```sh
git show qa/reproducciones-2026-12-29:backend/tests/test_qa_cifras.py
```

Se copian solo los del ticket, con los helpers que usen, al archivo de tests del módulo que corresponda. Primero deben fallar
y, tras el arreglo, pasar. Si un hallazgo no tiene test, se escribe uno; si es visual, se comprueba en el navegador contra
dev (`scripts/dev.sh up`).

## Fuera del plan

Sospechas de la sección 3 del informe, sin confirmar. No se arreglan sin reproducirlas antes:

- Reintentar "Crear CDT" o "Crear recurrente" tras perder la respuesta duplica. En la API está comprobado para CDT. Es la
  primera que conviene mirar, al terminar el 06.
- El rótulo del mes al dejar el dashboard abierto pasada la medianoche del 31.
- "Gasto rápido" titulado "Ingreso rápido" al reabrirlo.
- La tecla decimal en un teléfono real. Conviene probarla al hacer el 03.

## A mano, antes del 2027-01-01

Revisar los límites de enero en Presupuestos: si se abrió enero antes de cambiar un límite de diciembre, quedó el viejo
(QA-047). El ticket 05 evita que se repita, pero no corrige lo ya guardado.
