# TODO — Oikos

> Solo lo que se piensa arreglar. Al resolver un ítem **se borra de aquí** y se cuenta en `docs/CHANGELOG.md`.
> Las ideas de features van en el backlog de [ROADMAP.md](ROADMAP.md) y los límites aceptados, en la spec de su fase y
> en `backend/docs/BUSINESS_RULES.md`. Lo cerrado hasta el 2026-12-28 está en
> [archive/TODO_resueltos.md](archive/TODO_resueltos.md).

## Problemas reales

- [ ] **El ingreso "Rendimientos" de un CDT no está vinculado a él** (Fase 39): es una `Transaction` común, y editarla o
  borrarla desincroniza el CDT y la cuenta. Falta decidir si se bloquea o se sincroniza.

## Limpieza de código y detalles menores

Para cuando se toque ese código.

- [ ] `app/services/cdt.py` duplica la construcción de `Transfer` de constitución y de redención, y repite
  `_constitucion`/`_vinculos`: extraer un helper en `services/transfers.py`.
- [ ] `_resolver_fecha` (router de transacciones) e `instante_de_fecha` (transfers) están duplicadas.
- [ ] `HoverSector` y `HoverBar` repiten el tween de hover: extraer `useHoverTween(isHovered, px)` si aparece un tercer
  gráfico interactivo.
- [ ] `CdtFormModal`: validar en el cliente los decimales de la tasa (4) y el plazo máximo (10 años).
- [ ] CDT, cosmético: el foco cae en `body` tras confirmar el borrado, y el botón Eliminar baja de línea en el grid de 3
  columnas a 1280 px.
