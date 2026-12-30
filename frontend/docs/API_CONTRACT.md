# Contrato de API del Frontend

## Propósito

Este documento define cómo el frontend consume el backend de Oikos y qué supuestos puede hacer sobre los datos recibidos.

La regla base es simple: el frontend no recalcula saldos, progreso de presupuestos ni agregados financieros. El backend es la fuente de verdad.

## Base URL y autenticación

- Base URL: `NEXT_PUBLIC_API_URL`
- Fallback local: `http://localhost:8000`
- Prefijo de versión: `/api/v1` — está centralizado en el `baseURL` del cliente Axios en `lib/api.ts` (`` `${NEXT_PUBLIC_API_URL}/api/v1` ``), no repetido en cada call site. Los ~45 call sites de la app llaman a rutas relativas sin prefijo (ej. `api.get('accounts/')`); las rutas documentadas abajo omiten `/api/v1` por brevedad pero es lo que efectivamente se resuelve en runtime.
- Autenticación por **cookies httpOnly** (Fase 26, `docs/specs/fase_26_spec.md`): el backend setea cuatro cookies de sesión al autenticar — `access_token` (HttpOnly, 15 min), `refresh_token` (HttpOnly, 30 días, Path acotado a `/api/v1/auth`) y `csrf_token` (NO HttpOnly, legible por JS, mismo Max-Age que el refresh), más `access_expires_at` (NO HttpOnly, `Path=/`, vencimiento del access token en segundos epoch, Max-Age de 15 min menos 30 s; Fase 50).
- El frontend **ya no** lee/escribe JWT en `localStorage` (Decisión F1/F3/B9): la instancia Axios usa `withCredentials: true` y el cookie viaja solo en cada request al mismo origen.
- El frontend **ya no** arma `Authorization: Bearer <token>` (Decisión F1): ese header queda reservado para clientes no-browser (API keys `oikos_pat_...`, que no usan cookies).
- Mutaciones (todo método que no sea `GET`/`HEAD`): el interceptor de request de `lib/api.ts` agrega el header `X-CSRF-Token` con el valor del cookie `csrf_token` (patrón double-submit cookie, Decisión B5). Si el backend recibe una mutación con cookie de sesión pero sin ese header (o con valor distinto), responde `403` `{"detail": "Token CSRF inválido o ausente."}`.

**Renovación de la sesión** (`POST /api/v1/auth/refresh` **sin body**; el cookie `refresh_token`, HttpOnly, viaja solo gracias a `withCredentials`, por eso usa la instancia `api` y no `axios` crudo):

- **Antes de pedir** (Fase 50, `docs/specs/fase_50_spec.md`, D50-2): con sesión (`csrf_token` presente) y sin `access_expires_at`, el interceptor de request espera una renovación antes de enviar. Decide solo por presencia de la cookie, nunca comparando con el reloj. Las rutas `auth/*` no esperan. `X-CSRF-Token` se lee después, porque la renovación rota esa cookie. Si tras renovar la cookie sigue ausente, no se repite en esa carga.
- **Tras un `401`**: se renueva y se reintenta la petición una vez, como red de seguridad.
- **Una sola a la vez**: las peticiones de una pestaña comparten la misma promesa y las pestañas se turnan con `navigator.locks` (D50-4); la que obtiene el turno no repite la renovación si `access_expires_at` ya cambió. Sin esa API, cada pestaña renueva por su cuenta.
- **Fallos** (D50-3): si la renovación responde `401`, redirige a `/login` (salvo en pantallas de auth). Con error de red o `5xx` no redirige: la renovación previa deja que la petición siga su curso y, tras un `401`, la petición se rechaza.

El access token expira en 15 min (bajado de 60 min en Fase 7, §2.5 de `docs/specs/fase_07_spec.md`).

El backend expone además `POST /api/v1/auth/password-reset/request`, `POST /api/v1/auth/password-reset/confirm` y `GET /api/v1/auth/verify-email` (Fase 7, §2.1/§2.2), consumidos por `app/(auth)/forgot-password`, `reset-password` y `verify-email` respectivamente — ver detalle de payloads en `backend/docs/API_REFERENCE.md`.

**Fase 51 — flujos de correo apagados por defecto.** Con `EMAIL_FLOWS_ENABLED=false`, el login no exige verificar y `password-reset/request` y `resend-verification` responden `503`. El frontend usa `EMAIL_FLOWS_ENABLED` de `lib/features.ts` (`NEXT_PUBLIC_EMAIL_FLOWS_ENABLED`, se fija en el build; Compose alimenta ambas con la misma variable): oculta "¿Olvidaste tu contraseña?" y `/forgot-password` muestra un aviso. `/reset-password` sigue activa para los enlaces generados desde el servidor. El párrafo siguiente aplica con la variable en `true`.

**Desde 2026-09-12, `POST /api/v1/auth/login` exige email verificado** (reversa la decisión original de Fase 7 de no bloquear el login): un `403` con `detail` como objeto (`{code: "EMAIL_NOT_VERIFIED", mensaje: "..."}`, no un string) distingue este caso de credenciales inválidas. `login/page.tsx` chequea `detail.code` y, si coincide, muestra un botón "Reenviar correo de verificación" que llama a `POST /api/v1/auth/resend-verification` (`{email}`, enumeration-safe, siempre 200, 5 req/min).

## Endpoints consumidos por el frontend

### Autenticación

- `POST /api/v1/auth/login` → autentica con `OAuth2PasswordRequestForm` (x-www-form-urlencoded:
  `username` + `password`). La respuesta setea los cuatro cookies de sesión (Decisión B6). El body
  sigue devolviendo `access_token` + `refresh_token` + `token_type` por compatibilidad con
  clientes no-browser, pero el frontend **ya no los lee** (Fase 26, Decisión F3): el `Set-Cookie`
  de la respuesta deja la sesión lista.
- `POST /api/v1/auth/google` (Fase 20 §20.3) → login/registro con Google Identity Services.
  Body `{ id_token: string, timezone?: string }` (el `credential` del callback de GIS; `timezone`
  = zona IANA del navegador, Fase 34 §B5: solo se aplica si este login **crea** el usuario;
  ausente/inválida → `America/Bogota`, sin error). Respuesta con **la misma
  forma exacta** que `POST /auth/login`: `{ access_token, refresh_token, token_type }` + los
  cuatro cookies de sesión (Decisión B6). El backend resuelve internamente si es registro nuevo
  (crea el `User` con `email_verified=True` + cuenta por defecto + categorías ocultas) o
  vinculación automática de un email ya existente con contraseña. Consumido por
  `components/auth/GoogleAuthButton.tsx`, que hace `GET /users/me` y redirige según
  `has_transaction_history` (mismo criterio que `login/page.tsx`); desde Fase 26 no guarda
  tokens en `localStorage` (Decisión F3). Errores: `401` token de Google inválido/rechazado
  (firma/audiencia), `403` correo de Google no verificado en el claim, `503` backend sin
  `GOOGLE_CLIENT_ID` configurado. El frontend no renderiza el botón si
  `NEXT_PUBLIC_GOOGLE_CLIENT_ID` falta en build time, así que el `503` solo ocurre si ambas
  variables divergen (botón visible pero backend desconfigurado). Rate limit: 5 req/min, mismo
  que el resto de endpoints de auth anónimos.
- `POST /api/v1/auth/refresh` → rota el refresh token y setea cookies nuevos. Desde Fase 26 el
  frontend lo llama **sin body** (el cookie `refresh_token`, HttpOnly con Path
  `/api/v1/auth`, viaja solo — Decisión F1/Hallazgo 3); el body `{ refresh_token }`
  sigue siendo aceptado para clientes no-browser. Su `401` (token ausente/inválido/expirado)
  **también limpia los cuatro cookies de sesión**, siempre (Fase 31, Decisión B10) — antes no
  limpiaba nada, y una cookie `csrf_token` huérfana dejaba `/login` recargándose en bucle
  (QA-021). El interceptor de `lib/api.ts` no redirige a `/login` si la pantalla actual ya es
  de autenticación (Decisión F4).
- `POST /api/v1/auth/logout` → revoca el refresh token y limpia los cuatro cookies de sesión en
  su propia respuesta (Decisión B7). Desde Fase 26 el frontend lo llama **sin body** (Decisión
  F4) — el cookie viaja solo; el body `{ refresh_token }` sigue siendo aceptado para clientes
  no-browser.
- `GET /api/v1/users/me`
- `PATCH /api/v1/users/me` (acepta `{ monthly_income }` — usado por la card "Balance de \<mes\>" del dashboard para fijar el ingreso mensual esperado inline, cuando todavía no está definido; puramente una referencia visual desde Fase 31, Decisión B9/Q14, no un cálculo)
- `GET /api/v1/users/me/preferences`
- `PATCH /api/v1/users/me/preferences`
- `DELETE /api/v1/users/me` — elimina la cuenta del usuario autenticado (Fase 21 §21.2). Body `{ password }`; `204` si ok, `403` si la contraseña es incorrecta, `401` sin token. Irreversible (hard delete de todo el usuario).

### Cuentas

- `GET /api/v1/accounts/`
- `GET /api/v1/accounts/summary` — saldo total por moneda de **TODAS** las cuentas del usuario (Fase 11 §11.5). Devuelve `BalanceByCurrency[]`. Alimenta el encabezado de `accounts/page.tsx`, para que el total coincida con las tarjetas listadas.
- `GET /api/v1/accounts/availability` (Fase 60) — sobres y recurrentes pendientes por cuenta. Devuelve
  `AccountAvailability[]`: `{ account_id, currency, balance, committed, free_to_spend, pending_recurring,
free_this_month }`, con los montos como `string`. Alimenta `components/accounts/AccountAvailability.tsx` en
  `/accounts` y `/accounts/[id]`; el total por moneda de `/accounts` sale de `dashboard/summary`.
- `GET /api/v1/accounts/{account_id}`
- `GET /api/v1/accounts/{account_id}/monthly-summary` (Fase 17 §17.1.2, Decisión 17.1.2,
  actualizado Fase 30 B2) — saldo/balance del mes de **una sola cuenta**, derivado de sus
  transacciones del mes actual (`monthly_income − monthly_expense`). **Actualizado Fase 30 B2**:
  usa `core.periods.rango_mes_utc` para que el techo del mes en curso sea "ahora" (igual que
  `dashboard/summary`), en vez del fin de mes calendario. Igual que `monthly_flow_balance` del
  dashboard desde Fase 31 (Decisión B9): este endpoint **nunca** devuelve `null` para
  `monthly_flow_balance` — sin transacciones devuelve `0`. Responde
  `AccountMonthlySummary`: `{ currency, monthly_income, monthly_expense, monthly_flow_balance }`.
  Los montos `Decimal` llegan serializados como `string` (Decisión 15.6) — el frontend los
  normaliza con `Number(...)` antes de formatear (ver `AccountMonthlyBalanceCard`).
- `POST /api/v1/accounts/`
- `PUT /api/v1/accounts/{account_id}` — actualización **parcial** desde Fase 24 §24.3
  (Decisión C1): solo aplica los campos presentes en el body, sin resetear a los defaults del
  schema los que se omitan (antes, omitir `highlighted` lo dejaba en `false`). `currency` solo
  se aplica si la cuenta **no** tiene transacciones activas; en caso contrario responde `400`
  con `detail` como string plano ("No se puede cambiar la moneda de una cuenta con
  transacciones asociadas."). Reenviar la misma moneda nunca dispara el guard. `422` al pasar a `credit` una cuenta con un fondo de emergencia activo (QA-066). El frontend web
  **no envía `currency` en este PUT** (el modal de edición no tiene selector de moneda) — el
  cambio queda efectivo solo para callers directos de la API.
- `PATCH /api/v1/accounts/{account_id}/highlighted`
- `DELETE /api/v1/accounts/{account_id}`
- `POST /api/v1/accounts/{account_id}/reconcile` (Fase 16 §16.4) — recalcula `balance` desde
  `opening_balance` + historial de transacciones no eliminadas y aplica la corrección de
  inmediato (sin preview). Devuelve `AccountReconcileResponse` con `account_id`,
  `previous_balance`, `recalculated_balance`, `discrepancy` (los montos llegan como `string`,
  consistente con la serialización `Decimal` → string) y `opening_balance`. El frontend solo
  muestra el resultado ("El saldo está correcto" si `discrepancy` es 0 o
  "Se corrigió una diferencia de $X") e invalida las queries que leen el saldo
  (`account`, `accounts`, `accounts-summary`, `dashboardSummary`).

### Categorías

- `GET /api/v1/categories/`
- `GET /api/v1/categories/{category_id}`
- `POST /api/v1/categories/`
- `PUT /api/v1/categories/{category_id}`
- `DELETE /api/v1/categories/{category_id}`
- `POST /api/v1/categories/{category_id}/hide` (Fase 18 §18.3) — oculta la categoría "para
  mí" (204, idempotente; afecta solo el selector de captura, no históricos ni analítica).
  Válido tanto para categorías de sistema como propias (Decisión Q6 de la spec de Fase 18).
- `DELETE /api/v1/categories/{category_id}/hide` (Fase 18 §18.3) — la vuelve visible (204,
  idempotente).

**Validaciones de entrada (QA-028):**

- `name`: obligatorio, 1–100 caracteres. `strip` + no vacío — `"   "` → `422`.
- `type`: `income | expense`

**Unicidad por usuario y `type` (QA-028):** el nombre normalizado (NFKD→ascii→strip→lower)
no puede repetirse entre las categorías **propias y activas** del mismo usuario **del mismo
`type`**. `400` si se intenta crear/editar con nombre duplicado. Las categorías de sistema
no bloquean (el resolver prioriza la propia).

**Cambio de `type` bloqueado (QA-027):** `PUT` con `type` distinto al actual → `409` si la
categoría tiene transacciones o presupuestos activos asociados. Editar solo el `name` o
mantener el `type` no se bloquea.

### Transacciones

- `GET /api/v1/transactions/`
- `GET /api/v1/transactions/{transaction_id}` — una transacción; `404` si no existe o es ajena (Fase 58). Se relee al abrir la edición.
- `POST /api/v1/transactions/`
- `PUT /api/v1/transactions/{transaction_id}`
- `DELETE /api/v1/transactions/{transaction_id}`

Fase 40: `GET /api/v1/transactions/` acepta además `currency` (código de 3 letras mayúsculas, D13) y `type` (`income` | `expense`, D16), ambos opcionales y aditivos; `total` y la paginación cuentan solo lo filtrado. El detalle de categoría los manda junto con `category_id`, `start_date`/`end_date` del mes, `skip` y `limit=20`.

Filtros soportados por el feed:

- `skip` (default: 0, validado `ge=0`)
- `limit` (default: 100, usado internamente: 50; validado `ge=1, le=1000`; `limit=0` o negativo → `422`; `limit>1000` → `422`)
- `account_id`
- `category_id`
- `exclude_category_id` (Fase 61, repetible) — la usa el panel de una barra de Analítica
- `start_date`, `end_date` (Fase 34, B7) — cada uno acepta **solo-día `YYYY-MM-DD`** (interpretado en
  la zona horaria del usuario; `end_date` incluye todo ese día) **o datetime ISO completo**
  (instante; `end_date` inclusivo). **El frontend manda días `YYYY-MM-DD`**, nunca instantes UTC
  de límite. Valor ilegible → `422` con `detail` string; inicio > fin → `400`. Ídem para
  `cashflow-series` y `category-distribution`.

El endpoint devuelve una respuesta paginada:

- `items`: `Transaction[]`
- `total`: `int` — total de resultados sin paginación, **excluye las borradas** (Fase 31,
  Decisión B5) — antes el conteo sí las incluía aunque `items` ya las excluyera, y "Cargar
  más" quedaba disponible para siempre.
- `page`: `int` — página actual
- `page_size`: `int` — items por página

Concurrencia sobre `PUT`/`DELETE` (Fase 31, Decisión B1, QA-003): dos peticiones simultáneas
sobre la misma transacción se serializan — una segunda petición sobre una transacción que otra
ya borró (también en simultáneo) recibe `404` y no vuelve a mover el saldo.

**Actualización parcial en `PUT` (QA-026):** se usa `model_fields_set` para distinguir
"ausente" de `null` explícito — ausente conserva, `null` limpia. Aplica a `description` y
`payment_method` (la web siempre manda `description`; `payment_method` ausente conserva,
`null` limpia). `date` no acepta `null` explícito (el response exige `datetime` no opcional).

**Pagar con un sobre (Fase 36)** — `POST` y `PUT` aceptan `fund_id` (solo gastos, y de la cuenta que
respalda el sobre). En `PUT`: ausente conserva el enlace, `null` desvincula (devuelve lo aplicado),
otro id mueve el gasto. Errores: `404` sobre inexistente/ajeno, `409` sobre archivado (o un gasto
enlazado que cambia de cuenta o pasa a ingreso sin mandar `fund_id: null`), `422` ingreso o cuenta
distinta. La respuesta trae `fund_id` y `fund_applied_amount` (lo que salió del sobre; el excedente
sobre el saldo es gasto normal). Con el sobre en saldo `0` el gasto se crea sin enlace
(`fund_id: null`, `fund_applied_amount: "0.00"`). El frontend **no calcula** cuánto se aplicará: lo
lee de la respuesta. Las API keys lo aceptan igual.

**`date` de la transacción (Fase 34, B9)** — en `POST` y `PUT` acepta `YYYY-MM-DD` **o** datetime
ISO completo. Solo-día igual a hoy (zona del usuario) → hora real del registro; solo-día de otro
día → 12:00 locales de ese día; datetime con zona → tal cual (sin zona = UTC). El frontend manda
el string del `<input type="date">` sin convertir, y en `PUT` solo cuando el usuario cambió la
fecha (así editar el monto no re-estampa la hora). `TransactionResponse.date` sigue siendo un
datetime (instante); el día que se muestra es el de ese instante **en la zona del usuario**.

Body de creación (`POST`) desde Fase 16 §16.2:

- `category_id` e `account_id` ya no son obligatorios.
- `category` (nombre, `string`, opcional) es una alternativa a `category_id` — **XOR**: se
  debe enviar exactamente uno de `category_id` o `category`. La resolución por nombre es
  case/acento-insensible, filtra por `type` y da precedencia a las categorías propias sobre
  las de sistema. `404` si el nombre no existe; `409` si el usuario tiene más de una
  categoría propia con ese nombre (usar `category_id` en ese caso).
- `account_id` opcional: si se omite y el usuario tiene exactamente una cuenta, se usa esa;
  con más de una cuenta, el backend responde `400` pidiendo `account_id` explícito.

> Nota: `TransactionCreate` tipado por codegen (§16.3) refleja esta forma — ver
> `types/generated/api.ts`. El frontend web no usa estos campos opcionales todavía; el
> `TransactionCaptureForm` sigue enviando `category_id` + `account_id`.

Header opcional en `POST`:

- `Idempotency-Key` (opcional, máximo 255 caracteres): hace el POST idempotente para reintentos
  seguros (Fase 10 §10.4; espejo de `backend/docs/API_REFERENCE.md`, que es el contrato canónico).
  Si la clave ya fue usada antes por el mismo usuario:
  - con un payload idéntico → se devuelve la transacción original sin crear otra ni volver a mover
    el saldo (replay);
  - con un payload distinto → `409 Conflict` ("Esta Idempotency-Key ya se usó con datos
    distintos"); si la transacción original fue eliminada, también `409`. Fase 31 (Decisión
    B7): las mismas dos reglas aplican también si la petición pierde una carrera contra otra
    con la misma clave.

Cómo lo usa el frontend (Fase 58): `useIdempotencyKey` liga la clave al contenido. Reintentar lo mismo la reusa, cambiar algo usa
otra, y tras guardar se renueva. Lo usan `TransactionModal`, `TransactionCaptureForm`, `useCreateTransfer` y `FundMovementModal`.
`GET`/`PUT`/`DELETE` ignoran el header.

**Moneda (Fase 58)** — `POST` y `PUT` responden `422` si `currency` no es la de la cuenta. Los formularios no la mandan.

### Presupuestos

- `GET /api/v1/budgets/`
- `POST /api/v1/budgets/`
- `PUT /api/v1/budgets/{budget_id}`
- `DELETE /api/v1/budgets/{budget_id}`

**Validaciones de entrada (QA-023/QA-025):**

- `month`: 1–12 (`Query(ge=1, le=12)`); `year`: 2020–2100 (`Query(ge=2020, le=2100)`).
- `currency`: código ISO 4217 de 3 letras mayúsculas (`^[A-Z]{3}$`) — `"zzzzzz"`, `""`, `"cop"`, `"XX"` → `422`.

**Respuesta tolerante (QA-023):** `BudgetResponse` no revalida `month`/`year`/`currency` con los
rangos/patrones de entrada; filas heredadas con valores fuera de rango se serializan sin 500.
El response model es tolerante a propósito.

**Lápida de borrado (QA-024):** `DELETE` de un recurrente solo elimina ese mes; la recurrencia
sigue en los meses siguientes (la fila borrada sirve de "lápida" para su período). El confirm
en el frontend dice: "Se borra el de este mes. Si venía de meses anteriores, el siguiente se vuelve a generar desde ahí."

### Dashboard

- `GET /api/v1/dashboard/summary` — incluye `monthly_flow_balance: number` desde Fase 11 §11.3, sin `null` desde Fase 31 (Decisión B9; ver "Contratos de datos" abajo). Desde Fase 29 acepta los query params `year`/`month` y devuelve tres campos nuevos: `monthly_flow_basis` (obsoleto desde Fase 31, siempre `"actual"`), `first_transaction_month` y `expense_currencies` (ver "Navegación por mes del dashboard" y "Contratos de datos > Dashboard"). El mes cerrado se acota hasta el primer instante del mes siguiente, exclusivo (Fase 31, Decisión B6).
- `GET /api/v1/dashboard/budgets-progress` — cada fila incluye `currency` desde Fase 11 §11.1 y `category_id: number` desde Fase 40 (D9, aditivo; el detalle `/categories/[id]` busca su presupuesto por `category_id` y moneda, también en meses pasados). Desde Fase 53 `spent`, `remaining` y `percentage` no cuentan lo pagado con sobres, que viene en `fund_covered`.
  Desde Fase 17 §17.2.3 acepta además un query param opcional `currency: string` (Decisión
  17.2.3): si se pasa, el backend filtra las filas a esa moneda **sin recalcular `spent`**
  (el gasto de cada presupuesto es la suma cruzada de todas las cuentas del usuario en esa
  moneda — filtrar cambia qué filas se muestran, nunca cuánto gastó cada una). El frontend
  lo usa en `accounts/[id]` (las queries propias por cuenta pasan la moneda de la cuenta,
  no la preferida global). Si se omite, se devuelven todas las monedas. Desde Fase 29 acepta
  los mismos `year`/`month` que `summary`, combinables con `currency`.
- `GET /api/v1/dashboard/cashflow-series` — **Actualizado Fase 30 (B1/F3)**: ahora devuelve
  `CashflowSeries` (`{ buckets, total_income, total_expense, net }`) en vez de una lista
  directa de items. Los totales se calculan en el backend (misma suma que los buckets) para
  que el frontend no sume en cliente (Q6). Parámetros: `start_date`, `end_date`, `period`,
  `currency` (opcional, default `preferred_currency`), `account_id` (opcional). Un rango sin
  transacciones responde `buckets: []` y totales en `"0.00"`. El gráfico de barras consume
  `data.buckets`; los KPIs y la dona usan `data.total_income`, `data.total_expense`,
  `data.net` directamente. **Fase 42:** cada bucket gana `net: string` (`income - expense`,
  calculado en el backend; aditivo) para el panel de detalle de una barra. **Fase 49:** la raíz
  gana `savings_rate: number | null` (porcentaje de `total_income` que no se gastó, a un decimal;
  `null` sin ingresos, puede ser negativo), que se muestra bajo "Balance Neto". **Fase 61:** acepta
  `exclude_category_id` repetible (las categorías ocultas en la dona): quita sus gastos e ingresos de los
  buckets y de todos los totales. Con axios exige `paramsSerializer: { indexes: null }`.
- `GET /api/v1/dashboard/category-monthly-average` — **Nuevo Fase 42 (D42-1)**: promedio mensual de
  una categoría en los hasta 6 meses calendario completos anteriores al mes de `period_start`.
  Parámetros: `category_id` (requerido; `404` si no es del usuario ni del sistema), `period_start`
  (`YYYY-MM-DD` en la zona del usuario; `422` si es inválido), `type` (`income|expense`, default
  `expense`), `neto` (bool), `currency` (opcional) y `account_id` (opcional, `404` si es ajena), con la
  misma semántica que `category-distribution`. Respuesta `{ category_id: number, average: string | null,
months: number }`: `average` es `null` (y `months` 0) cuando no hay movimientos antes del mes visto —
  mostrar «—», no 0; `months` es el divisor usado (1 a 6, o 0). Se pide bajo demanda al abrir el panel.
- `GET /api/v1/dashboard/category-distribution` — mismo parámetro opcional `currency` que
  cashflow-series; soporta además `neto=true` para calcular gasto neto por categoría. Desde
  Fase 17 §17.1.3 acepta `account_id: int` (Decisión 17.1.3) para restringir el desglose a
  las transacciones de una sola cuenta — el frontend de `accounts/[id]` pasa `account_id` y
  `currency` **ambos explícitos** (son ortogonales: la moneda de una cuenta no tiene por qué
  coincidir con la preferida global). `404` si la cuenta no existe o no es del usuario.
  `/analytics` (corrección UX post-Fase 19) usa el mismo patrón para su selector de cuenta,
  pasando `account_id` + `currency=account.currency` a ambos endpoints (`cashflow-series` y
  `category-distribution`) — si solo se pasara `account_id` sin la moneda de esa cuenta, el
  backend cae a `preferred_currency` y una cuenta en otra moneda muestra $0 en todo.
  Desde Fase 24 §24.4 cada fila de la respuesta incluye `category_icon: string | null` — el
  ícono real de la categoría (misma fuente que `BudgetProgress.category_icon`), `null` si la
  categoría no tiene uno asignado (el caso común de las creadas por el usuario vía
  `POST /categories/`).
  Desde Fase 45 cada fila incluye `rest_total`: la suma de `total` de las filas que le siguen (`0` en la
  última). Una lista recortada en N filas lee el de la fila N para mostrar "otras categorías".

**Navegación por mes del dashboard (Fase 29):**

- `summary` y `budgets-progress` aceptan `year` y `month` **ambos o ninguno**. Sin ninguno, el
  backend responde por el **mes actual en la zona del usuario** y los valores de los campos que ya existían son los
  de siempre (solo se agregan los nuevos), así que el dashboard de siempre no se rompe.
- El frontend **solo manda `year`/`month` en meses ya cerrados**. En el mes actual la petición
  va sin params (y el mes no se escribe en la URL): el backend valida "no se puede consultar un
  mes futuro" con **su** reloj, así que mandar el mes actual calculado con el reloj del
  navegador daría un `422` espurio en el cambio de mes.
- El período es en la **zona horaria del usuario** (`User.timezone`, Fase 34), resuelto por el
  backend: un mes va de las 00:00 locales del día 1 a las 00:00 locales del día 1 siguiente
  (exclusivo). En el mes en curso el techo es "ahora", de modo que una transacción con fecha
  futura del mismo mes no cuenta como gasto del mes en `summary`. Los rangos que arma el front
  son **días `YYYY-MM-DD`** (el backend los interpreta en la zona del usuario): el front no
  calcula instantes de límite; extrae año/mes/día con `Intl` en la zona del usuario.
- Un `?month=` inválido o futuro no debe romper la vista: el front lo valida antes de pedirlo
  (`parseMonthParam`) y cae al mes actual. Si aun así llega un `422`, **hay dos formas** y no
  son intercambiables: `detail` como **string** — "Se deben enviar `year` y `month`, o
  ninguno.", "`month` debe ser un número entre 1 y 12.", "`year` debe ser un año entre 1 y
  9999.", "No se puede consultar un mes futuro." — y `detail` como **lista** de errores por
  campo, que es la validación de FastAPI (`?year=abc`).
- `first_transaction_month` es el límite inferior de la navegación; con `null` (usuario sin
  transacciones) no hay hacia dónde ir.
- Cambio de contrato del frontend (Fase 29): la query key
  `queryKeys.dashboard.recentTransactions` **ya no existe** (se eliminó la factory y sus tres
  invalidaciones). "Últimas 5 del mes" ahora sale de `GET /api/v1/transactions/` con
  `limit: 5` más `start_date`/`end_date` del mes pedido — mismo endpoint del feed, con lo que
  la lista sigue el mes elegido y hereda la invalidación por `transactions.all()` que ya
  cubría crear/editar/borrar (antes esa lista no se refrescaba al editar o borrar). El monto
  de cada fila se formatea con `tx.currency`, no con la moneda preferida global.
- `balances` no cambia con el mes y el dashboard ni lo consume (la vista de saldos vive en
  `/accounts` vía `GET /accounts/summary`): sigue siendo el saldo **actual** de las cuentas,
  idéntico al de cualquier mes consultado (ver "Contratos de datos > Dashboard").

### Sobres (Fase 35)

Un sobre reserva dinero de una cuenta **sin moverlo**: aportar o retirar no crea transacción ni cambia el saldo de la cuenta. Todo cálculo (progreso, aporte sugerido, ritmo, runway, meta del fondo de emergencia) llega ya hecho; el frontend solo lo presenta. Detalle completo en `backend/docs/API_REFERENCE.md` ("Sobres").

- `GET /api/v1/funds/?include_archived=false` — `Fund[]`.
- `POST /api/v1/funds/` — body `{ name, kind, account_id, target_amount | target_months, target_date?, monthly_contribution? }` (`target_amount` XOR `target_months`; `target_months` solo para `kind: 'emergency'`; `target_date` es un día `YYYY-MM-DD`, **obligatoria para `annual_expense`** → `422` si falta). `monthly_contribution` (Fase 47) y `target_date` juntos son `422`. La moneda se hereda de la cuenta.
- `GET /api/v1/funds/split-proposal?transaction_id=` (Fase 47) — `SplitProposal` = `{ transaction_id, currency, income, items: { fund_id, name, kind, suggested, amount }[] }`. `items: []` = no hay nada que proponer: el diálogo no se abre.
- `POST /api/v1/funds/split` (Fase 47) — body `{ transaction_id, items: { fund_id, amount }[] }`, header `Idempotency-Key` (una por diálogo) → `204` sin body. Todos los aportes o ninguno; repetir la clave no aporta dos veces. `422` si la suma supera el ingreso o un sobre es de otra cuenta; `409` si uno está archivado.
- `GET /api/v1/funds/{id}` — `FundDetail` (= `Fund` + `entries`, los 50 movimientos más recientes).
- `PUT /api/v1/funds/{id}` — parcial: `name`, `account_id` (misma moneda), `target_amount`/`target_months`, `target_date` (`null` la quita; `422` en un `annual_expense`), `monthly_contribution` (`null` lo quita).
- `POST /api/v1/funds/{id}/contributions` y `/withdrawals` — body `{ amount, note? }` (`amount` positivo; el signo lo pone el endpoint), header opcional `Idempotency-Key`: repetir la clave con los mismos datos devuelve el movimiento original y con otros da `409` (Fase 53). `422` si el retiro excede el saldo; `409` si el sobre está archivado.
- `POST /api/v1/funds/{id}/archive` (`409` con saldo distinto de 0) y `/unarchive` (`422` si es de emergencia y la cuenta ya es `credit`).
- `DELETE /api/v1/funds/{id}` → `204` sin body: borra el sobre y su historial en cualquier estado o saldo (el saldo vuelve al disponible; las cuentas no cambian). Al borrar, invalida `funds`, `dashboardSummary`, los movimientos y el flujo de caja (no toca el detalle, la página navega a `/funds`).
- `GET /api/v1/dashboard/summary` suma `accounts_total`, `committed` y `free_to_spend` (ver "Contratos de datos > Dashboard").

### CDT (Fase 38)

Sin cuenta vinculada no mueve saldos (Fase 38); desde la Fase 39 puede vincularse a cuentas vía transferencias (ver "Transferencias"). Fechas = días `YYYY-MM-DD`. El backend calcula todo (interés causado, valor al vencimiento, días, alerta, totales); el frontend no recalcula. Detalle en `backend/docs/API_REFERENCE.md` ("CDT").

- `GET /api/v1/cdts/?status=active|redeemed` → `{ items: Cdt[], totals: CdtTotals[] }` (`totals` por moneda, solo vigentes: `currency`, `principal`, `accrued_interest`, `current_value`, `maturity_value`).
- `POST /api/v1/cdts/` — body `{ name, currency?, principal, rate_ea, opened_on, maturity_on, source_account_id? }` (`rate_ea` en % E.A., `11.5` = 11,5 %; `source_account_id` = cuenta de la misma moneda de la que sale el capital, crea una transferencia).
- `PUT /api/v1/cdts/{id}` — parcial; solo vigentes (`409` si está redimido).
- `POST /api/v1/cdts/{id}/redeem` — body opcional `{ redeemed_on?, final_amount?, account_id? }`; `409` si ya está redimido; `422` si la fecha (o hoy) es anterior a `maturity_on` (solo se redime desde el vencimiento; la UI deshabilita "Redimir" hasta entonces). Con `account_id` (misma moneda) el dinero entra por una transferencia y, si `final_amount > principal`, la diferencia es un ingreso "Rendimientos"; `final_amount < principal` con cuenta → `422`. Sin `account_id` no crea nada.
- `PUT` también acepta `source_account_id` (no `null`).
- `GET /api/v1/cdts/{id}/undo-redeem` (Fase 54) — `CdtUndoPreview`: `{ account_id, account_name, currency, amount, balance_after, unlinked_interest }`, sin cambiar nada. `409` si no está redimido.
- `POST /api/v1/cdts/{id}/undo-redeem` (Fase 54) — `Cdt` vigente otra vez; revierte capital e ingreso. `409` si no está redimido.
- `DELETE /api/v1/cdts/{id}` → `204`; `409` si es un CDT redimido con transferencias vinculadas (el backend envía el copy, el frontend lo muestra en un toast).
- Invalidaciones: toda mutación invalida `cdts` y lo mismo que una transferencia (cuentas, movimientos, dashboard, sobres, presupuestos/analítica).
- `GET /api/v1/dashboard/summary` suma `cdt_total` y `net_worth` (`BalanceByCurrency[]`, foto de hoy): patrimonio = cuentas + CDT vigentes; **no** cambian `free_to_spend`/`committed`.

`Cdt`: `id`, `name`, `currency`, `principal`, `rate_ea`, `opened_on`, `maturity_on`, `status` (`'active' | 'redeemed'`), `redeemed_on`, `final_amount`, `realized_interest`, `term_days`, `elapsed_days`, `accrued_interest`, `current_value`, `maturity_interest`, `maturity_value`, `days_to_maturity` (`null` si redimido; negativo si venció), `alert` (`'ok' | 'due_soon' | 'matured'`), `created_at`, `source_account_id`, `source_transfer_id`, `redeem_account_id`, `redeem_transfer_id` (Fase 39, nullable). `income_transaction_id` (Fase 54): su ingreso "Rendimientos".

### Transferencias y movimientos (Fase 39)

Una transferencia mueve dinero entre dos cuentas propias y **no es flujo** (ni gasto ni ingreso). El backend calcula `amount_in`/tasa implícita y los avisos; el frontend no recalcula nada. Detalle en `backend/docs/API_REFERENCE.md`.

- `POST /api/v1/transfers/` / `PUT /api/v1/transfers/{id}` — body `{ from_account_id, to_account_id, amount_out, amount_in? | exchange_rate?, date?, description? }`. Monedas distintas: exactamente uno de `amount_in` | `exchange_rate` (COP por 1 unidad extranjera, solo pares con COP; sin COP exige `amount_in`). Misma moneda: sin `exchange_rate`. `POST` admite `Idempotency-Key`: repetirla con el mismo body devuelve la original, con otro da `409` (Fase 58).
- Respuesta `Transfer`: `id`, `from_account_id`, `to_account_id`, `cdt_id`, `cdt_name`, `amount_out`, `currency_out`, `amount_in`, `currency_in`, `exchange_rate` (tasa implícita o `null`), `date`, `description`, `warnings[]` (solo POST/PUT: `{ code: 'BELOW_COMMITTED', account_id, currency, committed, balance_after }`).
- `DELETE /api/v1/transfers/{id}` → `204`. Las transferencias con `cdt_id` no se editan ni borran (`409`): se administran desde el CDT. `/transfers` no acepta `cdt_id`.
- `GET /api/v1/movements/` — feed mixto paginado `{ items, total, page, page_size }`; cada item trae `kind: 'transaction' | 'transfer'` (los ids se repiten entre tipos: key `kind-id`). Query: `skip`, `limit`, `start_date`, `end_date`, `account_id`, `include_transfers` (default `true`), `category_id` (repetible, sin corchetes: `useMovements` fija `paramsSerializer`), `type`, `search` (los tres últimos excluyen transferencias). `/transactions` lista desde aquí; los KPI siguen en los endpoints de siempre.

### Recurrentes (Fase 37)

Una regla propone una transacción cuando vence una ocurrencia; el dueño la confirma o la salta. Fechas = días `YYYY-MM-DD` en la zona del usuario. El backend calcula todo (próxima fecha, pendientes, calendario, costo mensualizado, sugerencias). Detalle en `backend/docs/API_REFERENCE.md` ("Recurrentes").

- `GET /api/v1/recurring/` — `RecurringRule[]` (activas y pausadas).
- `POST /api/v1/recurring/` — body `{ name, type, amount, account_id, category_id, frequency, start_date, fund_id?, source_name? }` (`source_name`: nombre de la sugerencia aceptada, Fase 59; `fund_id`: sobre con el que se paga, Fase 46; solo gastos y de la misma cuenta). `404` cuenta/categoría ajena; `422` monto, `start_date` fuera de rango o tope de 100 reglas.
- `PUT /api/v1/recurring/{id}` — parcial: `name`, `amount`, `account_id`, `category_id`, `status` (`active`/`paused`), `fund_id` (`null` lo quita; mover de cuenta exige cambiarlo o quitarlo, `422`). Enviar `frequency`, `start_date` o `type` es `422`.
- `DELETE /api/v1/recurring/{id}` → `204`.
- `GET /api/v1/recurring/pending` — `PendingOccurrence[]`; solo la ocurrencia con `is_next` es accionable.
- `POST /api/v1/recurring/{id}/confirm` — body `{ occurrence_date, amount? }` → `Transaction` (enlazada al sobre de la regla si está activo y tiene saldo). `409` si no es la próxima, no venció o la regla está pausada; `404` regla/cuenta/categoría.
- `POST /api/v1/recurring/{id}/skip` — body `{ occurrence_date }` → `RecurringRule`. Mismos `409`.
- `GET /api/v1/recurring/match/{transactionId}` — `PaymentMatch | null`: la regla que ese movimiento parece pagar (Fase 52).
- `GET /api/v1/recurring/{id}/payment-candidates` — `PaymentCandidates`; `items` trae primero los `is_match`. `409` si la regla no vence este mes o está pausada.
- `POST /api/v1/recurring/{id}/link` — body `{ occurrence_date, transaction_id }` → `RecurringRule`. No mueve dinero. `409` ocurrencia ya resuelta o movimiento ya enlazado; `422` tipo o moneda distintos.
- `GET /api/v1/recurring/calendar` — `{ months: [{ month, items, totals }], monthly_commitment: [{ currency, amount }] }` (12 meses).
- `GET /api/v1/recurring/suggestions` — `RecurringSuggestion[]`; no hay endpoint de "aceptar": el formulario prellena `POST /recurring/` con `frequency: 'yearly'` y manda `source_name`, para que no vuelva aunque se cambie el nombre.

`RecurringRule`: `id`, `name`, `type`, `amount`, `currency` (`null` si la cuenta se borró), `account_id`, `category_id`, `frequency` (`'weekly' | 'monthly' | 'yearly'`), `start_date`, `next_date`, `status`, `monthly_equivalent`, `is_annual`, `is_due`, `can_link`, `resume_discards` (vencidas que se descartan al reanudar; si es mayor que 0 se pide confirmación, Fase 59), `account_missing`, `category_missing`, `created_at`. Tipos en `types/api.ts` (y generados en `types/generated/api.ts`).

### Notificaciones (Fase 13 §13.5)

Los avisos los escribe el motor de alertas del backend (transacciones de gasto que cruzan
el 80/100 % de un presupuesto); estos endpoints solo leen/escriben el estado de la bandeja.
Todos requieren `Bearer` y devuelven los timestamps en ISO 8601.

- `GET /api/v1/notifications/?skip=0&limit=50` — bandeja del usuario, más recientes primero,
  paginada con el mismo shape que transacciones. Los consumidores usan `limit=50` (la lista
  completa de la bandeja) — sin paginación "load more": el popover muestra las primeras 50.
  Devuelve `PaginatedResponse<AppNotification>`.

**Validación de paginación (QA-025):**

- `skip` (default: 0, validado `ge=0`)
- `limit` (default: 50, validado `ge=1, le=1000`; `limit=0` o negativo → `422`; `limit>1000` → `422`)
- `GET /api/v1/notifications/unread-count` — `{ "count": number }` para el badge de la
  campana. Es la única query con `refetchInterval` corto (60 s, Decisión 13.5.4): un
  `COUNT(*)` barato en el backend; el badge no dispara la query de lista completa.
- `PATCH /api/v1/notifications/{notification_id}/read` — marca como leída
  (`read_at = now()`). Idempotente. `404` si no existe o no es del usuario.
- `PATCH /api/v1/notifications/read-all` — marca todas las no leídas y devuelve
  `{ "count": 0 }` (idempotente).
- `DELETE /api/v1/notifications/read` (§13.7) — elimina las notificaciones ya leídas del
  usuario; las no leídas nunca se tocan. Consumido por el botón "Eliminar leídas" del
  popover, deshabilitado cuando no hay ninguna leída en la lista cargada.
- `DELETE /api/v1/notifications/{notification_id}` (§13.7) — elimina una notificación
  puntual. `404` si no existe o no es del usuario. Consumido por el ícono `X` de cada fila.

### Push web (Fase 13 §13.2)

Suscripción del navegador al canal de avisos. Los consumidores son `PushOptIn.tsx` (alta),
`PushSubscriptionSync.tsx` (Fase 44: la vuelve a registrar en cada carga, porque el backend borra las
que el push service da por caducadas) y el service worker (recepción). Los dos primeros usan
`lib/pushSubscription.ts`.

- `GET /api/v1/push/vapid-public-key` — **público** (sin auth; el SW lo consulta antes de
  tener tokens). Devuelve `{ "public_key": string }` en base64url. `503` si el backend no
  tiene `VAPID_PUBLIC_KEY` configurado — el frontend lo trata como fallo silencioso del
  opt-in, no como error de la app.
- `POST /api/v1/push/subscribe` — auth. Body `{ endpoint: string, keys: { p256dh: string,
auth: string } }` — el shape exacto de `subscription.toJSON()`. Upsert por `endpoint`:
  repetir el mismo POST actualiza la fila en vez de duplicar. Devuelve la suscripción con
  `id`, `endpoint`, `created_at`.
- `DELETE /api/v1/push/subscribe` — auth. Body `{ endpoint: string }` (el frontend no
  guarda el `id` persistido; solo tiene el objeto del navegador). `404` si la suscripción
  no existe o no es del usuario. El frontend no lo consume todavía: el backend limpia las
  suscripciones caducadas solo al fallar el envío (404/410 Gone), sin acción del cliente.

### API keys (Fase 16 §16.1)

Claves personales revocables para automatizaciones que no pueden hacer el flujo OAuth2
password + refresh (Shortcuts de iOS/Android, scripts). Se autentican con el mismo header
`Authorization: Bearer <token>` usando el prefijo `oikos_pat_`. El frontend web no las usa
para autenticarse (sigue con JWT) — solo las gestiona desde `/settings`.

- `GET /api/v1/api-keys/` — lista las keys del usuario (incluidas las revocadas, con
  `revoked_at` seteado, para auditoría). Devuelve `ApiKeyResponse[]`: `id`, `name`,
  `key_prefix` (primeros 12 caracteres — no es secreto, solo distingue keys en la lista),
  `last_used_at` (`string | null`), `revoked_at` (`string | null`), `created_at`.
  **Nunca expone la key completa.**
- `POST /api/v1/api-keys/` — body `{ name }` (`string`, 1–100 chars). Devuelve
  `ApiKeyCreateResponse` con la key **en texto plano** (`key`) — aparece una sola vez en la
  respuesta; el frontend la muestra con un botón "Copiar" y advierte que no se volverá a
  mostrar (los `last_used_at`/`revoked_at` no viajan en esta respuesta). Puede devolver `429`
  (más de 5 intentos por minuto) o `400` (ya hay 20 keys activas, el máximo) — ambos casos ya
  caen en el `onError` genérico del formulario (`getApiError`), sin manejo especial (agregado
  en la revisión de seguridad post-16.1, ver `docs/archive/TODO_resueltos.md`).
- `DELETE /api/v1/api-keys/{api_key_id}` — revoca (marca `revoked_at`, no borra la fila).
  Efectiva en el siguiente request con esa key (401). `404` si no existe o ya fue revocada.
  El frontend pide confirmación (`ConfirmDialog` con etiqueta "Revocar") y no permite revocar
  dos veces (filas revocadas muestran tag "Revocada").

Reglas de consumo:

- La key en texto plano SOLO se recibe en la respuesta del POST — no persistirla; el usuario
  es quien decide dónde guardarla.
- Los timestamps llegan en ISO 8601; el frontend muestra `last_used_at` como tiempo relativo
  ("Nunca" si es `null`).
- Mutaciones (crear/revocar) invalidan la query `['apiKeys']`.

## Contratos de datos importantes

### Usuario autenticado

`GET /api/v1/users/me` devuelve al menos:

- `id`
- `email`
- `full_name`
- `preferred_currency` (default `"COP"`)
- `preferred_locale` (default `"es-CO"`)
- `preferred_theme` (default `"dark"`)
- `timezone` (`string`, Fase 34 §B3, default `"America/Bogota"`) — zona IANA del usuario; única fuente de día/semana/mes del backend. Se lee de `GET /users/me` (`useCurrentUser`).
- `monthly_income` (`number | null`) — dato financiero del perfil, editable vía `PATCH /api/v1/users/me`. Desde Fase 31 (Decisión B9, Q14) es puramente una **referencia visual**: ya no alimenta `monthly_flow_balance` de `/dashboard/summary` ni ningún otro cálculo del backend — el dashboard lo muestra junto a los ingresos reales del mes ("· esperado $X"), sin restarlo de nada.
- `has_transaction_history` (`boolean`, Fase 19 §19.1) — `true` si el usuario tiene 2+ transacciones. El login (`login/page.tsx`) lo lee para condicionar el redirect: `/dashboard` si es `true`, `/capture` si no (resuelve la Decisión 10.1.4 de Fase 10). Solo se calcula en `GET /users/me`; en `PATCH /me` llega como `false` fijo sin consultar — ningún call site de ese endpoint lee el campo (Decisión 19.1.3).
- `has_password` (`boolean`, Fase 22 §22.4, Decisión D4) — `true` si la cuenta tiene contraseña, `false` = cuenta creada solo con Google. Se computa en los tres endpoints de `UserResponse` via `model_validator` del schema (no hay que asignarlo por handler). El modal de "Eliminar mi cuenta" en `/settings` lo usa para no pedir contraseña a una cuenta Google-only (`requiresPassword = currentUser?.has_password !== false`).

### Preferencias de usuario

`GET /api/v1/users/me/preferences` devuelve:

- `preferred_currency`: string
- `preferred_locale`: string
- `preferred_theme`: string
- `weekly_summary_enabled`: boolean (Fase 14 §14.6.1; opt-out, default `true`)
- `show_other_currencies`: boolean (Fase 46; default `false`): si el dashboard muestra otras monedas
- `timezone`: string (Fase 34 §B4, default `"America/Bogota"`)

`PATCH /api/v1/users/me/preferences` acepta campos opcionales: `preferred_currency`, `preferred_locale`, `preferred_theme`, `weekly_summary_enabled`, `show_other_currencies`, `timezone` (nombre IANA válido; inexistente → `422` con `detail` string; cambiarla no modifica ningún movimiento guardado, solo reagrupa períodos — al guardar hay que invalidar todas las queries que dependen de fechas).

Además acepta `apply_to_default_account?: boolean` (Fase 22 §22.1, Decisión A5) — instrucción
por-request, no se persiste: cuando es `true` junto con `preferred_currency`, el backend
cascadea la moneda a la cuenta por defecto (si sigue virgen: nombre `"Cuenta principal"`,
balance 0, sin transacciones) en la misma transacción. Solo lo envía el paso de moneda del
onboarding (`OnboardingCurrencyStep.tsx`); el selector de Settings **no** lo manda y por eso
el `useUserPreferences` invalida `accounts.all()` solo cuando viene `apply_to_default_account`
(la cuenta pudo haber cambiado de moneda server-side).

El frontend escribe estas preferencias desde tres lugares: `ThemeToggle.tsx` (tema, con
aplicación inmediata en cliente + persistencia), la página de Ajustes
(`/settings`, Fase 14 §14.6.2 — resumen semanal + moneda principal Fase 21) y el paso de
moneda del onboarding (`OnboardingCurrencyStep.tsx`, Fase 22). Todos pasan por la
mutación compartida de `useUserPreferences` (`updatePreferences`), que invalida la query
`userPreferences` tras el `PATCH`.

### Cuenta

El frontend asume:

- `id`
- `name`
- `type`
- `balance`
- `currency`
- `user_id`
- `opening_balance` (Fase 16 §16.4) — saldo de apertura, inmutable tras la creación de la
  cuenta. En los tipos generados es `string` (serialización `Decimal`); el tipo manual
  `Account` en `types/api.ts` lo tipa como `number`.

Reglas:

- `balance` se muestra, pero no debe recalcularse en cliente.
- En edición no se envía `balance`.
- `currency` se hereda al crear transacciones asociadas.

### Categoría

El frontend asume:

- `id`
- `name`
- `type`
- `user_id`
- `icon` (`string | undefined`)
- `is_hidden` (`boolean`, Fase 18 §18.3) — computado por usuario en el backend; cada
  categoría de `GET /api/v1/categories/` (y de los handlers puntuales) la trae explícita.
  Solo filtra el selector de captura (`TransactionCaptureForm`); el filtro y la edición de
  `/transactions`, el selector de `/budgets` y la resolución por nombre (Fase 16 §16.2)
  siguen viendo todas las categorías.

Reglas:

- `user_id = null` significa categoría compartida del sistema.
- Las categorías base no se editan ni eliminan desde el frontend.
- El detalle de categoría debe funcionar tanto para categorías base como personalizadas.
- Ocultar/mostrar no es editar los campos de la categoría: el toggle (`POST`/`DELETE
/categories/{id}/hide`) está disponible para categorías de sistema y propias por igual.

### Transacción

El frontend asume:

- `id`
- `description`
- `amount`
- `type`
- `currency`
- `date`
- `account_id`
- `category_id`
- `payment_method` (opcional: `"cash" | "card" | "transfer" | null`)
- `fund_id` (`number | null`, Fase 36) — sobre con el que se pagó el gasto; `null` si no está enlazado
- `fund_applied_amount` (`string | null`, Fase 36) — lo que salió del sobre (≤ `amount`); `null` si no está enlazado
- `cdt_id` (`number | null`, Fase 54) — CDT del que es el rendimiento; borrarla o cambiar monto, cuenta, tipo o fecha es `409`

Reglas:

- `currency` se hereda de la cuenta al crear; no se envía en el payload.
- `fund_id` en el payload solo para gastos (Fase 36); una fila con `fund_id != null` se pinta con la insignia "Planeado".
- En edición, si no se reenvía `payment_method`, el backend conserva el valor actual.
- El feed principal debe ordenarse por fecha descendente desde el backend.
- Los detalles por cuenta y categoría reutilizan el mismo contrato.
- Al crear, editar o borrar una transacción, se deben invalidar las queries relacionadas.
- El feed usa paginación tipo "load more" con `skip`/`limit=50`; el frontend acumula páginas hasta que `total` coincida.
- La respuesta se tipa como `PaginatedResponse<Transaction>` en `types/api.ts`.

### Presupuesto

El frontend asume:

- `id`
- `category_id`
- `amount_limit`
- `currency`
- `month`
- `year`
- `is_recurring`

Reglas:

- Con `is_recurring: true`, el backend genera la fila de cada período la primera vez que se consulta, solo para el mes actual o uno posterior. Un mes pasado devuelve los presupuestos que existían, así que una lista vacía es real (Fase 57).
- Editar el monto de una fila recurrente lo convierte en la plantilla de los meses futuros y lo cambia en los ya generados que conserven el monto anterior (Fase 57): tras guardar hay que invalidar todos los meses, no solo el visible.
- Cambiar la categoría, la moneda o el mes de una fila recurrente no la hace reaparecer en su lugar de origen ese mes.
- `PUT` con `is_recurring: false` sobre una fila recurrente corta la serie (categoría + moneda) desde ese mes: las filas posteriores ya generadas pasan a no recurrentes conservando su monto, y los meses anteriores no cambian. Volver a marcarla reinicia la serie. Un mes anterior al inicio de la serie no genera filas.

En el dashboard, el progreso de presupuesto llega ya calculado desde el backend, para el período consultado.

### Dashboard

El frontend asume:

- `balances` (`BalanceByCurrency[]`) — saldos por moneda de **todas** las cuentas. Desde Fase 11 §11.3 el dashboard ya no renderiza este array como card "Balance Total": esa vista vive en `/accounts` vía `GET /accounts/summary`. **No depende del mes consultado** (Fase 29): sigue siendo el saldo actual de las cuentas, no un saldo histórico del mes que se está mirando.
- `monthly_income_by_currency` / `monthly_expense_by_currency` (`BalanceByCurrency[]`) — del mes consultado, sobre **todas** las cuentas. `highlighted` no filtra ningún campo del resumen.
- `savings_rate` (`number | null`, Fase 47) — porcentaje del ingreso real del mes que no se gastó, a un decimal, en la moneda preferida. `null` sin ingresos; puede ser negativo.
- `monthly_flow_balance` (`number`, Fase 11 §11.3; Fase 29; reescrito Fase 31 — Decisión B9,
  Q9) — en la moneda preferida, calculado por el backend: **siempre** ingresos reales
  registrados menos gastos reales del período consultado, igual en el mes en curso que en uno
  cerrado. **Nunca `null`** (sin filas, `0.00`), y puede ser negativo (a principio de mes,
  antes de cobrar — es un dato, no un error, ver la referencia "esperado" más abajo).
  Limitación conocida, aceptada a propósito: el gasto en monedas distintas a la preferida no
  resta (misma limitación de una-sola-moneda que cashflow-series/category-distribution).
- `monthly_flow_basis` (`'actual'`, Fase 29; **obsoleto desde Fase 31**) — antes de Fase 31
  tenía dos bases (`'declared' | 'actual'`) y el rótulo de la tarjeta salía de acá; ya no hace
  falta (el rótulo es siempre "Balance de \<mes\>"), pero el campo se conserva sin default —
  un cliente que lo siga leyendo ve siempre `'actual'`, nunca un campo ausente.
- `first_transaction_month` (`string | null`, Fase 29) — mes `"YYYY-MM"` (en la zona del usuario, Fase 34) de la transacción más antigua del usuario, sobre todas las cuentas. Es el límite inferior del `◀`; `null` = usuario sin transacciones, la navegación no tiene hacia dónde ir.
- `expense_currencies` (`string[]`, Fase 29) — monedas con gasto en el mes consultado, sobre **todas** las cuentas, con la preferida primero. Alimenta los chips de moneda de "Gastos por categoría". La moneda preferida solo aparece si tiene gasto en el mes, y el frontend la suma igual a las opciones para que el chip nunca quede sin nada que mostrar.

- `planned_expense` (`BalanceByCurrency[]`, Fase 36) — de `monthly_expense_by_currency`, lo **planeado** (gastos pagados con un sobre; monto total de la transacción), mismo universo de cuentas. **Desglose, no resta nada**: el gasto, el balance de flujo, los presupuestos y Analítica cuentan el total. Una moneda sin planeado no aparece. `GET /dashboard/cashflow-series` trae su par, `planned_expense: string` (parte de `total_expense`), para el KPI de Analítica.
- `accounts_total`, `committed`, `free_to_spend` (`BalanceByCurrency[]`, Fase 35) — **disponible real**: saldo de **todas** las cuentas, lo apartado en sobres activos y la diferencia, con la misma lista de monedas y la preferida primero. Foto de **hoy** (no depende del mes consultado). `free_to_spend` **puede ser negativo** (estás usando dinero apartado): la UI lo explica, no bloquea nada. El flujo mensual sigue siendo la cifra principal; esto es una cifra secundaria.
- `pending_recurring`, `free_this_month` (`BalanceByCurrency[]`, Fase 46) — **libre este mes**: gastos recurrentes sin resolver hasta fin de mes (menos lo que cubre su sobre) y `free_to_spend − pending_recurring`. Mismas monedas y orden que `free_to_spend`; foto de **hoy**; puede ser negativo.

Para el progreso de presupuestos, el backend devuelve valores listos para pintar:

- `category_id`
- `category_name`
- `amount_limit`
- `spent`
- `remaining` (Fase 45) — `amount_limit - spent`, calculado por el backend; negativo si el gasto pasó del límite.
- `percentage`
- `currency` (Fase 11 §11.1) — moneda real del presupuesto; `spent` y `amount_limit` viven en esta moneda. `BudgetRing` la usa para formatear en vez de la moneda preferida global.

`spent` es el gasto del **período consultado** (Fase 29), no siempre el del mes actual, y suma transacciones de **todas** las cuentas del usuario en esa moneda (no solo las destacadas) — mismo criterio que el motor de alertas del backend, que no puede divergir del que muestra la vista.

Los endpoints de series (`cashflow-series`, `category-distribution`) devuelven una sola serie filtrada a una moneda (`currency` explícito o `preferred_currency` por defecto) — nunca suman monedas distintas en un mismo punto.

### Sobre (Fase 35)

`Fund`: `id`, `name`, `kind` (`'annual_expense' | 'emergency' | 'goal'`), `status` (`'active' | 'archived'`), `account_id`, `currency`, `balance`, `target_amount` (meta efectiva; `null` en un fondo de emergencia sin historial de gasto), `target_months`, `target_date` (`YYYY-MM-DD` | `null`), `monthly_contribution` (Fase 47: aporte mensual fijo | `null`), `progress_pct` (0-100 | `null`), `remaining`, `months_remaining`, `required_contribution` (monto sugerido para aportar este mes | `null`), `next_month_contribution` (cuota sugerida del mes siguiente | `null`; la UI la muestra como "Cuota de {mes} cumplida ✓" cuando `remaining > 0` y `required_contribution` es `null`), `pace` (`'completed' | 'on_track' | 'behind' | null`; `null` = sin fecha o sin meta), `monthly_expense_avg` y `runway_months` (solo emergencia), `backing_shortfall` (`> 0` = "sobre sin respaldo"), `linked_expenses_count` y `linked_expenses_total` (Fase 36: gastos vivos pagados con el sobre y su monto total; alimentan el aviso del diálogo de borrar), `is_paid` (Fase 56: activo, en 0 y con gastos por al menos el 80 % de la meta en el ciclo actual; la UI muestra "Pagado" y oculta su ritmo y su aporte), `created_at`. `FundDetail` suma `linked_expenses`: `{ transaction_id, amount, applied_amount, date, description, category_name }[]` (los 50 más recientes). `FundEntry`: `id`, `fund_id`, `amount` (con signo), `type` (`'contribution' | 'withdrawal' | 'adjustment'`), `occurred_at`, `period` (`YYYY-MM`), `note`, `transaction_id` (Fase 36: el gasto al que corresponde un retiro/ajuste enlazado; `null` si es manual, o si es el ajuste que saca de un sobre archivado lo que devolvió un gasto).

Borrar un sobre con gastos enlazados se permite (Fase 36): las transacciones quedan intactas como gasto normal y solo pierden la marca de planeado; archivar conserva el historial.

### Notificación

`GET /api/v1/notifications/` devuelve `PaginatedResponse<AppNotification>`; cada ítem:

- `id` — int
- `type` — string (`budget_threshold_80` | `budget_threshold_100` | `weekly_summary` desde Fase 14)
- `title` — string (título del aviso, listo para pintar)
- `body` — string (cuerpo, listo para pintar)
- `budget_id` — `number | null`; si no es `null`, el frontend enlaza el título a `/budgets`
- `period_key` — `string | null` (Fase 14: semana ISO, p. ej. `"2026-W37"`, que originó un
  `weekly_summary`; `null` para las alertas de presupuesto de Fase 13)
- `read_at` — `string | null` (ISO 8601; `null` = no leída)
- `created_at` — string (ISO 8601, usada para el tiempo relativo del popover)

El popover diferencia el ícono de cada fila según `type` (Decisión 14.5.1): calendario
para `weekly_summary`, alerta para `budget_threshold_*`. Las notificaciones con
`budget_id != null` enlazan a `/budgets`; las de `weekly_summary` no enlazan.

Reglas:

- La lista nunca se deriva ni se agrega en cliente: el backend escribe y entrega los avisos.
- "Marcar como leída" no se optimiza localmente: se hace `PATCH` y la invalidación recarga
  lista + badge (el `unread_count` se recalcula del server, nunca restando en el cliente).

## Errores esperados

- `400`: validación de negocio fallida o dato inválido. Ej: cuenta con transacciones, budget duplicado, categoría protegida.
- `401`: token ausente o inválido.
- `403`: acción no permitida (ej: editar/eliminar categoría base del sistema).
- `404`: recurso inexistente o fuera de alcance del usuario.
- `422`: validación de entrada, en dos formas que el cliente debe distinguir (Fase 31, D1) — de
  esquema Pydantic (`detail` como **lista**: `?year=abc` en `dashboard/summary`/`budgets-progress`,
  o un monto con más de 12 dígitos enteros/2 decimales en `POST`/`PUT /transactions`,
  `POST /accounts`, `PATCH /users/me`, `POST`/`PUT /budgets` — Decisión B3) o de dominio
  (`detail` como **string**: un período de dashboard inválido, o un saldo que desbordaría
  `Numeric(14,2)` en `POST`/`PUT`/`DELETE /transactions` — Decisión B4); ver "Navegación por mes
  del dashboard" para los mensajes de período. El frontend muestra cualquiera de las dos formas
  como texto con `getApiError` (F1).
- `429`: rate limiting excedido (`/api/v1/auth/login`, `POST /api/v1/users/`, `/api/v1/auth/password-reset/request`, `/api/v1/auth/resend-verification`, `/api/v1/auth/google`, todos 5 req/min).

## Reglas de consumo

- No enviar `user_id` desde el frontend.
- No enviar `balance` en edición de cuentas.
- No calcular balances ni agregados financieros en el cliente.
- No asumir que una categoría es editable si `user_id` es `null`.
- Usar `queryKey` explícitas y invalidación después de mutaciones.

## Relación con la documentación del backend

La documentación canónica del contrato vive en el backend. Este archivo existe para explicar cómo consumirlo desde la app Next.js sin duplicar lógica de negocio.
