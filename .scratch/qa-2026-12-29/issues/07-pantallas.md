# 07 — Pantallas y caché

Status: resolved
Blocked by: 01
Flujo: corto. Solo frontend.
Hallazgos: QA-058, QA-061, QA-062, QA-063, QA-064, QA-069, QA-070.

## Qué hacer

- **QA-058:** no mostrar los datos anteriores cuando cambia la moneda o el mes (`keepPreviousData` en
  `CategoryBreakdownSection.tsx` y en los presupuestos del dashboard).
- **QA-061:** en `TransactionList.tsx`, mostrar el nombre del CDT en vez de "Cuenta eliminada". `cdt_id` y `cdt_name` ya vienen
  en la respuesta: no cambia el contrato.
- **QA-062:** el detalle de cuenta lista también las transferencias, con `/movements`, y su total coincide con el de "Ver
  todos los movimientos". Revisar cómo quedan los filtros y la edición que hoy tiene esa lista.
- **QA-063:** borrar un sobre invalida movimientos y flujo de caja (`useFunds.ts`).
- **QA-064:** renombrar una categoría o una cuenta invalida también detalles y agregados. Se encontró solo leyendo código:
  reproducirlo antes de arreglarlo.
- **QA-069:** el botón atrás cierra el modal en vez de cambiar la página de fondo. Hacerlo una vez en `ModalShell`, y cuidar
  los modales con diálogo de confirmación encima.
- **QA-070:** los nombres largos sin espacios no se salen de la tarjeta en Presupuestos y Cuentas.

Si QA-062 o QA-069 crecen, van en su propio PR.

## Tests y verificación

`frontend/components/qa_estado.test.tsx`: "borrar un sobre invalida…". Los demás no tienen test: escribirlo donde se pueda y
comprobar en el navegador a 390 y 1280 px; QA-058, con la red lenta.

## Docs

`frontend/docs/STATE_AND_FETCHING.md`.
