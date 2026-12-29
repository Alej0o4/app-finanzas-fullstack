# TODO — Oikos

> Solo lo que se piensa arreglar. Al resolver un ítem **se borra de aquí** y se cuenta en `docs/CHANGELOG.md`.
> Las ideas de features van en el backlog de [ROADMAP.md](ROADMAP.md) y los límites aceptados, en la spec de su fase y
> en `backend/docs/BUSINESS_RULES.md`. Lo cerrado hasta el 2026-12-28 está en
> [archive/TODO_resueltos.md](archive/TODO_resueltos.md).

## Problemas reales

- [ ] **"Libre este mes" resta dos veces un recurrente pagado a mano**, hasta saltar la ocurrencia: la app no relaciona
  un gasto registrado aparte con su regla. Confirmar desde "Por revisar" lo evita. Falta decidir cómo relacionarlos.
- [ ] **Las alertas de presupuesto cuentan lo pagado con sobres** (Fase 36, D8), aunque ya estuviera provisionado. Falta
  decidir si se excluye o se muestra aparte, en `budget_alerts.spent_por_categoria_y_moneda` y en
  `GET /dashboard/budgets-progress`.
- [ ] **El ingreso "Rendimientos" de un CDT no está vinculado a él** (Fase 39): es una `Transaction` común, y editarla o
  borrarla desincroniza el CDT y la cuenta. Falta decidir si se bloquea o se sincroniza.
- [ ] **Un aporte o retiro de sobre se puede duplicar al reintentar** (Fase 35, D7), prioridad baja. El frontend lo
  previene con el botón deshabilitado, pero el servidor no: si la respuesta se pierde, el reintento lo repite.
  `IdempotencyKey` no sirve tal cual, es de transacciones (`transaction_id NOT NULL`).

## Limpieza de código y detalles menores

Para cuando se toque ese código.

- [ ] `app/services/cdt.py` duplica la construcción de `Transfer` de constitución y de redención, y repite
  `_constitucion`/`_vinculos`: extraer un helper en `services/transfers.py`.
- [ ] `_resolver_fecha` (router de transacciones) e `instante_de_fecha` (transfers) están duplicadas.
- [ ] Mover `Chip`/`formatDay`/`money` de `components/recurring/recurringPresentation` a un módulo compartido.
- [ ] `HoverSector` y `HoverBar` repiten el tween de hover: extraer `useHoverTween(isHovered, px)` si aparece un tercer
  gráfico interactivo.
- [ ] `CdtFormModal`: validar en el cliente los decimales de la tasa (4) y el plazo máximo (10 años).
- [ ] CDT, cosmético: el foco cae en `body` tras confirmar el borrado, y el botón Eliminar baja de línea en el grid de 3
  columnas a 1280 px.

## Más adelante

- [ ] CI: lint, tests y build en cada cambio.
- [ ] Tests de componentes del frontend (React Testing Library). Vitest solo cubre funciones puras de `lib/`; faltan
  también `lib/dates.ts` y `lib/dateRanges.ts`.
