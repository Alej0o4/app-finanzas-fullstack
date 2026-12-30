# 01 — Formularios que registran mal el dinero

Status: resolved
Flujo: corto. Solo frontend.
Hallazgos: QA-045, QA-044, QA-046, QA-049.

## Qué hacer

- **QA-045:** montar `TransactionModal` solo al abrirlo en `FabManager.tsx`, igual que `TransferModal`. Al reabrir tras
  guardar o cancelar sale vacío y con la fecha de hoy.
- **QA-044:** en `TransferModal.tsx`, vaciar `amountIn` y `rate` cuando cambie la moneda del origen o del destino. Cambiar a
  otra cuenta de la misma moneda no borra nada.
- **QA-046:** en `CdtRedeemModal.tsx`, preseleccionar `source_account_id` y avisar si se elige "Ninguna" en un CDT
  vinculado: ese dinero deja de contar en el patrimonio. Si la cuenta de origen ya no se puede elegir (borrada o en otra
  moneda), queda "Ninguna" con el aviso. Un CDT sin cuenta de origen sigue como hoy. El backend no cambia.
- **QA-049:** en `useTransfers.ts`, invalidar también el detalle de cuenta (`['account', id]`) al crear, editar y borrar.

## Tests

- `frontend/components/qa_estado.test.tsx`: "al reabrir tras guardar…", "un Guardar al reabrir…" y "transferir invalida el
  detalle…".
- `frontend/components/qa_fase4.test.tsx`: "editar una transferencia COP→COP hacia una cuenta USD…", el control
  "una transferencia nueva COP→USD sin monto…" y "redimir un CDT que salió de una cuenta…".

El test "manda Idempotency-Key" es del ticket 06.

## Docs

`frontend/docs/STATE_AND_FETCHING.md`: tiene la misma omisión de QA-049.
