# Reglas de negocio

## Usuarios y autenticación

- El correo debe ser único.
- El nombre completo (`full_name`) es obligatorio al registrar un usuario.
- La contraseña se guarda hasheada con bcrypt.
- El JWT identifica al usuario mediante `sub`.
- El login usa `OAuth2PasswordRequestForm` y recibe el correo en el campo `username`.

### Sesión por cookies (Fase 26)

- La sesión de navegador vive en cuatro cookies (`access_token` HttpOnly — Path `/` — 15 min;
  `refresh_token` HttpOnly — Path `/api/v1/auth` — 30 días; `csrf_token` NO HttpOnly
  — 30 días — para el patrón double-submit; `access_expires_at` NO HttpOnly — vida del JWT menos
  30 s — con la hora de vencimiento). `SameSite=lax` en todas; `Secure` según `COOKIE_SECURE`.
- `access_expires_at` (Fase 50) no autentica nada y el backend nunca la lee: su ausencia le dice al
  frontend que renueve antes de pedir, en vez de esperar un `401`.
- `get_current_user` acepta el header `Authorization` como camino **primario** y el cookie
  `access_token` como fallback solo si no vino header: los clientes no-browser (curl, API
  keys) no pasan por ninguna rama nueva.
- Toda mutación autenticada **por cookie** debe mandar `X-CSRF-Token` con el valor del cookie
  `csrf_token`; sin cookie de sesión (API key / JWT por header) o en métodos seguros
  `GET`/`HEAD`/`OPTIONS` no se exige. Rechazo: `403 "Token CSRF inválido o ausente."`.
- `logout` y `DELETE /users/me` limpian los cuatro cookies de sesión en su propia respuesta —
  los cookies `httpOnly` no pueden borrarse desde JS, así que cada endpoint que termina una
  sesión es responsable de limpiarlos.
- **El `401` de `POST /auth/refresh` también limpia los cuatro cookies de sesión, siempre**
  (Fase 31, Decisión B10, QA-021) — sin cookie ni body, con un token desconocido, o con uno
  recién revocado por una rotación legítima de otra pestaña (carrera rara y aceptada: en ese
  caso las dos pestañas pierden la sesión y hay que volver a iniciar sesión). Antes, ese `401`
  se lanzaba como una excepción de dominio genérica y el handler global armaba una respuesta
  nueva que perdía cualquier `Set-Cookie` — una cookie `csrf_token` huérfana (p. ej. tras
  resetear la contraseña desde otro dispositivo) dejaba `/login` recargándose en bucle sin
  poder iniciar sesión.

### API keys (Fase 16 §16.1)

- Una API key identifica exactamente a un usuario y **no tiene scopes en v1**: tiene los
  mismos permisos que el JWT de su dueño (la autorización real vive en cada router, filtrada
  por `user_id`).
- Es indistingible del JWT en el contrato: viaja en el mismo `Authorization: Bearer <key>`,
  con prefijo `oikos_pat_` que la distingue internamente.
- La key en texto plano se muestra **una sola vez**, en la respuesta de su creación; el
  backend solo guarda `key_hash` (sha256) y `key_prefix` (primeros 12 caracteres, no secreto).
- **Revocación inmediata**: `revoked_at` se valida en cada request — la siguiente petición con
  una key revocada falla con `401` (sin ventana de gracia, a diferencia del JWT).
- No hay expiración obligatoria en v1 (criterio de PAT) — decisión de producto revisada y
  mantenida en la revisión de seguridad de la Decisión 16.1.8 (ver `docs/archive/TODO_resueltos.md`), no un
  olvido; sigue como recomendación abierta para v2 si el caso de uso lo justifica.
- Rate limiting: las peticiones autenticadas con API key están sujetas al límite de
  `POST /transactions` (60/min) keyed por `user_id` (resuelto contra la DB) — todas las
  keys activas de un mismo usuario comparten un único balde, corregido en la revisión de
  seguridad post-16.1 (antes clavaba por la key, permitiendo multiplicar la cuota real
  creando más keys).
- `POST /api-keys/` (creación) lleva su propio rate limit (5/min por IP, mismo patrón que
  login/registro/reset) y un tope de 20 API keys activas por usuario — agregado en la
  misma revisión para que un JWT robado de corta vida no alcance para mintear un número
  arbitrario de credenciales de larga vida.
- Un reset de contraseña exitoso revoca también todas las API keys activas del usuario,
  igual que ya hacía con los refresh tokens (agregado en la misma revisión: antes una key
  minteada durante una ventana de compromiso sobrevivía sin cambios a esa acción).

## Cuentas

- Una cuenta pertenece a un único usuario.
- `balance` puede definirse al crear la cuenta, pero solo como saldo inicial.
- En edición, `balance` no debe ser modificable por el Frontend.
- `opening_balance` (Fase 16 §16.4) captura el saldo de apertura en la creación y es
  **inmutable** desde entonces. `balance` es el saldo actual, mutado por las operaciones de
  transacciones; la verificación de que ambos cuadran (`balance == opening_balance + neto de
  transacciones`) es el endpoint `POST /accounts/{id}/reconcile`.
- El saldo real se deriva de transacciones e impactos contables — el mecanismo verificable
  de esa afirmación es la reconciliación (§16.4).
- **Límite honesto del backfill (§16.4.4):** la columna `opening_balance` se pobló en la
  migración con `balance_actual − neto(transacciones)`, de modo que en el momento de migrar
  toda cuenta cuadra con discrepancia `0.00`. Eso establece una línea de base limpia hacia
  adelante, pero **no detecta desviaciones que ya hayan ocurrido antes de la migración** — no
  existe un snapshot histórico del saldo para auditar el pasado.
- `highlighted` marca una cuenta como destacada y solo la sube en la lista de `/accounts`. No filtra
  ningún total: todas las cifras del dashboard suman todas las cuentas.

- **Validación de nombre (QA-028):** `name` debe tener 1–100 caracteres tras `strip` —
  `"   "` → `422`. El validador `nombre_sin_espacios` en `schemas/common.py` lo aplica en
  `AccountBase.name`. `AccountResponse` redeclara `name` sin el validador para tolerar filas
  heredadas con nombre en blanco (misma lección que QA-023/QA-025: response models no
  revalidan reglas de input).

- **Validación de moneda (QA-025):** `currency` en `AccountBase` debe cumplir `^[A-Z]{3}$`.
  `"zzzzzz"`, `""`, `"cop"`, `"XX"` → `422`. `AccountResponse` redeclara `currency` sin
  patrón para tolerar filas heredadas.

## Categorías

- Las categorías con `user_id = null` son categorías base del sistema.
- Las categorías personalizadas pertenecen a un usuario específico.
- Las categorías base no se pueden editar ni borrar desde la API.
- Al iniciar la aplicación se siembran categorías base y se corrigen nombres heredados de categorías base antiguas.
- **Ocultar una categoría ("oculta para mí", Fase 18):** el flag `is_hidden` de
  `GET /categories/` es una preferencia estrictamente **por usuario**, persistida en
  `hidden_categories` (una fila por par user-categoría), nunca en `Category` — ocultarla
  para mí no la oculta para ningún otro usuario y **no modifica ni borra** la categoría
  (ni las de sistema ni las propias). Ocultar solo afecta al selector de captura al crear
  una transacción nueva; **no esconde históricos ni analítica** (transacciones pasadas,
  filtros de `/transactions`, presupuestos y el dashboard siguen viendo la categoría). La
  resolución por nombre de Fase 16 §16.2 (`category` en `POST /transactions`) **no se ve
  afectada**: una categoría oculta sigue resolviéndose por nombre (Decisión Q7 — los
  atajos móviles existen para saltarse el selector visual). Los endpoints
  `POST`/`DELETE /categories/{id}/hide` aplican a categorías propias **y** de sistema,
  sin rama de ownership (Decisión 18.3.4).

- **Validación de nombre (QA-028):** `name` debe tener 1–100 caracteres tras `strip` —
  `"   "` (solo espacios) → `422`. El validador `nombre_sin_espacios` en `schemas/common.py`
  lo aplica en `CategoryBase.name` y `AccountBase.name`. `CategoryResponse` y
  `AccountResponse` redeclaran `name` sin el validador para tolerar filas heredadas con
  nombre en blanco (misma lección que QA-023/QA-025: response models no revalidan reglas de
  input).

- **Unicidad por usuario y `type` (QA-028):** el nombre normalizado (NFKD → ascii → strip →
  lower) no puede repetirse entre las categorías **propias y activas** del mismo usuario
  **del mismo `type`**. `400` en `POST`/`PUT` si se detecta duplicado. Las categorías de
  sistema (`user_id IS NULL`) no bloquean (el resolver prioriza la propia del usuario).
  Soft-deleted no bloquean (crear → borrar → volver a crear con el mismo nombre = 201).
  Chequeo en la capa de API, sin restricción en DB (misma política que presupuesto).

- **Cambio de `type` bloqueado (QA-027):** si la categoría tiene transacciones o presupuestos
  asociados (solo activos, soft-deleted no cuentan), cambiar su `type` se rechaza con
  `ConflictError` 409 (`"No se puede cambiar la naturaleza de una categoría con
  transacciones/presupuestos asociados."`). Editar solo el `name` o mantener el `type` no
  se bloquea. Reembolsos con categoría cruzada creados antes del bloqueo siguen válidos.

## Transacciones

- Cada transacción debe pertenecer al usuario autenticado.
- La cuenta asociada debe pertenecer al mismo usuario.
- La categoría asociada debe ser propia del usuario o una categoría base.
- Resolución de categoría por nombre (Fase 16 §16.2): `category` y `category_id` son
  mutuamente excluyentes (exactamente uno de los dos). Al resolver por nombre:
  - el match es case y acento-insensible y se filtra por `type` (una categoría de gasto y
    otra de ingreso con el mismo nombre no se pisan);
  - **precedencia propia > sistema**: la categoría personal del usuario con ese nombre
    prevalece sobre la de sistema (asume que la personal reemplaza/oculta la de sistema);
  - `409` si el usuario tiene **más de una** categoría propia con el mismo nombre+tipo (error
    de datos real, posible por API cruda; no se adivina con dinero);
  - `404` si no matchea ninguna, listando las categorías válidas del tipo.
- `account_id` es opcional (Fase 16 §16.2): si se omite y el usuario tiene exactamente una
  cuenta, se usa esa; si tiene más de una → `400` (no se adivina cuál); si no tiene ninguna
  → `400`. No se resuelve `account` por nombre en v1.
- `income` suma al saldo de la cuenta.
- `expense` resta del saldo de la cuenta.
- **Reembolsos (Fase 31, Q10):** una categoría acepta transacciones de los dos tipos —
  no hay validación cruzada tipo/categoría. Un `income` en una categoría de gasto (p.
  ej. un reembolso de "Restaurante") es un caso soportado, no un error de datos.
  Limitación actual: solo la dona de Analítica con `?neto=true` lo netea
  (`expense - income` de la categoría); la tarjeta del dashboard y los KPIs de
  Analítica lo cuentan como ingreso normal, y los presupuestos/alertas solo suman
  gastos (no lo restan). Netear los reembolsos en toda la app (tarjeta, KPIs,
  presupuestos, alertas, resumen semanal) es backlog, con su propio `/grilling` (Q15).
- Al borrar una transacción se revierte su impacto sobre la cuenta.
- Al editar una transacción se revierte el efecto anterior y se aplica el nuevo.
- Las consultas de listado permiten filtrar por cuenta, categoría y rango de fechas.
- Si el rango de fechas está invertido, la API responde con error de validación.
- **Rango de `amount` (Fase 31, Decisión B3):** 12 dígitos enteros y 2 decimales
  (el rango real de `Numeric(14,2)`), validado con `max_digits`/`decimal_places` en
  el schema — un valor fuera de rango es `422` con `detail` en lista, antes de llegar
  a la base. Mismo límite en `AccountCreate.balance`, `UserProfileUpdate.monthly_income`
  y `BudgetBase.amount_limit`: son los cuatro campos de entrada con dinero, y todos
  usan la misma constante (`app/schemas/common.py`).
- **Desborde de saldo (Fase 31, Decisión B4, QA-015):** si `POST`/`PUT`/`DELETE
  /transactions/{id}` dejarían el saldo de una cuenta fuera del rango de
  `Numeric(14,2)` (`NumericValueOutOfRange` en Postgres — SQLite no aplica `Numeric` y
  no lo reproduce), la API responde `422` con `detail` string y no toca el saldo.
- **Concurrencia sobre una misma transacción (Fase 31, Decisión B1, QA-003):** `PUT` y
  `DELETE /transactions/{id}` bloquean la fila (`SELECT ... FOR UPDATE`) como primera
  consulta y se serializan entre sí — dos peticiones simultáneas sobre la misma
  transacción se aplican una después de la otra, nunca a la vez. `DELETE` además
  marca `deleted_at` con un `UPDATE` condicional (`WHERE deleted_at IS NULL`): si
  pierde la carrera, no afecta filas, responde `404` y no revierte el saldo una
  segunda vez. Editar o borrar una transacción que otra petición ya borró también es
  `404`. Protección real solo en Postgres — SQLite no soporta `FOR UPDATE`.
- **`aplicar_edicion` y el orden de cuentas (Fase 31, Decisión B2):** cuando un `PUT`
  mueve una transacción de una cuenta a otra, los dos `UPDATE` de saldo se ejecutan en
  orden de `account_id` ascendente (los deltas conmutan, el resultado es el mismo) —
  evita un `DeadlockDetected` de Postgres cuando dos `PUT` concurrentes mueven
  transacciones distintas en sentidos opuestos entre las mismas dos cuentas.
- **`total` de `GET /transactions` (Fase 31, Decisión B5, QA-006):** excluye las
  transacciones borradas — antes, el conteo (`with_entities(func.count())`, el único
  agregado del backend que el filtro global de borrado lógico no alcanza) contaba las
  borradas aunque la página de resultados ya las excluyera, y "Cargar más" del
  frontend quedaba disponible para siempre.
- **`Idempotency-Key` reusada con otro payload en carrera (Fase 31, Decisión B7,
  QA-020):** también responde `409` cuando la comparación de hashes ocurre en la rama
  que perdió una carrera de inserción (`IntegrityError`) contra otra petición con la
  misma clave — antes esa rama devolvía la transacción ganadora sin comparar el hash,
  y si la original ya estaba borrada devolvía un `500` de validación de respuesta en
  vez de un `409` de dominio.
- **Moneda del movimiento (Fase 58, D58-5):** es la de la cuenta. Mandar otra es `422` al crear y al editar, sin guardar nada
  ni convertir. No mandarla usa la de la cuenta. Un reintento de algo ya guardado devuelve el original sin validarla.
- **Cuenta bloqueada (Fase 58, D58-6):** crear y editar bloquean la cuenta después del sobre (al editar, la vieja y la nueva por id) y
  validan existencia y moneda ya bloqueada. Así no queda un movimiento en una cuenta borrada ni en otra moneda.

- **Actualización parcial en `PUT /transactions` (QA-026):** se usa `model_fields_set`
  para distinguir "ausente" de `null` explícito — ausente conserva, `null` limpia.
  Aplica a `description` y `payment_method` (la web siempre manda `description`;
  `payment_method` ausente conserva, `null` limpia). `date` no acepta `null` explícito
  (el response exige `datetime` no opcional).

- **Guarda defensiva en `PUT /transactions` con cuenta anterior borrada (QA-031):**
  eliminada la query redundante de `cuenta_vieja`; se pasa `transaccion_db.account_id`
  directamente. `ledger.aplicar_delta` ya no-opera sobre cuentas soft-deleted
  (`deleted_at IS NULL`, Decisión 6.1), así que la semántica no cambia — la cuenta
  desaparecida conserva su saldo obsoleto, invisible en cualquier lista.

- **Validación de paginación (QA-025):** `skip` ≥ 0, `limit` 1–1000 en `GET /transactions`;
  `skip` ≥ 0, `limit` 1–200 en `GET /accounts`; `skip` ≥ 0, `limit` 1–1000 en
  `GET /notifications`. Valores fuera de rango → `422`.

- **Validación de moneda (QA-025):** `currency` en schemas de request (`AccountBase`,
  `TransactionBase`, `BudgetBase`, `PreferencesUpdate`) debe cumplir `^[A-Z]{3}$`.
  `"zzzzzz"`, `""`, `"cop"`, `"XX"` → `422`. Minúsculas → `422` (no se normalizan).
  Response models (`AccountResponse`, `TransactionResponse`, `BudgetResponse`,
  `UserResponse`) redeclaran `currency` sin patrón para tolerar filas heredadas
  (misma lección que QA-023/QA-028: response models no revalidan reglas de input).

## Presupuestos

- Un usuario solo puede tener un presupuesto por categoría, mes, año **y moneda** (Fase 17
  §17.2.2: la unicidad es un índice único parcial sobre filas activas,
  `(user_id, category_id, month, year, currency)` — dos presupuestos de la misma categoría en
  el mismo período son válidos si están en monedas distintas).
- La categoría del presupuesto debe existir y estar disponible para el usuario.
- El progreso del presupuesto se calcula sobre los gastos del **período consultado**, no solo
  del mes actual (Fase 29): `GET /dashboard/budgets-progress` con `?year=&month=` devuelve los
  presupuestos de ese mes con su gasto real de ese mes. El `spent` suma transacciones de
  **todas** las cuentas del usuario en la moneda del presupuesto — no solo las destacadas — y
  sale del mismo cálculo que el motor de alertas, para que la vista y el aviso no diverjan.
- Lo que cubrieron los sobres no entra en `spent`; viene aparte en `fund_covered` (Fase 53).
- La generación perezosa de las filas recurrentes (plantilla `is_recurring`) solo crea las del mes actual o de uno
  posterior, en la zona del usuario. En un mes cerrado no crea nada, la llame quien la llame (Fase 57, D57-2): el
  histórico muestra los presupuestos que existían. Los que ya existían en ese mes se siguen evaluando para los avisos.
- Los presupuestos se pueden listar por mes y año en `GET /budgets/` (filtros opcionales y
  combinables). Ese listado no calcula progreso: el gasto real por presupuesto solo lo entrega
  `GET /dashboard/budgets-progress`.

- **Validación de período (QA-023):** `GET /budgets/?month=&year=` valida `month` 1–12 y
  `year` 2020–2100 en el endpoint (`Query(ge/le)`). `ensure_recurring_budgets_for_period`
  tiene guarda de rango (defensa en profundidad) para quienes la llaman (`budgets.py`,
  `dashboard.py`, `budget_alerts.py`). Períodos fuera de rango → `422`.
- **Response model tolerante (QA-023):** `BudgetResponse` no revalida `month`/`year`/`currency`
  con los rangos/patrones de entrada — filas heredadas con valores fuera de rango se
  serializan sin 500. La limpieza SQL recomendada:
  `DELETE FROM budgets WHERE month NOT BETWEEN 1 AND 12 OR year NOT BETWEEN 2020 AND 2100`.
- **Validación de moneda (QA-025):** `currency` en `BudgetBase` debe cumplir `^[A-Z]{3}$`.
  `"zzzzzz"`, `""`, `"cop"`, `"XX"` → `422`. `BudgetResponse` redeclara `currency` sin
  patrón para tolerar filas heredadas.
- **Lápida del soft-delete (QA-024):** borrar un presupuesto recurrente (lógico) sirve de
  "lápida" para su período — `ensure_recurring_budgets_for_period` cuenta también las filas
  soft-deleted en el chequeo "ya hay fila para este período". Borrar = saltar ese mes; la
  recurrencia sigue en los meses siguientes (la fila borrada ya no es plantilla). Semántica
  explicada en el copy del confirm del frontend: "Se borra solo el de este mes; los meses
  siguientes se siguen generando."
- **Serie y corte de la recurrencia (flujo corto 2026-10-03):** una serie es el conjunto de
  presupuestos de un usuario con la misma categoría **y moneda**. La generación perezosa clona
  la fila activa más reciente de la serie en un período **estrictamente anterior** al pedido,
  y **solo si es recurrente**: la fila más reciente decide. Desmarcar `is_recurring` en un
  `PUT` (transición `True → False`) pone en `False`, en la misma transacción, las filas activas
  posteriores de la serie resultante (montos intactos, lápidas intactas); los meses anteriores
  no cambian. Volver a marcar (`PUT`) o crear una fila recurrente (`POST`) reinicia la serie.
  Consecuencia aceptada: un presupuesto manual no recurrente en un mes posterior también
  termina la serie desde ahí. Pedir un mes anterior al inicio de la serie no genera filas.
- **Validación de período en `PUT` (QA-023):** `month` 1–12, `year` 2020–2100, `currency`
  `^[A-Z]{3}$` — valores fuera de rango/patrón → `422`.
- **Cambiar el límite de un recurrente (Fase 57, D57-1)** lo cambia también en los meses posteriores ya generados de la
  misma serie que conserven el monto anterior, y ahí el aviso vuelve a empezar. Los ajustados a mano no se tocan. No se
  propaga si en el mismo `PUT` cambia la categoría, la moneda o el mes, o se desmarca la casilla, ni más allá del primer
  mes posterior que no se repite: ahí termina la serie.
- **Mover un recurrente (Fase 57, D57-3)** a otra categoría, moneda o mes deja una lápida en su lugar de origen: no
  reaparece ese mes, y la serie de origen sigue en los siguientes. Si solo pasa a un mes anterior no la deja: el mes de
  origen lo genera la propia serie.
- **Límite aceptado:** mover una fila no recurrente no deja lápida. Si un mes anterior de la serie se repite, reaparece.

## Eliminaciones

- No se puede borrar una cuenta con transacciones.
- No se puede borrar una cuenta que respalda sobres activos (Fase 35).
- No se puede borrar una cuenta con transferencias, como origen o destino (`409`, Fase 39 D17).
- No se puede borrar una categoría con transacciones.
- No se puede borrar una categoría con presupuestos activos.
- No se pueden borrar categorías base del sistema.
- No se puede borrar una cuenta o categoría ajena al usuario autenticado.
- No se puede borrar ni editar una categoría base del sistema.

## Zona horaria (Fase 34)

Spec: `docs/specs/fase_34_spec.md`. Contratos de API en `API_REFERENCE.md`.

- **`User.timezone`** (`String(64)`, `NOT NULL`, default `America/Bogota`) es la única fuente de
  "día", "semana" y "mes" del backend. Se valida contra `zoneinfo.available_timezones()` en un único
  helper (`core/timezones.py`). Por `PATCH /users/me/preferences` una zona inválida da `422` de
  dominio; en el **registro** (email o Google) una zona ausente o inválida cae al default y **no
  falla**, y en Google solo se aplica cuando el login **crea** al usuario.
- **Cambiar la zona no recalcula ni toca nada guardado**: los instantes de las transacciones no se
  modifican, solo cambia cómo se agrupan en días, semanas y meses.
- **Todo límite de período sale de `core/periods.py`** (`resolver_mes`, `rango_mes`,
  `limites_semana`, `rango_dias`, `dia_local`, `instante_de_dia`, `resolver_rango`): funciones puras
  con `ahora` inyectado que devuelven datetimes **aware en UTC**. Prohibido construir `datetime(...)`
  naive o resolver "mes/semana actual" desde UTC fuera de ese módulo (verificado con `grep`).
- **El límite superior es siempre exclusivo** (`< fin`, nunca `<=`; Fase 31 B6). Un `end_date`
  solo-día cubre todo ese día hasta las 00:00 local del día siguiente. El mes en curso termina igual, al final de hoy.
- **Dashboard, `monthly-summary` de cuenta, presupuestos, alertas y presupuestos recurrentes** usan el
  mes de la zona del usuario: el "mes actual", el "mes futuro" rechazado y el guard de generación
  recurrente se evalúan en esa zona. Los presupuestos anticipados (mes futuro) se siguen evaluando
  completos. Los totales de un mismo período coinciden entre dashboard, Analítica, `/transactions`,
  presupuestos, alertas y resumen semanal.
- **Categorías ocultas en la dona (Fase 61):** no cuentan en ninguna cifra de Analítica, ni sus gastos ni sus ingresos. Ahí los totales
  dejan de coincidir con las demás pantallas a propósito, y un aviso lo dice. No afecta a presupuestos ni al dashboard.
- **Fecha de la transacción** (`POST`/`PUT /transactions`): un solo-día `YYYY-MM-DD` igual a **hoy en
  la zona del usuario** se guarda con la hora real (`now()`); de **otro día**, a las **12:00 locales**
  de ese día (robusto a un cambio de zona de ±12 h). Un datetime con zona se guarda tal cual y uno
  naive se lee como UTC. Sin `date` se usa `now()`.
- **La serie de flujo agrupa con las zonas de Postgres**, y el resto con las de Python. Si sus datos horarios difieren, un gasto
  cerca de medianoche cae en otro día (QA-068, La Habana). Por eso `docker-compose.yml` y la suite fijan la versión de la imagen.
- **Rangos `start_date`/`end_date`** de `/transactions`, `cashflow-series` y `category-distribution`
  aceptan solo-día (en la zona del usuario) o datetime completo (instante tal cual; un `end_date`
  datetime es inclusivo, para no romper clientes curl/API key). El `400` de "inicio mayor que fin"
  existe solo en `/transactions`.
- **SQLite es solo UTC:** el bucket por día/mes de `cashflow-series` agrupa con `AT TIME ZONE` en
  Postgres; la rama `strftime` de SQLite (opt-in offline) sigue en UTC y no ejercita zonas. La sesión
  Postgres sigue forzada a UTC (QA-022).
- **Datos históricos (migración `c7d3e9a4b1f6`):** las filas de `transactions` (incluidas las
  borradas lógicamente) con hora exactamente `00:00:00.000Z` se movieron a las `17:00:00Z` del mismo
  día UTC (= 12:00 Bogotá), conservando el día que tecleó el usuario. Algunas filas del primer día de
  un mes pasan al mes que les corresponde: es un efecto aceptado. Los saldos no cambian. El
  `downgrade` es simétrico (`17:00:00.000Z` → `00:00:00Z`).

## Sobres y disponible real (Fase 35)

Spec: `docs/specs/fase_35_spec.md`; dirección en `docs/VISION_FINANZAS_RESPONSABLES.md`.

- Un **sobre** reserva dinero de una cuenta sin moverlo: aportar o retirar **no** crea transacción ni
  toca `Account.balance` (`FundEntry.transaction_id` es `NULL` en los movimientos manuales; lo usa solo
  el gasto contra sobre, ver "Gasto contra sobre" abajo).
- **Saldo del sobre = `SUM(fund_entries.amount)`**; no existe columna `balance`. `fund_entries` es un
  libro **append-only**: la API nunca actualiza ni borra filas (aporte `> 0`, retiro `< 0`; lo
  garantizan CHECK en DB).
- Aportar y retirar toman `SELECT … FOR UPDATE` sobre el sobre antes de leer el saldo. Un **retiro
  mayor al saldo** es `422`; el saldo de un sobre nunca es negativo.
- **Moneda del sobre = moneda de su cuenta**, sin conversión; mover un sobre a otra cuenta exige la
  misma moneda. Una cuenta puede tener varios sobres. Un sobre ajeno es `404`.
- Meta: exactamente uno de `target_amount` / `target_months` (CHECK en DB). `target_months` solo en el
  fondo de emergencia: meta = N × **gasto promedio mensual** de los hasta 3 meses completos anteriores
  (todas las cuentas, moneda del sobre, desde el mes de la primera transacción); sin historial no hay
  meta efectiva. "Gasto esencial" no existe todavía (backlog de `docs/ROADMAP.md`).
- El **fondo de emergencia solo cuenta dinero líquido**: se respalda con una cuenta normal: crear, mover o desarchivar un `emergency` sobre una cuenta `credit` es `422`, igual que pasar a `credit` una cuenta con uno activo (QA-066). Mover un sobre a otra cuenta con gastos pagados con él vivos es `409`: el gasto debe salir de la cuenta que respalda el sobre. El CDT, cuando
  llegue, será un módulo aparte.
- **Gasto anual con fecha** (Ajuste A4): `annual_expense` exige `target_date` al crear y no admite
  `target_date: null` en `PUT` (`422`); `goal` y `emergency` la dejan opcional. Sin CHECK ni migración: los
  `annual_expense` legados sin fecha siguen siendo válidos.
- **Cuota del mes siguiente** (Ajuste A2): `next_month_contribution = remaining / (months_remaining − 1)`
  hacia arriba al centavo; `null` sin fecha, con `months_remaining ≤ 1` o sin nada por aportar.
  `required_contribution` sigue siendo la cuota de este mes.
- **Ritmo** (`pace`): `completed` si saldo ≥ meta; sin `target_date` no hay ritmo (`null`); con fecha,
  `behind` si el saldo está por debajo de lo lineal esperado desde la creación, o si la fecha ya pasó sin
  cumplir. Meses restantes = diferencia de meses calendario en la zona del usuario (mín. 1 si la fecha no
  pasó). Todo se calcula en `app/services/funds.py`; el frontend no recalcula.
- **Archivar** exige saldo `0` (primero se retira, lo que libera el dinero al disponible). **Borrar**
  (Ajuste A1) elimina el sobre y su libro en cualquier estado y con cualquier saldo (`FOR UPDATE`, sin
  `ON DELETE CASCADE`): el saldo vuelve al disponible y `Account.balance` no cambia. Con gastos enlazados
  (Fase 36) también se permite: las transacciones quedan intactas como gasto normal. No se puede
  borrar una cuenta con sobres **activos** (`400`). Si el saldo de la cuenta baja de lo apartado (se
  gastó de ella), los sobres reportan `backing_shortfall > 0` ("sobre sin respaldo"): se avisa, no se
  bloquea. Los sobres se borran en la cascada de `delete_user_cascade`.
- **Disponible real** (`GET /dashboard/summary`): `free_to_spend = accounts_total − committed` por moneda,
  sobre **todas** las cuentas y los sobres activos; foto de hoy, independiente del mes consultado. Puede
  ser **negativo** y eso **no bloquea nada** (no se impide gastar ni aportar): se informa. El flujo
  mensual sigue siendo la cifra principal del dashboard.
- **Por cuenta (Fase 60, `GET /accounts/availability`):** las mismas cifras, y "Libre este mes", para cada cuenta. Un sobre
  resta en la cuenta que lo respalda y un recurrente en la suya; la suma por moneda es la del dashboard.
- **Límites aceptados:** el detalle de un sobre devuelve sus 50 movimientos más recientes, sin paginación. No hay
  endpoint para ajustar su saldo: se corrige aportando o retirando.

## Págate primero (Fase 47)

Spec: `docs/specs/fase_47_spec.md`.

- **Aporte mensual fijo** (`funds.monthly_contribution`, opcional): solo sin `target_date` (`422` con los dos). La cuota
  del mes es `min(aporte − lo aportado este mes, lo que falta para la meta)`.
- **Lo aportado este mes** (Fase 56, reemplaza D47-3), igual en todos los sobres, también con fecha objetivo: solo aportes
  y retiros manuales, en orden y sin bajar de 0. Un retiro descuenta primero lo aportado antes en el mes; lo que sale de
  ahorro de meses anteriores no infla la cuota. Pagar un gasto con el sobre, corregirlo o borrarlo no es aportar ni
  retirar. Con fecha objetivo, lo gastado o retirado se reparte entre los meses que quedan.
- **"Pagado"** (`is_paid`, Fase 56): activo, saldo 0 y gastos por al menos el 80 % de la meta, contando el monto entero de
  cada gasto. Se suman hasta que queda pagado; el primer aporte posterior empieza un ciclo en 0 (salvo que se retire entero antes de gastar), así que un sobre anual no
  arrastra lo del año pasado. Sin meta calculable basta con vaciarlo pagando. Con aporte mensual nunca está pagado: si se
  vacía, hay que reponerlo.
- **Reparto de un ingreso:** propone los sobres activos de la cuenta del ingreso con cuota pendiente, hasta agotarlo:
  fondo de emergencia, con fecha (la más cercana primero), sin fecha. Toda la cuota pendiente, no una fracción por ingreso.
- Solo reparte un ingreso **del mes en curso** (zona del usuario) con categoría de ingreso. En una categoría de gasto es un
  reembolso. Un recurrente confirmado con fecha de un mes anterior tampoco propone.
- Confirmar crea un aporte por sobre, todos o ninguno, sin mover la cuenta. La suma no puede superar el ingreso (`422`).
  Locks: transacción → sobres por id. Los aportes no guardan el ingreso: borrarlo no los deshace.
- **Tasa de ahorro** (`savings_rate`): (ingresos − gastos) / ingresos del mes, moneda preferida y las mismas cuentas del
  balance. `null` sin ingresos; puede ser negativa. Un gasto pagado con sobre cuenta como gasto; aportar a un sobre no
  la cambia. Analítica muestra la misma tasa sobre los totales del período, la cuenta y la moneda elegidos (Fase 49), no
  el promedio de los meses.
- **Límite aceptado:** los aportes no guardan de qué ingreso salieron, así que por la API se puede repartir dos veces
  el mismo ingreso con claves de idempotencia distintas.

## Gasto contra sobre (Fase 36)

Spec: `docs/specs/fase_36_spec.md` (decisiones D1–D17).

- Un **gasto** (`expense`) se paga con un sobre mandando `fund_id` en `POST`/`PUT /transactions`. Solo
  gastos (`422` con ingreso) y de la **misma cuenta** que respalda el sobre (`422`; no hay transferencias,
  QA-030 sigue abierto). Sobre ajeno/inexistente `404`; archivado `409`.
- **Cuenta como gasto real** (D1): el gasto enlazado es gasto real en flujo, KPI, total de la categoría, Analítica y
  resumen semanal (la regla de la Fase 31 no cambia). `planned_expense` es solo un **desglose** (monto
  total de la transacción enlazada) en `GET /dashboard/summary` y `/cashflow-series`.
- **Los presupuestos son la excepción (Fase 53, reemplaza D8):** ellos y sus avisos cuentan solo la parte que el sobre
  no cubrió, en cualquier mes. Un gasto de 100 con 80 del sobre cuenta 20. Quitar el sobre, o borrarlo, hace que el gasto
  vuelva a contar completo; borrarlo no evalúa avisos.
- **Monto aplicado = `min(gasto, saldo del sobre)`** (D3): el excedente es gasto normal y con el sobre en `0`
  no se crea entrada ni enlace. El libro registra un `withdrawal` negativo con `transaction_id`; reajustes y
  devoluciones son `adjustment` con el mismo `transaction_id`. Monto aplicado a una transacción =
  `-SUM(amount)` de sus entradas; una transacción está enlazada a un sobre mientras esa suma sea negativa
  (desvincular la deja en 0). Una transacción pertenece a lo sumo a un sobre: lo garantiza el servicio con
  el row-lock del sobre, no la base (el índice `ix_fund_entries_transaction_id` no es único).
- **Editar** (D5): cambiar el monto reajusta con un `adjustment` por la diferencia (mismo tope); `fund_id`
  ausente conserva el enlace, `null` desvincula y devuelve, otro id devuelve al viejo y aplica al nuevo en
  la misma transacción SQL; cambiar de cuenta o pasar a ingreso un gasto enlazado es `409` salvo que el
  mismo `PUT` mande `fund_id: null`. **Borrar** (D4) devuelve lo aplicado, una sola vez.
- **Sobre archivado** (D16, corregida en la Fase 56): su saldo sigue en 0. Al borrar o rebajar un gasto enlazado, lo
  aplicado baja y el dinero queda libre en la cuenta: el libro registra la devolución y, enseguida, un `adjustment`
  contrario sin `transaction_id`. Cambiar o quitar su enlace es `409`. **Limitación documentada:** el `planned_expense` histórico de un mes puede
  cambiar al editar o borrar una transacción enlazada (el desglose se calcula en vivo, no es una foto).
- **Borrar un sobre con gastos enlazados** (D12): se permite; se borran sus entradas y las transacciones
  quedan intactas (`Account.balance` y totales no cambian), solo pierden la marca de planeado. Archivar
  conserva el historial.
- **Fondo de emergencia** (Fase 56, reemplaza D11): el promedio mensual de gasto (meta y runway) excluye solo
  la parte que cubrió un sobre, que ya estaba provisionada. El resto del gasto cuenta.
- **Locks** (D17): transacción → sobre → cuentas (por id). En crear, el sobre se bloquea antes del `INSERT`
  y de tocar `Account.balance`; la lógica vive en `app/services/funds.py` y el router de transacciones
  sigue siendo dueño del `commit`.

## Recurrentes (Fase 37)

- **Propone, no registra solo:** una regla nunca crea una transacción sin que el dueño la confirme. No hay job:
  una ocurrencia está pendiente si `next_date <= hoy` (`periods.dia_local`, zona del usuario).
- **Calendario por días:** `start_date`/`next_date` son `Date` en la zona del usuario. La ocurrencia n se calcula
  siempre desde `start_date` (el día 31 y el 29 de febrero se recortan al último día del mes y vuelven a su día).
  Frecuencias: semanal (7 días), mensual, anual; la quincena son dos reglas mensuales.
- **Orden y concurrencia:** `confirm`/`skip` exigen `occurrence_date == next_date` y que ya haya vencido (`409`);
  toman `FOR UPDATE` de la regla como primera consulta (orden regla → cuentas), así dos confirmaciones
  concurrentes no duplican y `confirm` vs `DELETE` no deja nada a medias.
- **Confirmar = transacción normal:** moneda de la cuenta, `ledger.registrar_impacto`, alertas de presupuesto
  después del `commit` (un fallo del motor no revierte). Si la regla tiene sobre, el gasto queda enlazado a él.
- **Esquema inmutable:** `frequency`, `start_date` y `type` no se editan (`422`). Reanudar salta a la primera
  ocurrencia `>= hoy` y descarta las vencidas: la interfaz dice cuántas (`resume_discards`) y pide confirmación (Fase 59).
  Pausar no toca `next_date`. Pausada: fuera de pendientes y calendario, `confirm`/`skip`
  `409`, y cuenta como "ya recurrente" para las sugerencias.
- **Sugerencia aceptada (Fase 59):** la regla recuerda el cargo del que salió (`source_name`), así que renombrarla no hace
  volver la sugerencia. Una regla renombrada antes de la Fase 59 sí la vuelve a mostrar.
- **Borrado de cuenta o categoría:** `DELETE /accounts/{id}` y `DELETE /categories/{id}` dan `409` si hay reglas
  (activas o pausadas) que las usan. Como defensa, si igual desaparecen, la regla sigue listada
  (`account_missing`/`category_missing`, `is_due = false`), no propone ni proyecta, y `confirm` responde `404`.
- **Cambio de cuenta:** una regla solo se mueve a una cuenta de la misma moneda (`422`).
- **Límites:** hasta 100 reglas por usuario; `start_date` entre un año atrás y 10 años adelante; `name` <= 100.
- **Cifras existentes intactas:** `monthly_equivalent` y `monthly_commitment` son informativos; no entran en
  `free_to_spend`, flujo, presupuestos ni Analítica. Lo que falta por pagar este mes sí tiene cifra propia (abajo). Borrar la regla no toca transacciones ya confirmadas.
- **Borrado de usuario:** `delete_user_cascade` borra sus reglas antes de sobres, cuentas y categorías.
- **Libre este mes (Fase 46):** `free_this_month = free_to_spend − pending_recurring`, por moneda. `pending_recurring`
  suma las ocurrencias sin resolver de las reglas de gasto activas desde `next_date` hasta fin de mes (zona del usuario),
  con todas las vencidas y sin el tope de 12 de `/pending`. `free_to_spend` no cambia de definición.
- **Regla pagada con un sobre (Fase 46):** `fund_id` opcional, solo gastos y sobre activo de la misma cuenta. Lo pendiente
  resta `max(0, ocurrencias − saldo)`, sumando por sobre. Confirmar aplica `min(monto, saldo)`; con el sobre archivado o
  vacío registra el gasto sin enlace, nunca lo bloquea. Un sobre con reglas no cambia de cuenta (`409`); borrarlo las deja
  sin sobre; mover la regla de cuenta exige soltarlo (`422`).
- **Pagado a mano (Fase 52):** un movimiento ya registrado puede resolver la próxima ocurrencia, vencida o que venza este
  mes. La app sugiere (mismo tipo, cuenta y categoría, monto ±25 %, 10 días o 3 si es semanal) y el dueño confirma; a mano
  se puede elegir otro del mismo tipo y moneda. Solo avanza `next_date`: no toca saldos, sobres ni el monto de la regla.
- **Vínculo (Fase 52):** `transactions.recurring_rule_id` y `recurring_occurrence`, también al confirmar. Un movimiento
  resuelve una sola ocurrencia (`409`). Borrarlo no la reabre; borrar la regla lo deja sin vínculo, y editarlo a otro
  tipo u otra moneda también, sin reabrirla. Las confirmaciones
  anteriores a la Fase 52 no lo tienen. Locks: regla → transacción.
- **Locks (Fase 46):** regla → sobre → cuenta, también al crear o editar la regla y al borrar el sobre.

## CDT (Fase 38)

- **Solo se redime desde el vencimiento:** `redeemed_on` (o hoy, si se omite) anterior a `maturity_on` es `422` y el CDT
  sigue vigente. Un CDT es un depósito a término: la redención anticipada, la penalización del banco y la venta en
  mercado secundario no se modelan.
- **Aislado del libro contable salvo vínculo opcional (Fase 39):** sin vínculo, crear, editar, redimir o borrar un
  CDT no mueve `Account.balance` ni crea `Transaction`. Redimir sin cuenta solo cambia de estado y guarda
  `redeemed_on` y `final_amount` (defecto: capital + interés causado a esa fecha). Con vínculo, ver
  "Transferencias entre cuentas".
- **Interés causado:** `capital × ((1 + r)^(d/365) − 1)`, `r = rate_ea/100`, `Decimal`, redondeo `ROUND_HALF_UP`
  a centavo, bruto (sin retención ni GMF). `d` = días entre `opened_on` y hoy (zona del usuario), acotado a
  `[0, plazo]`: no se causa interés después del vencimiento ni antes de abrir.
- **Patrimonio, no disponible:** un CDT vigente suma `capital + interés causado` a `cdt_total`/`net_worth`
  (`GET /dashboard/summary`). **Nunca** entra en `free_to_spend`, `committed`, sobres ni el fondo de emergencia,
  que solo cuentan dinero líquido. Un CDT redimido deja de contar.
- **Aviso de vencimiento solo en la UI:** `alert` = `due_soon` (1-15 días) o `matured` (vence hoy o ya venció
  sin redimir). Sin job, push ni fila en `notifications`.
- **Deshacer redención (Fase 54):** el CDT vuelve a vigente, se borran la transferencia de redención y su ingreso, y la cuenta
  pierde ese dinero aunque quede en negativo. Antes se muestra cuánto sale y en cuánto queda. Sin cuenta no mueve saldos.
- **Ingreso "Rendimientos" enlazado (Fase 54):** `cdts.income_transaction_id`. Borrarlo o cambiarle monto, cuenta, tipo o fecha es
  `409`; descripción y categoría se editan. Los redimidos antes de la Fase 54 se enlazaron solo si había un único ingreso
  que coincidiera; si no, el ingreso es uno cualquiera y deshacer no lo toca.
- **Estados y límites:** `active` ↔ `redeemed`. Solo un vigente se
  edita (`409` si no). `0 < rate_ea <= 100`, `principal > 0`, `maturity_on > opened_on`, plazo <= 10 años,
  `opened_on` entre hoy − 10 años y hoy + 1 año, hasta 50 CDT por usuario. Moneda propia, sin conversión.
- **Concurrencia:** `PUT`/`redeem`/`undo-redeem`/`DELETE` toman `FOR UPDATE` (CDT → transferencia → transacción → cuentas); dos `redeem` simultáneos dan un `200` y un `409`.
- **Borrado de usuario:** `delete_user_cascade` borra sus CDT (y antes sus transferencias).

## Transferencias entre cuentas (Fase 39)

- **Las transferencias no son flujo (D1).** Viven en su propia tabla `transfers`, no crean filas en
  `Transaction` y ningún KPI, dona, `cashflow-series`, Analítica, presupuesto, alerta ni resumen semanal las lee.
  Solo mueven `Account.balance` vía `ledger.py`: sale `amount_out` del origen, entra `amount_in` al destino. Por
  eso `balance = opening_balance + neto de transacciones + entradas − salidas de transferencias`, y
  `POST /accounts/{id}/reconcile` suma las transferencias (incluidas las de CDT).
- **Monedas y tasa (D2/D9).** Las monedas salen de las cuentas y se guardan en la transferencia. Misma moneda:
  `amount_in = amount_out`. Distintas: exactamente uno de `amount_in` / `exchange_rate` (COP por 1 unidad
  extranjera, solo pares con COP). La tasa es un dato derivado que no se persiste; sin ganancia/pérdida
  cambiaria. Por eso no se cambia la moneda de una cuenta con transferencias (`400`).
- **Forma (D3/D10).** Sin `cdt_id`: ambas cuentas presentes y distintas. Con `cdt_id`: exactamente una cuenta
  (origen = constitución, destino = redención); un CDT tiene a lo sumo una de cada una (`CHECK` + índices únicos
  parciales). `amount_out` y `amount_in` > 0.
- **Cuentas de crédito (D5).** Origen o destino sin reglas especiales; pagar la tarjeta es una transferencia,
  comprar con ella sigue siendo gasto.
- **Sobres (D6).** Una transferencia puede dejar la cuenta de origen bajo lo comprometido en sus sobres activos:
  no bloquea; `POST`/`PUT` devuelven `warnings` `BELOW_COMMITTED` y el disponible real puede ser negativo.
- **Editar, borrar y concurrencia (D7).** `PUT`/`DELETE` revierten el efecto anterior y aplican el nuevo en un
  solo juego de `UPDATE` ordenado por `account_id`; las cuentas se bloquean con `FOR UPDATE` en ese orden, así
  que A→B y B→A simultáneas no hacen deadlock. Borrado real. Las transferencias de un CDT solo se editan o borran
  desde el CDT (`409` en `/transfers`).
- **Reintentos (Fase 58).** `POST /transfers/` admite `Idempotency-Key`; la clave y la huella del envío viven en la fila. Repetirlo
  devuelve la original como esté hoy, y con otro contenido es `409`. Borrarla libera la clave.
- **Fechas (D13).** Mismas reglas que `Transaction` (solo-día en la zona del usuario o datetime).
- **Cuentas (D17).** `DELETE /accounts/{id}` -> `409` con transferencias; `delete_user_cascade` las borra antes
  de cuentas y CDT.
- **CDT vinculado (D11/D12).** El vínculo es opcional y la cuenta debe ser de la moneda del CDT (`422`).
  Constitución (`source_account_id`): transferencia cuenta -> CDT en `opened_on`; editar capital, apertura,
  moneda o cuenta la actualiza y reajusta saldos; no se puede desvincular. Redención (`account_id`): transferencia
  CDT -> cuenta por el **capital** más, si `final_amount > principal`, un ingreso real por la diferencia en la
  categoría base "Rendimientos" (cuenta como flujo; sin retención ni GMF); `final_amount < principal` con cuenta
  es `422`. Borrar un CDT vigente vinculado revierte la constitución; uno redimido con transferencias es `409`.
  `net_worth` no cuenta dos veces el capital: al constituir, sale de la cuenta y entra como CDT.

## Dashboard

- El resumen usa datos agregados del backend.
- El progreso de presupuestos ya sale calculado para uso directo del Frontend.
- El dashboard expone además serie temporal de flujo de caja y distribución por categoría.
- El período consultado (`?year=&month=`, ambos o ninguno) es un mes calendario **en la zona del
  usuario** (`User.timezone`, Fase 34; antes UTC): sin parámetros es el mes actual de su zona. El rango es semiabierto `[día 1 00:00, fin)` — el mes en curso
  termina al final de **hoy** (QA-057: un gasto de hoy anotado ayer cuenta desde las 00:00; uno de mañana todavía no) y un mes ya cerrado tiene como techo el primer instante del mes siguiente, **exclusivo**
  (Fase 31, Decisión B6 — antes era "hasta el último día a las 23:59:59", y un `<=` contra ese
  valor perdía cualquier instante con fracción de segundo después de esa marca, QA-019).
- `balances` es siempre el saldo **actual** (stock) de las cuentas, con independencia del mes
  consultado: no es un saldo histórico ni una foto del mes pedido.
- `monthly_flow_balance` es siempre ingreso real − gasto real en la moneda preferida, en
  cualquier mes — igual en el mes en curso que en un mes cerrado (Fase 31, Decisión B9, Q9).
  Nunca `null`: sin filas vale `0.00`, y puede ser negativo (a principio de mes, antes de
  cobrar — es un dato, no un error). `monthly_income` (el ingreso declarado por el usuario)
  **no participa de este cálculo**: es una referencia visual del frontend, sin ningún cómputo
  detrás. `monthly_flow_basis` se conserva en el contrato pero queda `deprecated` — siempre
  vale `"actual"` desde esta fase (antes tenía dos bases, `"declared"` en el mes en curso y
  `"actual"` en uno cerrado). En cualquier caso solo cuenta la moneda preferida: no hay
  conversión de moneda en ningún punto.
- Todas las cifras de `GET /dashboard/summary` (balance, ingresos, gastos, planeado, tasa de ahorro
  y disponible) suman **todas** las cuentas, igual que las barras y los presupuestos.
- `first_transaction_month` (mes, en la zona del usuario, de la transacción más antigua, sobre todas las cuentas) e
  `expense_currencies` (monedas con gasto en el mes, sobre todas las cuentas) existen para que
  el frontend navegue el mes y ofrezca el selector de moneda sin recalcular nada.
- **Promedio mensual por categoría** (`GET /dashboard/category-monthly-average`, Fase 42, D42-1):
  promedio de una categoría en los hasta **6 meses calendario completos anteriores** al mes (en la
  zona del usuario) que contiene `period_start`; ese mes y los posteriores nunca entran. Misma
  moneda y cuenta que el gráfico, y misma medida que la rebanada de `category-distribution`
  (`type` o `neto` = gasto − ingreso, sumado sobre la ventana). Los meses sin movimientos cuentan
  0. El divisor es 6 si el primer movimiento de la categoría (mismos filtros) es de la ventana o
  anterior a ella; si es posterior al inicio de la ventana, los meses calendario desde el de ese
  primer movimiento (inclusive) hasta el último de la ventana, mínimo 1. Sin movimientos antes del
  mes visto: `average = null`, `months = 0` (el frontend muestra «—», no 0). `Decimal` redondeado a 2 decimales (half-up), calculado en
  el backend; las transferencias no son `Transaction`, así que no entran. `404` si la categoría no
  es del usuario ni del sistema o la cuenta es ajena.
- Cada bucket de `cashflow-series` trae `net = income − expense` (Fase 42, D42-2), calculado en el
  backend para que el frontend no reste.

## Notificaciones (Fase 13 §13.5 / Fase 14 §14.7)

- Hay dos tipos de aviso: **alertas de presupuesto** (`budget_threshold_80`,
  `budget_threshold_100`) y **resumen semanal** (`weekly_summary`).
- Un aviso se persiste primero en la bandeja in-app (`notifications`); el push es
  best-effort sobre la misma fila (el aviso nunca "existe" en push sin existir en la
  bandeja, ni al revés). Tocarla abre su destino (`url` del payload: `/budgets` o `/`), también con la app ya abierta (QA-067), salvo con un diálogo abierto o
  un campo enfocado: ahí no navega, para no perder lo escrito.
- Idempotencia — "un aviso por evento/periodo" — es una garantía de base de datos, no
  solo de aplicación:
  - alertas de presupuesto: `budgets.alerted_threshold` guarda el mayor umbral avisado (0, 80 o 100) y se marca con
    un `UPDATE` condicionado en el mismo commit que el aviso (Fase 57). Vaciar la bandeja no lo borra; vuelve a 0 si
    cambia la categoría, la moneda, el mes o el límite;
  - resumen semanal: uno por `(user_id, type, period_key)` para filas con período ISO
    (`uq_notifications_user_type_period_active`).
- **Los presupuestos del mes en curso se reevalúan cada hora y al arrancar** (Fase 57, job `budget_alerts`), para que un
  gasto con fecha futura avise cuando llega su día. **Límite aceptado:** si es del último día del mes y el equipo
  estuvo apagado hasta el siguiente, no avisa.
- El aviso nombra el mes cuando no es el actual, y el porcentaje se trunca: con 99,6 % dice 99 %.
- Un fallo del envío push nunca rompe la operación que lo originó (transacción o job);
  el aviso ya quedó en la bandeja. Sin VAPID configurado, el push se omite en silencio
  (con log) y solo queda la bandeja.
- El push de las alertas de presupuesto sale **después de responder** la petición (Fase 50): el aviso
  ya está guardado, así que si el servidor se reinicia en ese instante solo se pierde el push. El del
  resumen semanal sale en el propio job.
- El resumen semanal es opt-out (`User.weekly_summary_enabled`, default `true`); se
  genera desde el lunes 07:00 **en la zona del usuario** sobre la moneda preferida del usuario (si solo hubo gasto en
  otras, lo dice, Fase 57); la
  semana que resume es lunes–domingo **en la zona del usuario** (Fase 34, B10; ver "Zona horaria").
- **Se recupera si la app estaba apagada (Fase 44):** el job corre al arrancar el backend y cada hora, y
  manda el resumen de la semana cerrada a quien le falte, hasta el lunes siguiente a las 07:00. Solo la
  última semana cerrada: no se acumulan semanas viejas. `User.last_weekly_summary_period` recuerda la
  última generada, así que un aviso borrado de la bandeja no reaparece. Quien se registró después de
  que cerró la semana no lo recibe.
- **El resumen del lunes es de la semana anterior (Fase 33, QA-037/038):** el job pasa
  un instante de la semana anterior como referencia (el domingo previo al lunes local en curso, Fase 44), así que describe la semana lunes–domingo que acaba de cerrar y
  su `period_key` es el de esa semana. Los límites de la semana son aware (en la zona del usuario desde la Fase 34; `SUMMARY_TIMEZONE` ya no existe) y
  `build_weekly_summary` rechaza con `ValueError` una referencia naive. El texto habla de "la semana
  pasada".

- **Validación de paginación (QA-025):** `GET /notifications` valida `skip` ≥ 0 y `limit`
  1–1000 (default 50). `limit=0`, negativo o `>1000` → `422`.
- **Límite aceptado:** un push que falla (p. ej. sin red) no se reintenta; el aviso queda en la bandeja.
