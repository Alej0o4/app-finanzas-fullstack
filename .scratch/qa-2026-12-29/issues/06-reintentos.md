# 06 — Reintentos y ediciones simultáneas (Fase 58)

Status: resolved
Blocked by: 01, 02
Flujo: completo (`docs/specs/fase_58_spec.md`), con migración (skill `alembic-migration`).
Hallazgos: QA-051, QA-052, QA-060 y decisiones 2, 9 y 10.

## Ya decidido con el dueño (2026-12-30)

- **QA-051:** "Nueva transacción" y "Gasto rápido" mandan una `Idempotency-Key` por firma del contenido, como ya hace
  `FundMovementModal`. Reintentar lo mismo no duplica; cambiar el monto y reintentar no da `409`.
- **Decisión 2:** crear una transferencia admite `Idempotency-Key`, y el formulario la manda.
- **QA-052:** al abrir la edición se relee la transacción, para no reenviar valores viejos de la caché.
- **Decisión 9:** los datos vencidos se refrescan al volver a la pestaña (`refetchOnWindowFocus` en `QueryProvider.tsx`).
- **Decisión 10:** `422` si llega una moneda distinta a la de la cuenta, al crear y al editar, antes de guardar nada. Si no se
  manda moneda, se usa la de la cuenta. No se convierte. Los formularios de la app no mandan moneda; el atajo del dueño manda
  la de la cuenta, así que sigue funcionando.
- **QA-060:** crear y editar una transacción bloquean la cuenta con `FOR UPDATE`, en el orden transacción → sobre → cuentas.

## Por resolver en la spec

- **Tabla de claves.** `idempotency_keys.transaction_id` es obligatoria y apunta a `transactions`. Elegir entre hacerla
  opcional y añadir `transfer_id`, o guardar la clave en la transferencia, como hace `fund_entries`. Revisar
  `core/user_deletion.py`, que borra en orden.
- **Moneda por defecto.** El schema pone `COP` si no llega moneda. La validación debe distinguir "no se mandó" de "mandó COP"
  (`model_fields_set`), o fallarían las cuentas en USD sin moneda explícita.
- **Moneda y reintentos.** Un reintento de algo ya guardado debe seguir devolviendo el original.
- **Refresco al volver a la pestaña.** Un formulario abierto no puede perder lo que se está escribiendo.
- **Orden de los locks.** La cuenta se bloquea después del sobre, y su moneda y existencia se validan con la fila ya
  bloqueada. Si se bloquean dos cuentas, por id.

## Tests

- `frontend/components/qa_estado.test.tsx`: "manda Idempotency-Key…" y "cambiar solo la descripción no reenvía el monto…".
- `backend/tests/test_qa_movimientos.py`: los tres `*_concurrente_*` (necesitan Docker) y
  `test_idempotencia_tras_editar_y_borrar`.

Las decisiones 2 y 10 no tienen test: hay que escribirlos, incluida una cuenta USD sin moneda en la petición.

## Docs

`API_REFERENCE.md`, `API_CONTRACT.md`, `BUSINESS_RULES.md` y `STATE_AND_FETCHING.md`. Avisar en el PR que desplegarlo exige un
`pg_dump` previo.
