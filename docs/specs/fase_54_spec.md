# Fase 54 — CDT y su ingreso "Rendimientos"

> **Estado:** aprobada por el dueño (2026-12-29, dos rondas de `/grilling`), implementada (2026-12-29).
> **Rama:** `fase-54-cdt-rendimientos`. Con migración: una columna opcional en `cdts`.

## Problema

Al redimir un CDT con cuenta destino, el interés entra como un ingreso "Rendimientos" suelto (Fase 39). Editarlo o borrarlo
desincroniza el CDT y la cuenta. Y una redención hecha por error no se puede deshacer.

## Decisiones del dueño

- **D54-1 — Vínculo.** El CDT guarda el id de su ingreso (`cdts.income_transaction_id`).
- **D54-2 — Bloqueo.** Borrar ese ingreso o cambiarle monto, cuenta, tipo o fecha es `409`. Descripción y categoría se editan.
- **D54-3 — En la lista.** Editar abre el mismo modal con esos campos bloqueados y un enlace al CDT. Eliminar está
  deshabilitado y explica por qué.
- **D54-4 — Deshacer redención.** Revierte capital e interés y el CDT vuelve a estar vigente. Se permite aunque la cuenta quede en
  negativo; antes se muestra cuánto sale y en cuánto queda.
- **D54-5 — CDT ya redimidos.** La migración enlaza solo si hay exactamente un ingreso que coincide.

## Decisiones del agente

- **D54-6 — Qué coincide.** Mismo usuario, cuenta, moneda y monto (`final_amount − principal`), tipo ingreso, no borrado y el
  mismo instante que la transferencia de redención, que la app escribe idéntico en ambos. Si un ingreso sirve para dos CDT, no se
  enlaza ninguno. *Alternativa:* comparar la descripción; se descartó porque se puede editar.
- **D54-7 — Cifras del aviso.** `GET /cdts/{id}/undo-redeem` las calcula el backend: cuánto sale, de qué cuenta y el saldo
  resultante. *Alternativa:* sumarlas en el frontend; va contra las reglas del proyecto.
- **D54-8 — Deshacer sin ingreso enlazado.** Si la migración no lo pudo enlazar, se devuelve solo el capital y el aviso dice que
  el ingreso sigue ahí para borrarlo a mano. *Alternativa:* bloquear; dejaría esos CDT sin salida.
- **D54-9 — También sin cuenta.** Un CDT redimido sin cuenta se puede deshacer: no mueve saldos.
- **D54-10 — El ingreso se borra como cualquier otro** (borrado lógico) y la transferencia de redención, de verdad.
- **D54-11 — Fecha igual no es cambio.** Mandar el mismo día se acepta y no mueve la hora guardada.

## Contrato

- `CdtResponse.income_transaction_id`; `TransactionResponse.cdt_id` (también en `/movements`).
- `GET /cdts/{id}/undo-redeem` → `{account_id, account_name, currency, amount, balance_after, unlinked_interest}`.
- `POST /cdts/{id}/undo-redeem` → `CdtResponse`. `409` si el CDT no está redimido, en los dos.
- Locks: CDT → transferencia → transacción → cuentas.

## Limpieza incluida

`cdt.py` construye sus transferencias con un solo helper en `transfers.py`; `_constitucion` usa `_vinculos`; una sola
`instante_de_fecha` en `core/periods.py`; `CdtFormModal` valida los 4 decimales de la tasa y el plazo de 10 años; el foco no se pierde al
borrar un CDT y el botón Eliminar cabe a 1280 px.

## Pruebas

- Bloqueo campo por campo y lo que sí se edita; deshacer con y sin cuenta, con pérdida, sin interés, en negativo, dos veces y en paralelo;
  redimir otra vez después; CDT ajeno.
- Migración: una coincidencia, ninguna, dos, un ingreso para dos CDT, borrado.
- Navegador: lista, detalle de cuenta y de categoría, tarjeta del CDT.

## Orden

1. Modelo, migración y backend con pruebas. 2. Contratos y tipos. 3. Frontend. 4. Navegador, revisión y docs.
