# Fase 58 — Reintentos y ediciones simultáneas

> **Estado:** aprobada por el dueño (2026-12-30, ticket `.scratch/qa-2026-12-29/issues/06-reintentos.md`).
> **Rama:** `fase-58-reintentos`. Backend, con migración (`pg_dump` previo), y frontend.

## Problema

Reintentar un guardado puede duplicar un movimiento o una transferencia (QA-051, decisión 2). Editar desde una pantalla vieja pisa
un cambio hecho en otro dispositivo (QA-052, decisión 9). Una moneda equivocada se ignora en silencio (decisión 10). Cambiar o
borrar una cuenta mientras se registra un gasto deja el gasto en otra moneda o en una cuenta borrada (QA-060).

## Decisiones del dueño

- **D58-1 — Clave por contenido.** "Nueva transacción" y "Gasto rápido" mandan una `Idempotency-Key` ligada al contenido: reintentar lo
  mismo no duplica, y cambiar algo y reintentar no da `409`.
- **D58-2 — Transferencias.** `POST /transfers/` admite `Idempotency-Key` y el formulario la manda.
- **D58-3 — Releer al editar.** Al abrir la edición de una transacción se relee del servidor.
- **D58-4 — Volver a la pestaña.** Los datos vencidos se refrescan al volver (`refetchOnWindowFocus`).
- **D58-5 — Moneda distinta.** `422` si llega una moneda que no es la de la cuenta, al crear y al editar, sin guardar nada. Si no llega,
  se usa la de la cuenta. No se convierte.
- **D58-6 — Bloqueo de la cuenta.** Crear y editar una transacción bloquean la cuenta con `FOR UPDATE`, en el orden transacción → sobre →
  cuentas.

## Decisiones del agente

- **D58-7 — La clave vive en la transferencia.** `transfers.idempotency_key` y `transfers.request_hash`, con índice único parcial
  por usuario, como en `fund_entries`. No cambia `idempotency_keys` ni `core/user_deletion.py`. *Alternativa:* `transfer_id` en
  `idempotency_keys`; se descartó porque obliga a dejar opcional `transaction_id` y a ordenar los borrados.
- **D58-8 — Repetición de una transferencia.** Misma clave y contenido: devuelve la original como esté hoy, aunque se haya editado,
  sin mover saldos. Misma clave y otro contenido: `409`. Se busca antes de validar las cuentas.
- **D58-9 — Moneda y reintentos.** La moneda se valida después de buscar la clave, así un reintento de algo ya guardado sigue
  devolviendo el original.
- **D58-10 — "No se mandó" y "mandó COP".** Se distinguen con `model_fields_set`. El valor por defecto del schema no cambia.
- **D58-11 — Validación con la fila bloqueada.** Existencia y moneda se miran después de bloquear. Al editar se bloquean la cuenta vieja y
  la nueva por id. Si la vieja ya no existe, la edición sigue (QA-031).
- **D58-12 — `GET /transactions/{id}`.** No existía, y releer lo necesita. `404` si es ajena o está borrada.
- **D58-13 — Mientras se relee.** El modal muestra un hueco. Si falla, ofrece reintentar: no se edita sobre datos viejos. Con el
  formulario abierto no se vuelve a leer, para no perder lo escrito.
- **D58-14 — Un refresco fallido no borra la pantalla.** Las vistas muestran el error solo si no tienen datos (`isLoadingError`). Antes,
  un fallo en segundo plano reemplazaba la página y cerraba el formulario abierto en ella.
- **D58-15 — Lo que no se refresca.** La verificación de correo: su enlace es de un solo uso.
- **D58-16 — Un solo hook.** `useIdempotencyKey` guarda la firma y la clave de cada envío, y lo usan los cuatro formularios que reintentan.
  Las recuerda todas hasta guardar: cambiar el monto y volver al primero también es repetir. *(Sale de la revisión.)*
- **D58-17 — Formularios abiertos durante un refresco.** *(Sale de la revisión.)* "Editar sobre" compara contra el sobre como estaba al
  abrir; "Ya lo pagué" no refresca con el diálogo abierto; "Gasto rápido" fija su cuenta por defecto; un sobre elegido que ya no
  existe se ve como "Sobre no disponible" y se puede quitar. `GET /accounts/` se ordena por id.

## Límites aceptados

- Cerrar el formulario y volver a llenarlo es otro intento, con otra clave.
- Borrar una transferencia libera su clave: repetir el envío original la crea otra vez.
- Si dos dispositivos editan a la vez, con los dos formularios ya abiertos, gana el último en guardar.
- "Crear CDT", "Crear recurrente" y editar una transferencia siguen sin estas protecciones: están fuera del ticket.

## Contrato

- `POST /transfers/`: header opcional `Idempotency-Key` (máximo 255) y `409`.
- `POST` y `PUT /transactions/`: `422` si `currency` no es la de la cuenta.
- Nuevo `GET /transactions/{id}` → `TransactionResponse`.

## Pruebas

- Transferencia: repetición, otro contenido, después de editar, otra cuenta de usuario, dos envíos a la vez en Postgres y migración.
- Moneda: distinta al crear y al editar, cuenta USD sin moneda, reintento de algo ya guardado, al cambiar de cuenta. Nada guardado.
- Cuenta: cambio de moneda y borrado simultáneos con crear y con mover, en Postgres.
- Frontend: clave estable al reintentar y nueva al cambiar algo, en los tres formularios. Edición sobre caché vieja y con error de
  lectura. Un refresco fallido no cierra el formulario abierto.
- Sin prueba propia: D58-15, una opción de una línea.
- Navegador: reintento de una transferencia, edición con la caché vieja y volver a la pestaña con un formulario abierto.

## Orden de ejecución

1. `[backend]` Columnas, índice y migración de `transfers`, con prueba (D58-7). Depende de: —
2. `[backend]` `services/transfers.py` y `api/transfers.py` (D58-2, D58-8). Depende de: 1
3. `[backend]` `api/transactions.py`: moneda, bloqueo y lectura por id (D58-5, D58-6, D58-9 a D58-12). Depende de: —
4. `[frontend]` `useIdempotencyKey` y los formularios (D58-1, D58-2, D58-16). Depende de: 2
5. `[frontend]` `EditTransactionModal` y las tres páginas que lo abren (D58-3, D58-13). Depende de: 3
6. `[frontend]` `QueryProvider`, estados de error, verificación de correo y formularios abiertos (D58-4, D58-14, D58-15, D58-17). Depende de: —
7. `[docs]` `API_REFERENCE.md`, `API_CONTRACT.md`, `BUSINESS_RULES.md`, `STATE_AND_FETCHING.md`, `hechos-por-fase.md`, changelog, TODO y
   ticket. Depende de: 2, 3, 4, 5, 6
8. `[verif]` Navegador, `/run-tests`, revisión y `/analyze-spec 58 cierre`. Depende de: 7
