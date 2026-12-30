# Referencia de API

## Convenciones generales

- Base path: `/api/v1`
- Autenticación: `Authorization: Bearer <token>` en rutas protegidas. Además del JWT del
  flujo OAuth2, se aceptan **API keys personales** con prefijo `oikos_pat_` en el mismo
  header (Fase 16 §16.1) — ver sección "API keys" abajo. Desde Fase 26 el token también
  puede viajar como cookie de sesión `httpOnly` (`access_token`), que `get_current_user`
  acepta como **fallback** cuando no viene header — ver "Cookies de sesión (Fase 26)" abajo.
  El header sigue siendo el camino primario y los clientes no-browser no cambian nada.
- Content type esperado: `application/json`, excepto login, que usa formulario OAuth2.
- Rate limiting: `/api/v1/auth/login`, `POST /api/v1/users/`, `/api/v1/auth/password-reset/request`,
  `/api/v1/auth/resend-verification`, `/api/v1/auth/google` y `POST /api/v1/api-keys/` (5 req/min por IP via `slowapi`), y `POST /api/v1/transactions/`
  (60 req/min — keyed por usuario cuando la autenticación es con API key, resuelto contra la
  DB para que todas las keys de un mismo usuario compartan un balde; por IP en el resto,
  Fase 16 §16.1, corregido en la revisión de seguridad post-16.1 — ver `docs/archive/TODO_resueltos.md`).
- CORS: orígenes permitidos vía `ALLOWED_ORIGINS` (env) + regex para IPs de Tailscale (100.x.x.x).
- Uvicorn escucha en `0.0.0.0` para soportar acceso remoto via Tailscale.
- Borrado lógico (Fase 8): los endpoints `DELETE` de cuentas/categorías/transacciones/presupuestos marcan
  `deleted_at` en lugar de borrar la fila. Los recursos "eliminados" dejan de aparecer en cualquier `GET`
  y no pueden verse ni editarse — el mecanismo es invisible para el cliente.
- Un `422` puede traer `detail` en dos formas distintas — el cliente debe distinguirlas
  (Fase 31, D1): **lista** de errores por campo (validación de esquema de Pydantic, p. ej.
  un monto con más de 12 dígitos enteros) o **string** (error de dominio, p. ej. un mes
  futuro o un saldo que desbordaría `Numeric(14,2)`).

## Autenticación

### Cookies de sesión (Fase 26)

`POST /auth/login`, `POST /auth/google` y `POST /auth/refresh` setean cuatro cookies en su
respuesta **además** del body `TokenResponse` (que no cambia, para no romper clientes
no-browser):

| Cookie | HttpOnly | Path | Max-Age |
|---|---|---|---|
| `access_token` | sí | `/` | 15 min (TTL del JWT) |
| `refresh_token` | sí | `/api/v1/auth` | 30 días (Path angosto, cubre `/refresh` y `/logout`, Decisión B2) |
| `csrf_token` | **no** | `/` | 30 días |
| `access_expires_at` | **no** | `/` | TTL del JWT menos 30 s (Fase 50) |

`access_expires_at` vale el vencimiento del access token en segundos epoch. No autentica nada:
el frontend renueva la sesión antes de pedir cuando ya no está presente.

Los cuatro llevan `SameSite=lax` y `Secure` según `COOKIE_SECURE` (env, default `true`; bajar a
`false` solo en entornos que sirven HTTP plano a propósito, ej. `docker-compose.dev.yml`).

- `get_current_user` acepta el cookie `access_token` como **fallback** cuando no viene el
  header `Authorization` (Decisión B4): el header es el camino primario y solo si está ausente
  se consulta el cookie. Clientes header-only (curl, API keys de Shortcuts) no pasan por CSRF.
- Toda mutación autenticada **por cookie** debe mandar el header `X-CSRF-Token` con el valor
  del cookie `csrf_token` (patrón double-submit, middleware en `app/core/csrf.py`, Decisión
  B5). Sin cookie de sesión (cliente header-only o request sin autenticar) no se exige;
  `GET`/`HEAD`/`OPTIONS` y las rutas `/auth/login`, `/auth/google` y `/auth/refresh` están
  exentas. Rechazo: `403 {"detail": "Token CSRF inválido o ausente."}`.
- `POST /auth/logout` y `DELETE /api/v1/users/me` limpian los cuatro cookies (`Max-Age=0`) en su
  propia respuesta (Decisiones B7/B8) — el frontend ya no puede borrar cookies `httpOnly` por JS.

### `POST /api/v1/auth/login`

Inicia sesión y devuelve un JWT + refresh token.

Entrada (form-urlencoded):

- `username`: email del usuario.
- `password`: contraseña en texto plano.

Salida:

- `access_token`: JWT firmado (expira en 15 min — bajado de 60 min en Fase 7, ver
  `docs/specs/fase_07_spec.md` §2.5; se apoya en el refresh token para sesiones largas).
- `refresh_token`: token opaco para renovar sesión (expira en 30 días).
- `token_type`: `bearer`.

Errores esperados:

- `403` si las credenciales son inválidas (`detail` es un string, `"Credenciales Inválidas"`).
- `403` si el email todavía no fue verificado, solo con `EMAIL_FLOWS_ENABLED=true` (Fase 51) — agregado 2026-09-12, reversa la decisión
  original de Fase 7 de no bloquear el login. Acá `detail` es un objeto, no un string:
  `{"code": "EMAIL_NOT_VERIFIED", "mensaje": "..."}`. El frontend distingue este caso de
  credenciales inválidas mirando `detail.code`, no el status code (ambos son 403).
- `429` si se exceden 5 intentos por minuto (rate limiting).

### `POST /api/v1/auth/google` (Fase 20 §20.3)

Login/registro con el ID token firmado de Google Identity Services. Google ya verificó la
identidad (firma + claim `email_verified`), así que la cuenta nace (o se vincula) con
`email_verified=true` de inmediato, sin pasar por el flujo de verificación por correo
(Decisión P4 del spec de Fase 20) — es la única vía de registro que funciona de punta a
punta incluso con `EMAIL_PROVIDER=console`.

- Si el correo del token **no existe**: crea un `User` nuevo (sin `password_hash` — cuenta
  solo-Google — con `google_id` seteado y `email_verified=true`) + cuenta por defecto
  "Cuenta principal" + pre-siembra de categorías ocultas, exactamente igual que el
  registro por contraseña (helper compartido `inicializar_datos_usuario_nuevo`).
- Si el correo **ya existe** como cuenta con contraseña: se **vincula** automáticamente
  (se setea `google_id` del token y `email_verified=true` si no lo estaba) en vez de crear
  una cuenta duplicada o rechazar el login (Decisión P3). El `password_hash` no se toca —
  la cuenta sigue pudiendo loguearse con su contraseña.

Entrada (JSON):

- `id_token`: el credencial (JWT firmado) que devuelve Google Identity Services al usuario.
- `timezone` (opcional, Fase 34 §B5): zona IANA detectada del navegador. Solo se aplica cuando
  este login **crea** el usuario; un usuario existente no la sobrescribe. Ausente o inválida →
  `America/Bogota`, sin error.

Salida — idéntica a `POST /api/v1/auth/login` (`TokenResponse`), para que el frontend
reutilice el mismo manejo de tokens sin bifurcar lógica:

- `access_token`: JWT firmado (expira en 15 min).
- `refresh_token`: token opaco (expira en 30 días).
- `token_type`: `bearer`.

Errores esperados:

- `503` si `GOOGLE_CLIENT_ID` no está configurado en el entorno — el backend arranca igual,
  pero el endpoint avisa con un mensaje claro en vez de un `500` sin explicación (la
  variable es opcional, como `FRONTEND_URL`, no obligatoria como `SECRET_KEY`).
- `401` si `verify_oauth2_token` rechaza el token (firma/audiencia/emisor inválidos):
  `"Token de Google inválido."`.
- `403` si el claim `email_verified` del token es `false` — no se confía en un correo que
  la propia Google reporta como no verificado, y no se crea ningún usuario.
- `429` si se exceden 5 peticiones por minuto (rate limiting).

> Cambio de esquema asociado (Fase 20 §20.3): `users.password_hash` pasó de `NOT NULL` a
> nullable (una cuenta creada solo por Google no tiene hash), y se agregó
> `users.google_id` (String, único, indexado, nullable — una cuenta con contraseña no lo
> tiene hasta que se vincula con Google). Como consecuencia, `POST /api/v1/auth/login` con
> la contraseña correcta contra una cuenta solo-Google responde `403 Credenciales
> Inválidas` (mismo mensaje genérico que credenciales malas — anti-enumeración, no se
> revela que la cuenta usa Google).

### `POST /api/v1/auth/refresh`

Rota el refresh token y devuelve un nuevo JWT.

Entrada:

- `refresh_token`: el refresh token actual. **Opcional desde Fase 26**: si no viene en el
  body, se lee del cookie `refresh_token` (el frontend ya no manda body). Si vienen ambos,
  se usa el del body (flujo no-browser, misma semántica de rotación que siempre).

Salida:

- `access_token`: nuevo JWT firmado.
- `refresh_token`: nuevo refresh token (el anterior queda invalidado).

Además rota los cuatro cookies de sesión (los valores nuevos reemplazan a los viejos en la
misma respuesta).

Errores esperados:

- `401` si el refresh token es inválido o expiró (o no vino ni en body ni en cookie). **Fase
  31 (Decisión B10, QA-021): este `401` también limpia los cuatro cookies de sesión** (mismo
  `Max-Age=0` que `logout`), siempre — incluso cuando el token presentado se acaba de revocar
  por una rotación legítima de otra pestaña (carrera rara y aceptada: las dos pestañas
  pierden la sesión y hay que volver a iniciar sesión). Antes de esta fase el `401` no
  limpiaba nada; una cookie `csrf_token` huérfana dejaba `/login` recargándose en bucle.

### `POST /api/v1/auth/logout`

Revoca el refresh token, cerrando la sesión.

Entrada:

- `refresh_token`: el refresh token a revocar. **Opcional desde Fase 26**: si no viene, se
  lee del cookie `refresh_token`.

Salida:

- `{"estado": "OK", "mensaje": "Sesion cerrada exitosamente."}`

La respuesta limpia los cuatro cookies de sesión (`Max-Age=0`).

### `POST /api/v1/auth/password-reset/request`

Solicita un token de restablecimiento de contraseña (Fase 7, §2.1). Genera el token y lo
envía por email si el correo existe — **siempre responde 200**, exista o no el correo, para
no revelar qué emails están registrados. Rate limited (5 req/min por IP). Con `EMAIL_FLOWS_ENABLED` apagado (el
default, Fase 51) responde siempre `503`.

Entrada:

- `email`

Salida:

- `{"estado": "OK", "mensaje": "Si el correo está registrado, recibirás instrucciones para restablecer tu contraseña."}`

### `POST /api/v1/auth/password-reset/confirm`

Aplica una nueva contraseña usando el token recibido por email. El token expira a los 45
min y es de un solo uso. Al confirmar, revoca todos los refresh tokens activos del usuario
(cierra cualquier sesión vieja).

Entrada:

- `token`
- `new_password` (misma política que en el registro, ver abajo)

Salida:

- `{"estado": "OK", "mensaje": "Contraseña actualizada exitosamente. Iniciá sesión nuevamente."}`

Errores esperados:

- `400` si el token es inválido, ya fue usado o expiró.
- `422` si `new_password` no cumple la política de contraseñas.

### `GET /api/v1/auth/verify-email`

Verifica el email del usuario a partir del token enviado en el registro (Fase 7, §2.2). El
token expira a las 48h y es de un solo uso. **Desde el 2026-09-12, no verificar el email SÍ
bloquea el login** (ver `POST /api/v1/auth/login` arriba) — reversa la decisión original de
Fase 7 de no agregar fricción al onboarding.

Query params:

- `token`

Salida:

- `{"estado": "OK", "mensaje": "Correo verificado exitosamente."}`

Errores esperados:

- `400` si el token es inválido, ya fue usado o expiró.

### `POST /api/v1/auth/resend-verification`

Reenvía el email de verificación (token nuevo, invalida implícitamente el anterior solo en el
sentido de que ambos quedan válidos hasta que uno se use o expire — no hay revocación
explícita del token viejo). Mismo patrón anti-enumeración que `password-reset/request`:
**siempre responde 200**, exista o no el correo, y no revela si ya estaba verificado. Rate
limited (5 req/min por IP). Con `EMAIL_FLOWS_ENABLED` apagado (el default, Fase 51) responde siempre `503`.

Entrada:

- `email`

Salida:

- `{"estado": "OK", "mensaje": "Si el correo está registrado y aún no fue verificado, te enviamos un nuevo enlace."}`

## API keys (Fase 16 §16.1)

API keys personales revocables que habilitan clientes que no pueden hacer el flujo OAuth2
password + refresh (shortcuts de iOS/Android; en el futuro, la nota de voz con IA). Se envían
en el mismo header `Authorization: Bearer <key>` que el JWT, pero con prefijo
`oikos_pat_` (el backend las distingue del JWT por ese prefijo antes de intentar decodificar).

Características:

- **Sin scopes en v1**: una API key tiene exactamente los mismos permisos que el JWT del
  mismo usuario — la autorización real vive en cada router, filtrada por `user_id`.
- **Revocación inmediata**: `revoked_at` se valida en cada request; la siguiente petición con
  una key revocada falla con `401` (a diferencia del JWT, que vive hasta 15 min sin blacklist).
- **Sin expiración obligatoria en v1** (mismo criterio que un PAT de GitHub) — decisión de
  producto revisada y mantenida explícitamente en la revisión de seguridad de la Decisión
  16.1.8 (ver `docs/archive/TODO_resueltos.md`), no un olvido.
- **Máximo 20 API keys activas por usuario** y `POST /api/v1/api-keys/` limitado a 5 req/min
  por IP (mismo patrón que login/registro/reset) — agregado en la revisión de seguridad
  post-16.1 para que un JWT de corta vida robado no alcance para mintear un número
  arbitrario de credenciales de larga vida.
- **Un reset de contraseña revoca también todas las API keys activas del usuario**, igual que
  ya hacía con los refresh tokens — agregado en la misma revisión (antes una key sobrevivía
  sin cambios a la acción que el usuario toma para recuperar el control de su cuenta).
- La key en texto plano **solo** se devuelve en la respuesta del `POST` — nunca se puede
  volver a consultar.

### `POST /api/v1/api-keys/`

Crea una API key nueva para el usuario autenticado.

Entrada:

- `name`: etiqueta elegida por el usuario (1–100 chars), p. ej. `"Shortcut iPhone"`.

Salida (`ApiKeyCreateResponse`):

- `id`
- `name`
- `key`: **la key en texto plano — SOLO aparece en esta respuesta.** Prefijo `oikos_pat_`
  + 43 caracteres urlsafe.
- `key_prefix`: primeros 12 caracteres de la key (no es secreto — solo discrimina keys en
  la lista).
- `created_at`

Errores esperados:

- `400` si el usuario ya tiene 20 API keys activas (revocá alguna antes de crear otra).
- `429` si se exceden 5 intentos por minuto (rate limiting).

### `GET /api/v1/api-keys/`

Lista las API keys del usuario autenticado (incluidas las revocadas, para auditar "¿se usó
recientemente una key comprometida?").

Salida: array de `ApiKeyResponse`:

- `id`
- `name`
- `key_prefix`
- `last_used_at` (`null` si nunca se usó)
- `revoked_at` (`null` si sigue activa)
- `created_at`

**Nunca** expone `key` ni `key_hash`.

### `DELETE /api/v1/api-keys/{api_key_id}`

Revoca una API key (marca `revoked_at`, no borra la fila — conserva `last_used_at` para
auditoría).

Errores esperados:

- `404` si la key no existe, no pertenece al usuario o ya fue revocada.

## Usuarios

### `POST /api/v1/users/`

Crea un usuario nuevo y su cuenta por defecto "Cuenta principal" (tipo `debit`, saldo 0,
destacada, en la moneda preferida — Fase 8 §5, renombrada de "Efectivo"/`cash` en un ajuste
posterior a Fase 15). Tras crearlo, y solo con `EMAIL_FLOWS_ENABLED=true`, envía un email de verificación (ver
`GET /api/v1/auth/verify-email` arriba) — no bloquea la respuesta del registro si falla el
envío. Rate limited (5 req/min por IP).

Entrada:

- `full_name`
- `email`
- `password` — política de contraseñas (Fase 7, §2.3): mínimo 10 caracteres, máximo 128, no
  puede ser solo dígitos ni solo letras, y no puede estar en una lista corta de contraseñas
  comunes. La misma política aplica a `new_password` en `password-reset/confirm`.
- `timezone` (opcional, Fase 34 §B5): zona IANA detectada del navegador
  (`Intl.DateTimeFormat().resolvedOptions().timeZone`). Ausente o inválida → `America/Bogota` y el
  registro **no falla** (a propósito distinto del `422` de `PATCH /me/preferences`).

Salida:

- `id`
- `full_name`
- `email`
- `preferred_currency` (default: `"COP"`)
- `preferred_locale` (default: `"es-CO"`)
- `preferred_theme` (default: `"dark"`)
- `timezone` (default: `"America/Bogota"`, Fase 34)
- `monthly_income` (`null` hasta que se defina vía `PATCH /api/v1/users/me`)

Errores esperados:

- `400` si el correo ya existe.
- `422` si `password` no cumple la política de contraseñas.
- `429` si se exceden 5 intentos por minuto (rate limiting).

### `GET /api/v1/users/me`

Devuelve el usuario autenticado actual.

Salida:

- `id`
- `full_name`
- `email`
- `preferred_currency`
- `preferred_locale`
- `preferred_theme`
- `timezone` (Fase 34 §B3): zona IANA del usuario (default `"America/Bogota"`). Es la única
  fuente de día/semana/mes de todo cálculo del backend.
- `monthly_income` (`null` hasta que se defina vía `PATCH /api/v1/users/me`)
- `has_transaction_history` (`boolean`, Fase 19 §19.1) — `true` si el usuario tiene 2 o más
  transacciones ("usuario recurrente"); se calcula con una query `LIMIT 2`, no `COUNT(*)`.
  Solo se calcula en este endpoint (los otros endpoints que devuelven `UserResponse`, como
  `POST /` o `PATCH /me`, serializan el default `false` sin consultar — Decisión 19.1.3).
- `has_password` (`boolean`, Fase 22 §22.4, Decisión D4) — `true` si el usuario tiene
  contraseña (`password_hash is not None`); `false` equivale a cuenta creada solo con Google.
  A diferencia de `has_transaction_history`, se computa en los TRES endpoints que devuelven
  `UserResponse` (`POST /`, `GET /me`, `PATCH /me`) vía `model_validator(mode="before")` en el
  schema — no depende de que cada handler lo asigne (un usuario recién registrado por
  contraseña SÍ tiene `password_hash` desde el primer instante).

### `PATCH /api/v1/users/me`

Actualiza el perfil financiero del usuario autenticado. Separado de
`PATCH /me/preferences` a propósito: `monthly_income` es un dato financiero de dominio,
no una preferencia cosmética (Fase 8 §1, Decisión 1.1).

Entrada (campos opcionales):

- `monthly_income`: número ≥ 0 con hasta 2 decimales y como máximo 12 dígitos enteros (Fase
  31, Decisión B3); fuera de rango → `422` de Pydantic, `detail` en lista. **Referencia
  visual, no un cálculo** (Fase 31, Decisión B9, Q14): no alimenta `monthly_flow_balance` de
  `GET /dashboard/summary` ni ningún otro agregado del backend — el frontend lo muestra junto
  a los ingresos reales del mes, sin restarlo de nada.

Limitación conocida: el endpoint ignora campos `null` (`exclude_none`), así que un
`monthly_income` ya definido no se puede volver `null` desde la API.

Salida: `UserResponse` actualizada (mismo shape que `GET /me`).

### `DELETE /api/v1/users/me`

Elimina físicamente (hard delete) la cuenta del usuario autenticado y todos sus datos —
cuentas, transacciones, presupuestos, categorías propias, API keys y tokens — vía
`delete_user_cascade()` (misma función que el script de limpieza, Fase 21 §21.2). Es
irreversible, y el email queda disponible para un registro nuevo. Requiere reingresar la
contraseña como fricción deliberada y lleva rate limit de 5 intentos por minuto.

Entrada:

- `password`: contraseña actual del usuario (obligatoria).

Respuestas:

- `204` — cuenta eliminada (sin cuerpo de respuesta); la respuesta también limpia los tres
  cookies de sesión (Fase 26, Decisión B8) para no dejar un `access_token`/`refresh_token`
  con apariencia válida apuntando a un `user_id` inexistente.
- `401` — sin token o token inválido.
- `403` — contraseña incorrecta (no se elimina nada).
- `500` — fallo de base de datos a mitad de la cascada; la transacción hace `rollback` y
  el usuario queda intacto.

### `GET /api/v1/users/me/preferences`

Devuelve las preferencias del usuario autenticado.

Salida:

- `preferred_currency`: string (default `"COP"`)
- `preferred_locale`: string (default `"es-CO"`)
- `preferred_theme`: string (default `"dark"`)
- `weekly_summary_enabled`: bool (default `true`, Fase 14) — si el usuario recibe el
  resumen semanal automático
- `show_other_currencies`: bool (default `false`, Fase 46) — si el dashboard muestra otras monedas además de la
  preferida. Es una preferencia de presentación: ningún endpoint filtra por ella.
- `timezone`: string (default `"America/Bogota"`, Fase 34 §B4) — zona IANA

### `PATCH /api/v1/users/me/preferences`

Actualiza preferencias del usuario autenticado.

Entrada (campos opcionales):

- `preferred_currency`: string — código de moneda ISO 4217 de 3 letras mayúsculas
  (`^[A-Z]{3}$`). `"zzzzzz"`, `""`, `"cop"`, `"XX"` → `422`.
- `preferred_locale`: string
- `preferred_theme`: string
- `weekly_summary_enabled`: bool (Fase 14)
- `show_other_currencies`: bool (Fase 46)
- `timezone`: string (Fase 34 §B4) — nombre de zona IANA válido (`America/Bogota`, `Asia/Tokyo`…,
  validado contra `zoneinfo.available_timezones()`). Inexistente → `422` de dominio con `detail`
  string. Cambiarla **no recalcula ni modifica ningún movimiento guardado**: solo reagrupa los
  períodos (día/semana/mes) en que se cuentan.
- `apply_to_default_account`: bool, default `false` (Fase 22 §22.1, Decisión A5) —
  instrucción por-request, NO se persiste. Cuando viene en `true` junto con
  `preferred_currency`, el handler además actualiza la moneda de la cuenta por defecto
  que crea `inicializar_datos_usuario_nuevo` (nombre `"Cuenta principal"`, `balance == 0`,
  sin transacciones asociadas) en la MISMA transacción del PATCH (criterio de atomicidad
  de un único commit). Si la cuenta ya fue usada (renombrada, con saldo, o con
  transacciones), no se toca y no se informa error — el usuario la corrige en `/accounts`
  (Decisión A2). El selector de Settings (Fase 21) llama este endpoint SIN el campo, así
  que su comportamiento no cambia.

## Cuentas

### `POST /api/v1/accounts/`

Crea una cuenta para el usuario autenticado.

Entrada:

- `name`: obligatorio, 1–100 caracteres. **Validación (QA-028):** `strip` + no vacío — `"   "` → `422`.
- `type`: `cash | debit | credit`
- `balance`: saldo inicial permitido solo en creación (Fase 16 §16.4: alimenta las dos
  columnas `balance` y `opening_balance` al mismo valor — `opening_balance` queda inmutable).
  Como máximo 12 dígitos enteros + 2 decimales (Fase 31, Decisión B3); fuera de rango →
  `422` de Pydantic, `detail` en lista.
- `currency`: código de moneda ISO 4217 de 3 letras mayúsculas (default `"COP"`). Formato
  `^[A-Z]{3}$` — `"zzzzzz"`, `""`, `"cop"`, `"XX"` → `422`.
- `highlighted`: si la cuenta es destacada (default `false`). Solo ordena la lista de cuentas; no
  afecta ningún total.

Salida:

- `id`
- `name`
- `type`
- `balance` — saldo actual (mutado por las operaciones de transacciones)
- `opening_balance` — saldo de apertura, inmutable tras la creación (Fase 16 §16.4)
- `currency`
- `highlighted`
- `user_id`

### `GET /api/v1/accounts/summary`

Saldo total por moneda de TODAS las cuentas del usuario, agrupado por moneda. El total coincide
con la suma de todas las tarjetas listadas en la vista de cuentas (Fase 11 §11.5).

Salida: array de `{currency, total}`.

### `GET /api/v1/accounts/availability` (Fase 60)

Qué parte del saldo de cada cuenta está comprometida hoy. Una fila por cuenta, ordenadas por id:
`account_id`, `currency`, `balance`, `committed` (sobres activos), `free_to_spend` (`balance − committed`),
`pending_recurring` (gastos recurrentes sin resolver hasta fin de mes, menos lo que cubre su sobre) y
`free_this_month` (`free_to_spend − pending_recurring`). Los dos resultados pueden ser negativos. Mismas reglas
que `GET /dashboard/summary`: sumadas por moneda, las filas dan sus cifras.

### `GET /api/v1/accounts/{account_id}`

Devuelve una cuenta del usuario autenticado.

### `GET /api/v1/accounts/`

Lista las cuentas del usuario autenticado, ordenadas por id.

### `PUT /api/v1/accounts/{account_id}`

Actualización parcial (Fase 24 §24.3, Decisión C1): aplica solo los campos presentes en
el body — `name`, `type`, `highlighted` y/o `currency`. Un campo ausente no se toca
(p. ej. un PUT que omite `currency`/`highlighted` no los resetea a los defaults del
schema). Nunca modifica `balance` ni `opening_balance` (regla de negocio: el saldo solo
lo mueven las transacciones).

**Validaciones de entrada (QA-025/QA-028):**

- `name`: obligatorio, 1–100 caracteres. `strip` + no vacío — `"   "` → `422`.
- `currency`: código de moneda ISO 4217 de 3 letras mayúsculas (`^[A-Z]{3}$`) —
  `"zzzzzz"`, `""`, `"cop"`, `"XX"` → `422`.
- `type`: pasar a `credit` una cuenta con un fondo de emergencia activo → `422` (QA-066).

`currency` solo se aplica si además el valor enviado es distinto del actual. Si la cuenta
tiene al menos una transacción activa, el cambio se bloquea con `400` y detail plano
"No se puede cambiar la moneda de una cuenta con transacciones asociadas." (mismo
criterio que `DELETE /accounts/{id}`, Decisión C2/C4). Reenviar la misma moneda (sin
cambio real) nunca dispara el bloqueo, con o sin transacciones.

El mismo `400` (detail "No se puede cambiar la moneda de una cuenta que respalda sobres." o
"No se puede cambiar la moneda de una cuenta con reglas recurrentes.") bloquea el cambio si la cuenta
tiene sobres o reglas recurrentes, activas o pausadas (Fases 35 y 37).

Errores esperados:

- `404` si la cuenta no existe o no pertenece al usuario autenticado.
- `400` si se intenta cambiar `currency` a un valor distinto del actual y la cuenta
  tiene transacciones asociadas, o (Fase 39) transferencias: "No se puede cambiar la moneda de una cuenta
  con transferencias." (cada transferencia guarda la moneda de sus cuentas al crearse).
- `422` si `name` o `currency` fuera de patrón.

### `PATCH /api/v1/accounts/{account_id}/highlighted`

Alterna el estado `highlighted` de una cuenta (toggle).

Salida: `AccountResponse` actualizada.

### `POST /api/v1/accounts/{account_id}/reconcile` (Fase 16 §16.4)

Recalcula el saldo de la cuenta desde `opening_balance` + el historial de transacciones NO
eliminadas (`SUM(ingresos) - SUM(gastos)`) y aplica la corrección de inmediato, sin paso de
confirmación previo. Útil para detectar/corregir cuentas desviadas por un bug o una
intervención manual que haya mutado `balance` fuera de los endpoints de transacciones.

Salida (`AccountReconcileResponse`):

- `account_id`
- `previous_balance`: saldo que tenía antes del recálculo.
- `recalculated_balance`: valor corregido.
- `discrepancy`: `recalculated_balance - previous_balance` — `0.00` si no había desviación.
- `opening_balance`

Desde la Fase 39 el recálculo es `opening_balance` + neto de transacciones + `SUM(amount_in)` de las
transferencias que llegan a la cuenta − `SUM(amount_out)` de las que salen (incluidas las de un CDT vinculado).

Errores esperados:

- `404` si la cuenta no existe o no pertenece al usuario autenticado.

### `GET /api/v1/accounts/{account_id}/monthly-summary` (Fase 17 §17.1.4, actualizado Fase 30 B2)

Balance del mes en curso de una sola cuenta (Decisión 17.1.4): `ingreso_del_mes −
gasto_del_mes` calculado con las transacciones reales de **esa cuenta** en el mes actual
(no eliminadas). **Actualizado Fase 30 B2**: usa `core.periods.rango_mes` (zona del usuario desde la Fase 34; Fase 31: el
límite superior de un mes cerrado es exclusivo, aunque este endpoint solo consulta el mes en
curso y no le afecta) para que el techo del mes en curso sea el final de hoy (igual que
`dashboard/summary`), en vez del fin de mes calendario. Vive en `accounts.py` porque usa la
misma verificación de pertenencia que `reconciliar_cuenta`. Igual que `GET
/api/v1/dashboard/summary` desde Fase 31 (Decisión B9): NO usa `User.monthly_income` (un
valor declarado, global) — el resultado se deriva íntegramente de transacciones, así que
**nunca es `null`** (mínimo `0.00`).

Salida (`AccountMonthlySummary`):

- `currency`: moneda de la cuenta.
- `monthly_income`: suma de ingresos de la cuenta en el mes en curso.
- `monthly_expense`: suma de gastos de la cuenta en el mes en curso.
- `monthly_flow_balance`: `monthly_income - monthly_expense` — nunca `null`.

Errores esperados:

- `404` si la cuenta no existe o no pertenece al usuario autenticado.

### `DELETE /api/v1/accounts/{account_id}`

Elimina la cuenta si no tiene transacciones asociadas.

Errores esperados:

- `400` si la cuenta tiene transacciones asociadas.
- `409` (Fase 39, D17) si la cuenta tiene transferencias, como origen o destino (incluidas las de un CDT
  vinculado): "No se puede eliminar la cuenta porque tiene transferencias. Elimínalas primero (las de un CDT,
  desde el CDT)."; las transferencias hay que borrarlas antes.

## Categorías

### `POST /api/v1/categories/`

Crea una categoría personalizada.

Entrada:

- `name`: obligatorio, 1–100 caracteres. **Validación (QA-028):** `strip` + no vacío — `"   "` → `422`.
- `type`: `income | expense`

**Unicidad (QA-028):** el nombre normalizado (NFKD → ascii → strip → lower) no puede repetirse
entre las categorías **propias y activas** del mismo usuario **del mismo `type`**. Las
categorías de sistema (`user_id IS NULL`) no bloquean (el resolver prioriza la propia del
usuario). `400` con `"Ya existe una categoría de tipo {tipo} llamada '{nombre}'."`.

Respuesta (`CategoryResponse`):

- `id`, `name`, `type`, `user_id`
- `icon`: opcional.
- `is_hidden`: `false` siempre al crear (una categoría recién creada nunca puede estar ya oculta) — Fase 18.

**Nota:** `CategoryResponse` no revalida `name` con el validador de request — filas heredadas
con nombre en blanco se serializan sin 500.

### `GET /api/v1/categories/`

Lista categorías base del sistema y categorías propias del usuario. Cada fila incluye
`is_hidden` (Fase 18): bandera por usuario computada desde `hidden_categories`, no
persistida en `Category`. Las categorías ocultas **no se filtran** de esta lista — cada
consumidor decide qué hacer con el flag.

### `GET /api/v1/categories/{category_id}`

Devuelve una categoría propia o del sistema. Incluye `is_hidden` computado para el
usuario autenticado (Fase 18). `404` si no existe o no es del usuario.

### `PUT /api/v1/categories/{category_id}`

Actualiza una categoría personalizada. `403` sobre categorías de sistema. La respuesta
incluye `is_hidden` computado (Fase 18) — editar una categoría propia que estaba oculta
la mantiene oculta en la respuesta.

**Entrada (QA-028):**

- `name`: obligatorio, 1–100 caracteres. `strip` + no vacío — `"   "` → `422`.
- `type`: `income | expense`

**Validaciones (QA-028):**

- Mismo chequeo de unicidad normalizada que `POST` (excluyendo la categoría que se edita).
- **Cambio de `type` bloqueado (QA-027):** si la categoría tiene transacciones o
  presupuestos asociados (solo activos, soft-deleted no cuentan), el cambio de `type`
  se rechaza con `409 ConflictError` (`"No se puede cambiar la naturaleza de una categoría con transacciones/presupuestos asociados."`). Editar solo el `name` o mantener el mismo `type` no se bloquea.

La respuesta incluye `is_hidden` computado (Fase 18).

### `DELETE /api/v1/categories/{category_id}`

Elimina una categoría personalizada solo si no tiene transacciones ni presupuestos asociados.

### `POST /api/v1/categories/{category_id}/hide`

Marca "oculta para mí" una categoría (Fase 18). Idempotente: repetir el POST sobre una
categoría ya oculta devuelve `204` sin duplicar la fila. Alcance estrictamente por
usuario — no afecta a otros usuarios ni modifica/borra la categoría (aplica tanto a
categorías de sistema como propias). `404` si la categoría no existe o no es propia ni
de sistema.

- Respuesta: `204 No Content`.

### `DELETE /api/v1/categories/{category_id}/hide`

Des-oculta una categoría (Fase 18). Idempotente: sobre una categoría no oculta devuelve
`204` como no-op. Misma regla de visibilidad que el listado (propia o de sistema); como
`POST`, es un toggle por usuario.

- Respuesta: `204 No Content`.

## Transacciones

### `POST /api/v1/transactions/`

Registra un ingreso o gasto y actualiza el saldo de la cuenta asociada. Rate limit:
60 req/min (Fase 16 §16.1).

Entrada:

- `amount`: mayor a cero, y como máximo 12 dígitos enteros + 2 decimales (Fase 31, Decisión
  B3 — el rango real de `Numeric(14,2)`). Fuera de rango → `422` de Pydantic, `detail` en
  lista. Mismo límite en `POST /accounts` (`balance`), `PATCH /users/me`
  (`monthly_income`) y `POST`/`PUT /budgets` (`amount_limit`).
- `type`: `income | expense`
- `description`: opcional.
- `date` (Fase 34 §B9): opcional, default ahora. Acepta **`YYYY-MM-DD` o un datetime ISO completo**:
  - solo-día igual a **hoy** en la zona del usuario → se guarda con la hora real (`now()`);
  - solo-día de **otro día** → se guarda a las **12:00 locales** de ese día (el día no se corre
    aunque el usuario cambie de zona ±12 h);
  - datetime con zona → se guarda tal cual; un datetime **sin zona** se lee como UTC (como antes).
  `2026-10-04` y `2026-10-04T00:00:00` son cosas distintas. Los avisos de presupuesto usan el mes de
  esta fecha en la zona del usuario.
- `account_id` **opcional** (Fase 16 §16.2): si se omite, se usa la única cuenta del usuario.
  Con más de una cuenta y sin `account_id` → `400` (no se adivina cuál).
- `category_id` **o** `category`: exactamente uno de los dos (Fase 16 §16.2).
  - `category_id`: el ID de la categoría (comportamiento histórico).
  - `category`: nombre de la categoría, resuelto por el backend. Match case y
    acento-insensible, filtrado por `type` (una categoría de gasto y una de ingreso con el
    mismo nombre no se pisan). Precedencia: categoría propia del usuario > categoría de
    sistema. `409` si hay más de una categoría propia con el mismo nombre+tipo; `404` si no
    matchea ninguna (la respuesta lista las categorías válidas del tipo).
- `payment_method` (opcional): tag de método de pago — `cash | card | transfer`. Es un dato
  de la transacción, independiente del `type` de la cuenta asociada (Fase 8 §2).
- `fund_id` (opcional, Fase 36): paga el gasto con un **sobre**. Solo `type = expense` y la
  transacción debe salir de la **misma cuenta** que respalda el sobre (sin transferencias).
  Se aplica al sobre `min(gasto, saldo del sobre)`: el sobre queda en `0` y el excedente es gasto
  normal; el gasto **sigue siendo gasto real** (no cambia `monthly_expense_by_currency`, presupuestos
  ni Analítica). Errores: `404` sobre inexistente o ajeno, `409` sobre archivado, `422` ingreso o
  cuenta distinta de la del sobre. Con el sobre en saldo `0` la transacción se crea **sin enlace**
  (`fund_id: null`, `fund_applied_amount: "0.00"`). Las API keys (`oikos_pat_...`) lo aceptan igual.

Salida: la `Transaction` creada, con `fund_id` (`int | null`) y `fund_applied_amount` (`Decimal | null`,
lo que salió del sobre, nunca mayor que `amount`) — `null`/`null` si no está enlazada (Fase 36).

Header opcional:

- `Idempotency-Key` (opcional, máximo 255 caracteres): hace el POST idempotente para
  reintentos seguros (Fase 10 §10.4). Si la clave ya fue usada antes por el mismo usuario:
  - con un payload idéntico → se devuelve la transacción original sin crear otra ni volver
    a mover el saldo (replay);
  - con un payload distinto → `409 Conflict` ("Esta Idempotency-Key ya se usó con datos
    distintos"); si la transacción original fue eliminada, también `409`.
  Fase 31 (Decisión B7, QA-020): las mismas dos reglas aplican también cuando la petición
  **pierde una carrera** contra otra con la misma clave (dos reintentos casi simultáneos) —
  antes, esa rama devolvía la transacción ganadora sin comparar el payload, y si esa
  transacción ya estaba borrada, un `500` de validación de respuesta en vez de un `409`.
  El cliente debe generar una clave nueva por captura lógica (p. ej. `crypto.randomUUID()`)
  y reusarla solo en reintentos del mismo envío. `GET`/`PUT`/`DELETE` lo
  ignoran.

`currency` (opcional): la moneda es siempre la de la cuenta. Si llega una distinta, `422` y no se guarda nada (Fase 58); si no
llega, se usa la de la cuenta. Se valida después del replay de `Idempotency-Key`.

Concurrencia (Fase 58): la cuenta se bloquea (`FOR UPDATE`) después del sobre, y su existencia y moneda se validan ya bloqueada.

Errores esperados (Fase 31, Decisión B4, QA-015): si el impacto contable dejaría el saldo de
la cuenta fuera del rango de `Numeric(14,2)` (desborde real, solo posible en Postgres —
`NumericValueOutOfRange`), `422` de dominio con `detail` string ("La operación dejaría el
saldo de la cuenta fuera del rango permitido."), sin tocar el saldo. Con el rango de `amount`
ya validado por el schema (arriba), este es el único `DataError` posible en este endpoint.

### `GET /api/v1/transactions/`

Lista transacciones del usuario autenticado con paginación.

Filtros opcionales:

- `skip` (default: 0, validado `ge=0`)
- `limit` (default: 100, validado `ge=1, le=1000`; `limit=0` o negativo → `422`; `limit>1000` → `422`)
- `account_id`
- `category_id`
- `exclude_category_id` (Fase 61, repetible): sin las transacciones de esas categorías.
- `currency` (Fase 40, D13): código de 3 letras mayúsculas (`^[A-Z]{3}$`, otro formato → `422`); solo
  transacciones en esa moneda. `total` y la paginación cuentan solo lo filtrado.
- `type` (Fase 40, D16): `income` | `expense` (otro valor → `422`); solo transacciones de ese tipo.
  Permite que la lista de una categoría cuadre con `category-distribution` (que suma un solo tipo)
  cuando la categoría tiene reembolsos del otro tipo. Sin `currency`/`type` el comportamiento no cambia.
- `start_date`, `end_date` (Fase 34, B7): cada extremo acepta **dos formatos con el mismo nombre**:
  - **solo-día** `YYYY-MM-DD` → se interpreta en la **zona horaria del usuario** (`User.timezone`):
    `start_date` = 00:00 local de ese día; `end_date` incluye **todo** ese día (hasta las 00:00
    local del día siguiente, exclusivo). Es el formato que debe usar el frontend.
  - **datetime ISO 8601 completo** (`2026-03-10T05:00:00Z`) → instante tal cual; un `end_date`
    datetime es **inclusivo** (`<=`), igual que antes de la Fase 34 (clientes curl / API key). Un
    datetime sin zona se lee como UTC.
  Un valor ilegible → `422` de dominio con `detail` string. En `GET /transactions/`, un inicio
  posterior al fin → `400` ("La fecha inicial no puede ser mayor que la fecha final.").

Salida paginada:

- `items`: `Transaction[]` — transacciones de la página solicitada; cada una trae `fund_id` y
  `fund_applied_amount` (Fase 36, `null` si no está enlazada a un sobre), calculados para toda la
  página en **una sola consulta**
- `total`: `int` — total de transacciones que coinciden con los filtros (Fase 31, Decisión B5,
  QA-006: excluye las borradas lógicamente — antes el conteo sí las incluía aunque `items` ya
  las excluyera, y "Cargar más" del frontend quedaba disponible para siempre)
- `page`: `int` — página actual (calculada como `skip/limit + 1`)
- `page_size`: `int` — número de items por página (`limit`)

### `GET /api/v1/transactions/{transaction_id}`

Una transacción (Fase 58), con los mismos campos que en la lista. `404` si no existe, está borrada o es de otro usuario. El frontend la
relee al abrir la edición.

### `PUT /api/v1/transactions/{transaction_id}`

Actualiza una transacción y recalcula saldos de forma inversa y luego aplicada.

**Actualización parcial (QA-026, Fase 24 §24.3 Decisión C1):** se usa `model_fields_set`
para distinguir "ausente" de "null explícito":

- `description` ausente → conserva; `description: null` → limpia.
- `payment_method` ausente → conserva; `payment_method: null` → limpia.
- `date`: ausente → conserva; `null` no se acepta (el response exige `datetime` no opcional).
  Mismos dos formatos y la misma conversión que en `POST` (Fase 34 §B9). El cliente web manda
  `date` **solo si el usuario la cambió**: así editar el monto no re-estampa la hora.
- `fund_id` (Fase 36): **ausente** conserva el enlace actual; **`null`** desvincula y devuelve al
  sobre lo aplicado; otro id mueve el gasto (devuelve al sobre viejo y aplica al nuevo, en la misma
  transacción SQL); un id en una transacción sin enlace la enlaza. Con el enlace conservado, cambiar
  el `amount` reajusta el sobre por la diferencia (con el tope `min(gasto, saldo)`), y cambiar de
  cuenta o pasar a ingreso es `409` ("desvincúlalo primero"): se puede en el mismo `PUT` mandando
  `fund_id: null`. Errores del sobre nuevo: los mismos que en `POST`. Cambiar o quitar el enlace de
  un gasto ligado a un sobre **archivado** es `409` (un archivado no recibe devoluciones). La
  respuesta trae `fund_id` y `fund_applied_amount` actualizados.
- **Rendimiento de un CDT (Fase 54):** si la transacción trae `cdt_id`, cambiar monto, cuenta, tipo o fecha es `409`, y `DELETE`
  también. Descripción y categoría se editan; mandar el mismo día no mueve la hora. `cdt_id` sale en toda respuesta de
  transacción y en `/movements`.

`currency` sigue la regla de `POST`, contra la cuenta destino: otra moneda es `422` (Fase 58).

`amount` respeta el mismo rango de `POST` (arriba), y el mismo `422` de dominio si el
recálculo desborda el saldo de alguna cuenta involucrada (la única, o la vieja/nueva si la
transacción se mueve de cuenta).

Concurrencia (Fase 31, Decisión B1, QA-003): la fila se bloquea (`SELECT ... FOR UPDATE`,
efectivo en Postgres) antes de leer sus valores — dos `PUT` concurrentes sobre la misma
transacción se aplican uno después del otro, cada uno sobre el monto que dejó el anterior.
`PUT` sobre una transacción ya borrada (por esta misma petición perdiendo una carrera, o por
un `DELETE` previo) responde `404`. Las cuentas vieja y nueva se bloquean por id, después del sobre (Fase 58).

**Nota:** la query redundante de la cuenta anterior (QA-031) se eliminó — se pasa
`transaccion_db.account_id` directamente; `ledger` ya no-opera sobre cuentas soft-deleted
(`deleted_at IS NULL`, Decisión 6.1), así que la semántica no cambia.

### `DELETE /api/v1/transactions/{transaction_id}`

Elimina (lógicamente) una transacción y revierte el impacto sobre el saldo de la cuenta.

Concurrencia (Fase 31, Decisión B1, QA-003): misma fila bloqueada que `PUT`, más un borrado
condicional (`UPDATE ... WHERE deleted_at IS NULL`) como segunda defensa. Una segunda
petición sobre la misma transacción — también si llega en simultáneo desde otra pestaña, un
reintento de red, o un atajo por API key — recibe `404` y **no** vuelve a revertir el saldo.
Mismo `422` de dominio que `POST`/`PUT` si revertir el impacto desbordaría el saldo de la
cuenta (Decisión B4).

Gasto pagado con un sobre (Fase 36): se devuelve al sobre lo aplicado con una entrada `adjustment`
positiva (el libro es append-only), **una sola vez** aunque lleguen dos `DELETE` simultáneos. Si el
sobre ya no existe no se devuelve nada, y si está archivado el dinero queda libre en la cuenta (Fase 56). El
borrado procede igual.

## Presupuestos

### `POST /api/v1/budgets/`

Crea un presupuesto por categoría, mes, año y moneda.

Entrada:

- `amount_limit`: mayor a cero, y como máximo 12 dígitos enteros + 2 decimales (Fase 31,
  Decisión B3); fuera de rango → `422` de Pydantic, `detail` en lista. Mismo límite en `PUT
  /api/v1/budgets/{budget_id}`.
- `currency`: código de moneda ISO 4217 de 3 letras mayúsculas (default `"COP"`). Ej: `"COP"`,
  `"USD"`, `"EUR"`. Formato `^[A-Z]{3}$` — `"zzzzzz"`, `""`, `"cop"`, `"XX"` → `422`.
- `month`: entre 1 y 12 (validado en `Query(ge=1, le=12)`).
- `year`: entre 2020 y 2100 (validado en `Query(ge=2020, le=2100)`).
- `category_id`
- `is_recurring` (opcional, default `false`): si es `true`, la fila actúa como plantilla —
  el presupuesto se genera automáticamente para los períodos futuros que se consulten
  (Fase 8 §3). Editar el monto del presupuesto de un mes también actualiza el monto de los
  meses futuros, porque la plantilla es la fila más reciente de la serie (categoría +
  moneda) en un período anterior, y solo se clona si es recurrente; los meses posteriores ya generados que
  conserven el monto anterior también lo reciben (Fase 57). Para "apagar" la
  recurrencia, `PUT` con `is_recurring: false` (`true → false`): corta la serie **desde ese
  mes en adelante** — las filas posteriores ya generadas de la misma categoría y moneda
  pasan a `is_recurring: false` conservando su monto, y los meses anteriores no cambian.
  Volver a marcar la casilla (o crear una fila recurrente) reinicia la serie. Un `POST`
  manual no recurrente en un mes posterior también la termina. **Borrar la fila no corta la
  generación de los meses siguientes** — la fila borrada sirve de "lápida" para su período:
  ese mes queda saltado y la recurrencia sigue en los siguientes (QA-024).

Errores esperados:

- `400` si ya existe un presupuesto (activo) para la misma categoría, mes, año y moneda.
- `422` si `month`/`year` fuera de rango o `currency` no cumple `^[A-Z]{3}$`.

### `GET /api/v1/budgets/`

Lista presupuestos del usuario autenticado, con filtros opcionales por mes y año.

Filtros opcionales:

- `month` (validado: 1–12)
- `year` (validado: 2020–2100)

Cuando se pasan `month` y `year`, antes de listar se generan las filas recurrentes
pendientes de ese período (generación perezosa), salvo que ya esté cerrado (Fase 57)
(ver "Generación de presupuestos recurrentes" en la sección Dashboard). Sin filtros
devuelve el historial completo sin generar nada.

**Nota sobre filas heredadas:** `BudgetResponse` no revalida `month`/`year`/`currency` con
los rangos/patrones de entrada; filas con valores fuera de rango (insertadas antes de la
validación QA-023) se serializan sin 500 — el response model es tolerante a propósito
(QA-023). La limpieza SQL recomendada: `DELETE FROM budgets WHERE month NOT BETWEEN 1 AND 12
OR year NOT BETWEEN 2020 AND 2100`.

### `PUT /api/v1/budgets/{budget_id}`

Actualiza un presupuesto existente (incluido `is_recurring` y `currency` — Fase 17 §17.2.5).
Los mismos validadores de entrada que `POST`: `month` 1–12, `year` 2020–2100, `currency` `^[A-Z]{3}$`.

En una fila recurrente (Fase 57): cambiar `amount_limit` lo cambia también en los meses posteriores ya generados de la
serie que conserven el monto anterior; cambiar la categoría, la moneda o el mes deja una lápida en el lugar de origen,
para que no reaparezca ese mes (salvo si solo pasa a un mes anterior). Cambiar cualquiera de los cuatro reinicia los avisos de ese presupuesto.

Errores esperados:

- `400` si el cambio deja `currency`/categoría/período ocupados por otro presupuesto activo
  (misma categoría, mes, año y moneda).
- `422` si `month`/`year`/`currency` fuera de rango/patrón.
- `404` si el presupuesto no existe o no pertenece al usuario autenticado.

### `DELETE /api/v1/budgets/{budget_id}`

Elimina (lógicamente) un presupuesto del usuario autenticado. La categoría/período queda
disponible para crear uno nuevo de inmediato.

**Si el presupuesto es recurrente:** solo se elimina para ese mes; los meses siguientes
se siguen generando desde la plantilla (la fila borrada sirve de "lápida" para su período
— QA-024).

## Sobres (Fase 35)

Un **sobre** (*fund*) es dinero comprometido pero no gastado, una capa de asignación sobre una cuenta: no
es una cuenta ni mueve dinero (aportar **no** crea transacción ni cambia `Account.balance`). Su saldo es
`SUM(fund_entries.amount)`. Spec: `docs/specs/fase_35_spec.md`. Todo requiere autenticación; un sobre
ajeno o inexistente responde `404` ("El sobre no existe o no tienes permisos.").

### `FundResponse`

`id`, `name`, `kind` (`annual_expense` | `emergency` | `goal`), `status` (`active` | `archived`),
`account_id`, `currency` (la de su cuenta), `balance`, `target_amount` (meta **efectiva**: la fija o
`target_months × monthly_expense_avg`; `null` en un fondo de emergencia sin historial de gasto),
`target_months`, `target_date` (`YYYY-MM-DD` en la zona del usuario | `null`), `monthly_contribution` (Fase 47:
aporte mensual fijo | `null`; excluyente con `target_date`), `progress_pct` (0-100 |
`null`), `remaining` (`max(meta − saldo, 0)`), `months_remaining`, `required_contribution` (monto sugerido
a aportar este mes = `remaining / max(months_remaining, 1)` redondeado hacia arriba al centavo; `null` sin
fecha o sin nada por aportar; tras aportar de más queda `null` hasta el mes siguiente), `next_month_contribution`
(Ajuste A2: cuota sugerida del mes siguiente con el saldo actual = `remaining / (months_remaining − 1)`
redondeado hacia arriba al centavo; `null` sin fecha, en el último mes, con la fecha vencida o sin nada por
aportar), `pace` (`completed` | `on_track` | `behind` | `null` — `null` sin fecha o
sin meta; ritmo lineal por días desde la creación hasta `target_date`), `monthly_expense_avg` y
`runway_months` (solo `emergency`), `backing_shortfall` (Σ saldos de sobres activos de la cuenta que
excede el saldo de la cuenta, `0.00` si está respaldado), `linked_expenses_count` y
`linked_expenses_total` (Fase 36: gastos vivos pagados con el sobre y la suma de sus montos totales; `0` /
`"0.00"` sin ninguno), `is_paid` (Fase 56: activo, saldo `0` y gastos por al menos el 80 % de la meta en el ciclo
actual; nunca con aporte mensual), `created_at`. `FundDetailResponse` agrega
`entries` (los 50 movimientos más recientes: `id`, `fund_id`, `amount` con signo, `type`, `occurred_at`,
`period` `YYYY-MM`, `note`, `transaction_id` — Fase 36: el gasto al que corresponde un retiro/ajuste
enlazado, `null` en movimientos manuales y en el ajuste que saca de un sobre archivado lo que devolvió un gasto) y `linked_expenses` (Fase 36: los 50 gastos más recientes
pagados con el sobre — `transaction_id`, `amount` total de la transacción, `applied_amount` lo que salió
del sobre, `date`, `description`, `category_name`).

**Aporte mensual fijo (Fase 47).** Con `monthly_contribution`, `required_contribution` es
`min(aporte − lo aportado este mes, remaining)` (`null` si no queda nada) y `next_month_contribution` es
`min(aporte, remaining)`. Sin meta calculable no hay tope.

**Lo aportado este mes (Fase 56),** en todos los sobres: aportes menos retiros manuales, en orden y sin bajar de 0. Los
gastos pagados con el sobre no cuentan, ni retirar ahorro de meses anteriores.

**Gasto contra sobre (Fase 36).** Un gasto se paga con un sobre mandando `fund_id` en
`POST`/`PUT /transactions` (ver arriba). En el libro es un `withdrawal` negativo con `transaction_id` por el
monto aplicado; los reajustes y devoluciones son `adjustment` con el mismo `transaction_id`. Un sobre con
saldo `0` y gastos enlazados sigue `active`; `is_paid` dice si está pagado (Fase 56). Spec: `docs/specs/fase_36_spec.md`.

### `GET /api/v1/funds/`

`?include_archived=false` (default). Lista los sobres del usuario con sus métricas.

### `POST /api/v1/funds/`

Body: `name` (1-100, recortado), `kind`, `account_id`, `target_amount` (>0, `Numeric(14,2)`) **o**
`target_months` (1-60; solo `emergency`) — exactamente uno —, `target_date` (opcional, `YYYY-MM-DD`, hoy o
posterior en la zona del usuario; **obligatoria para `kind = annual_expense`**, Ajuste A4), `monthly_contribution`
(opcional, > 0; con `target_date` es `422`). La moneda se
hereda de la cuenta. Errores: `404` cuenta ajena, `422` validación (incluye gasto anual sin `target_date` y un `emergency` sobre una cuenta `credit`: el fondo de emergencia solo cuenta dinero líquido).

### `GET /api/v1/funds/split-proposal?transaction_id=` (Fase 47)

Reparto propuesto de un ingreso: `transaction_id`, `currency`, `income` (monto del ingreso) e `items`: `fund_id`,
`name`, `kind`, `suggested` (la cuota del mes que falta) y `amount` (lo propuesto, `0` si el ingreso no alcanzó). Solo
sobres activos de la cuenta del ingreso, con cuota pendiente y no "pagados". Orden: `emergency`, con fecha (la más
cercana primero), sin fecha. `items` va vacío si no hay nada que aportar o si la transacción no es un ingreso del mes
en curso con categoría de ingreso. `404` si la transacción es ajena o no existe.

### `POST /api/v1/funds/split` (Fase 47)

Body `{transaction_id, items: [{fund_id, amount}]}` (1-100 sobres, sin repetir, `amount` > 0). Crea un aporte por sobre,
todos o ninguno, y responde `204`. No mueve la cuenta ni guarda el ingreso en las entradas. Header opcional
`Idempotency-Key`: repetir la clave con el mismo reparto da `204` sin aportar otra vez; con otros montos, `409`. Errores:
`422` si la transacción no se puede repartir, si la suma supera el ingreso o si un sobre es de otra cuenta; `404`
transacción o sobre ajenos; `409` sobre archivado.

### `GET /api/v1/funds/{fund_id}` → `FundDetailResponse`

### `PUT /api/v1/funds/{fund_id}`

Parcial (solo lo enviado cambia): `name`, `account_id` (misma moneda, si no `422`; un `emergency` tampoco admite una cuenta `credit`, `422`); con gastos pagados con el sobre aún vivos es `409`: desvincúlalos o bórralos antes de moverlo, `target_amount` /
`target_months` (lo enviado reemplaza a la alternativa; `target_months` solo en `emergency`),
`target_date` (`null` la quita salvo en `annual_expense`, donde es `422`; una fecha nueva no puede ser
pasada), `monthly_contribution` (`null` lo quita; `422` si el sobre queda con fecha y aporte a la vez: manda ambos campos para cambiar de uno a otro). Un `annual_expense` legado sin fecha sigue siendo editable en otros campos. No cambia `kind` ni
moneda.

### `POST /api/v1/funds/{fund_id}/contributions` y `/withdrawals`

Body `{amount, note?}` (`amount` > 0; `note` ≤ 200). Devuelve la `FundEntryResponse` creada (aporte con
`amount > 0`, retiro con `amount < 0`). Toman un row-lock sobre el sobre. Errores: `422` si el retiro excede
el saldo del sobre, `409` si el sobre está archivado. Un aporte **puede** superar la meta o el saldo libre de
la cuenta (no se bloquea). Header opcional `Idempotency-Key` (Fase 53, máx. 255), única por usuario: repetirla con los
mismos datos devuelve el movimiento original sin crear otro; con otro sobre, tipo, monto o nota, `409`.

### `POST /api/v1/funds/{fund_id}/archive` y `/unarchive`

Archivar exige saldo `0` (`409` "Retira el saldo del sobre antes de archivarlo."). Desarchivar un `emergency` cuya
cuenta ya es `credit` da `422` (QA-066). Idempotente. Se
conserva para guardar el historial de sobres cumplidos.

### `DELETE /api/v1/funds/{fund_id}` → `204` (Ajuste A1)

Borra el sobre **y sus movimientos**, activo o archivado y con cualquier saldo. Toma `FOR UPDATE` del sobre
como primera consulta; entradas y sobre se borran en la misma transacción. El saldo vuelve al disponible
real (el sobre deja de contar en `committed`); `Account.balance` no cambia. Sobre ajeno o inexistente →
`404`. Un aporte/retiro concurrente que espera el lock responde `404` (sin entradas huérfanas).
Fase 36: **se permite aunque tenga gastos enlazados**: las transacciones quedan intactas (`Account.balance`
y totales no cambian), solo pierden la marca de "planeado". `GET /funds/{id}` (y la lista) devuelven
`linked_expenses_count`/`linked_expenses_total` para avisar antes de borrar; archivar conserva el historial.

## Recurrentes (Fase 37)

Una **regla recurrente** propone una transacción cada vez que vence una ocurrencia; el dueño la confirma o la
salta (nada se registra solo). No hay job: las pendientes se calculan bajo demanda desde `next_date`. Spec:
`docs/specs/fase_37_spec.md`. Todo requiere autenticación (cookie o API key); una regla ajena o inexistente
responde `404` ("La regla recurrente no existe o no tienes permisos."). Las rutas fijas (`/pending`,
`/calendar`, `/suggestions`) van antes de `/{rule_id}`. Las fechas son **días de calendario** `YYYY-MM-DD` en
la zona del usuario, no instantes.

### `RecurringResponse`

`id`, `name`, `type` (`income` | `expense`), `amount`, `currency` (la de su cuenta; `null` si la cuenta se
borró), `account_id`, `category_id`, `frequency` (`weekly` | `monthly` | `yearly`), `start_date` (ancla del
calendario), `next_date` (próxima ocurrencia **no resuelta**), `status` (`active` | `paused`),
`monthly_equivalent` (semanal `amount x 52 / 12`, mensual `amount`, anual `amount / 12`; 2 decimales
`ROUND_HALF_UP`), `is_annual` (`frequency = yearly`), `is_due` (activa, con cuenta y categoría vivas y `next_date <= hoy`),
`can_link` (Fase 52: vigente y `next_date` a más tardar el último día del mes en curso; se puede dar por pagada con un movimiento existente),
`resume_discards` (Fase 59: ocurrencias vencidas antes de hoy que se descartan al reanudarla; `0` si está activa),
`account_missing`, `category_missing` (defensa: la cuenta/categoría se borró por otra vía; la regla no propone ni proyecta, y
`confirm` responde `404`; `DELETE /accounts/{id}` y `DELETE /categories/{id}` dan `409` mientras haya reglas que las usen), `created_at`.

### `GET /api/v1/recurring/`

Todas las reglas del usuario (activas y pausadas), ordenadas por `next_date`.

### `POST /api/v1/recurring/` → `RecurringResponse`

Body: `name` (1-100, recortado), `type`, `amount` (> 0, 2 decimales, 14 dígitos), `account_id`, `category_id`,
`frequency`, `start_date`, `fund_id?` (Fase 46: sobre con el que se paga), `source_name?` (1-100, Fase 59: nombre de la sugerencia aceptada;
sin él se guarda `name`. No se devuelve ni se edita: en el `PUT` es `422`). `next_date` arranca igual a `start_date`. La moneda es la de la cuenta. La
categoría puede ser de cualquier tipo (reembolsos cruzados, Fase 31). Errores: `404` cuenta ajena/borrada o
categoría ajena/borrada; `422` monto inválido, `start_date` anterior a un año atrás (o a más de 10 años en el
futuro), esquema inválido, o tope de **100 reglas por usuario**. Con `fund_id`: `404` sobre ajeno, `409` archivado,
`422` en una regla de ingreso o si el sobre es de otra cuenta.

### `PUT /api/v1/recurring/{rule_id}` → `RecurringResponse`

Parcial: `name`, `amount`, `account_id`, `category_id`, `status`, `fund_id` (ausente lo conserva, `null` lo quita;
mismos errores que al crear). Mover a otra cuenta una regla con sobre exige cambiar o quitar el sobre (`422`). **`frequency`, `start_date` y `type` no se
editan: enviarlos es `422`** (borrar y recrear). `account_id` solo puede cambiar a una cuenta de la **misma moneda** (`422` si no).
Reanudar (`paused` → `active`) mueve `next_date` a la primera ocurrencia `>= hoy` (no se acumulan las de la
pausa; cuántas se descartan viene antes en `resume_discards`); pausar no toca `next_date`.

### `DELETE /api/v1/recurring/{rule_id}` → `204`

Borrado real. Las transacciones ya confirmadas o enlazadas no se tocan; solo pierden el vínculo con la regla. Toma `FOR UPDATE`
de la regla: un `confirm` concurrente que espera el lock responde `404`.

### `GET /api/v1/recurring/pending` → `PendingOccurrenceResponse[]`

Ocurrencias vencidas (`<= hoy` en la zona del usuario) de las reglas **activas** con cuenta y categoría vivas,
hasta **12 por regla**, de la más antigua a la más nueva. Cada ítem: `rule_id`, `name`, `type`, `amount`,
`currency`, `account_id`, `category_id`, `frequency`, `occurrence_date`, `is_next` (solo la primera de cada
regla se puede confirmar o saltar).

### `POST /api/v1/recurring/{rule_id}/confirm` → `TransactionResponse`

Body `{occurrence_date, amount?}` (`amount` opcional > 0; por defecto el de la regla). Crea una transacción
normal (`description` = nombre de la regla, moneda de la cuenta, sin `payment_method`; `date` =
hora real si la ocurrencia es hoy, si no las 12:00 locales de ese día), mueve `Account.balance` con el mismo
delta que `POST /transactions`, avanza `next_date` y, si es gasto, evalúa las alertas de presupuesto. Una sola
transacción SQL. Errores: `409` si `occurrence_date != next_date` (se resuelve en orden), si todavía no vence
o si la regla está pausada; `404` regla ajena, cuenta o categoría borradas; `422` monto o fecha inválidos o
saldo fuera de rango. Si la regla tiene un sobre activo, el gasto queda enlazado a él por `min(monto, saldo)` y la
respuesta trae `fund_id`/`fund_applied_amount`; con el sobre archivado o en 0 se registra sin enlace (Fase 46).
Dos confirmaciones concurrentes de la misma ocurrencia: una `200`, el resto `409`.

### `POST /api/v1/recurring/{rule_id}/skip` → `RecurringResponse`

Body `{occurrence_date}`. Avanza `next_date` sin registrar nada. Mismos `409` que `confirm`.

### `GET /api/v1/recurring/match/{transaction_id}` → `PaymentMatchResponse | null` (Fase 52)

La regla cuya próxima ocurrencia parece pagar ese movimiento: mismo tipo, cuenta y categoría, monto a ±25 % y fecha a
10 días o menos (3 si es semanal). Solo ocurrencias que vencen hasta fin de mes. Con varias, la de monto más cercano.
`null` si no hay ninguna o si el movimiento ya está enlazado. Trae `rule_id`, `name`, `type`, `amount`, `currency`,
`occurrence_date`, `fund_name` (sobre activo de la regla o `null`), `transaction_id`, `transaction_amount`,
`transaction_date`, `transaction_description` y `paid_with_fund`. `404` movimiento ajeno o borrado.

### `GET /api/v1/recurring/{rule_id}/payment-candidates` → `PaymentCandidatesResponse` (Fase 52)

Los mismos campos de la ocurrencia más `items`: hasta 100 movimientos sin enlazar, del mismo tipo y moneda, desde el
primer día del mes de la ocurrencia (o antes, si cabe en la tolerancia de fecha). Cada uno: `id`, `amount`, `date`,
`description`, `account_name`, `category_name`, `is_match` (cumple los criterios de `match`; van primero) y
`paid_with_fund`. `409` si la regla está pausada o no vence este mes.

### `POST /api/v1/recurring/{rule_id}/link` → `RecurringResponse` (Fase 52)

Body `{occurrence_date, transaction_id}`. Da por resuelta la ocurrencia con un movimiento existente: guarda el vínculo y
avanza `next_date`. No crea transacción ni toca saldos, sobres o el monto de la regla. `404` regla o movimiento ajeno;
`409` si `occurrence_date != next_date`, si la regla está pausada o no vence este mes, o si el movimiento ya está
enlazado; `422` si no coinciden el tipo o la moneda.

### `GET /api/v1/recurring/calendar` → `CalendarResponse`

`{months: [{month: "YYYY-MM", items: [{rule_id, name, type, amount, currency, date, is_annual,
is_overdue}], totals: [{currency, income, expense, net}]}], monthly_commitment: [{currency, amount}]}`.
Siempre **12 meses** calendario (el actual + 11) en la zona del usuario, aunque estén vacíos. Solo reglas
activas con cuenta y categoría vivas. Las ocurrencias de meses anteriores al actual no entran (están en
`pending`); las del mes actual anteriores a hoy sí, con `is_overdue = true` (una que cae hoy es `false`). `monthly_commitment` = suma de
`monthly_equivalent` de las reglas **de gasto** por moneda; es informativo (no alimenta `free_to_spend` ni
el flujo).

### `GET /api/v1/recurring/suggestions` → `SuggestionResponse[]`

Cargos anuales detectados en los gastos de los últimos 26 meses (agrupa por cuenta + descripción normalizada
+ moneda; ignora transacciones sin descripción; candidato = pareja consecutiva separada 350-380 días y monto
de la última dentro de +-20 % del anterior; se descarta si ya hay una regla de cualquier estado en la misma
cuenta con el mismo nombre normalizado, o que salió de ese cargo aunque se haya renombrado (`source_name`, Fase 59), si el último cargo lo pagó una regla que aún existe, si la última tiene más de 13 meses o si su próxima fecha cae a más
de 12 meses). La descripción se compara recortada a 100 caracteres, como el nombre de la regla. Cada ítem: `name`, `account_id`, `category_id`, `currency`, `amount` (el último),
`last_date`, `suggested_start_date` (última + 1 año), `occurrences`. No hay endpoint de "aceptar": el
frontend prellena `POST /recurring/` con `frequency = yearly`. Sin descartes persistidos.

## CDT (Fase 38)

Módulo aislado por defecto (`app/services/cdt.py`): sin vínculo no toca cuentas ni transacciones. Desde la
Fase 39 se puede vincular de forma **opcional** a cuentas (`source_account_id` al crear/editar, `account_id`
al redimir) mediante transferencias (ver `/transfers`). Fechas = días
`YYYY-MM-DD` en la zona del usuario. Todos requieren auth; las mutaciones pasan por CSRF.

### `GET /api/v1/cdts/?status=active|redeemed` → `{ items: CdtResponse[], totals: CdtTotals[] }`

Sin `status`: todos (vigentes por `maturity_on` ascendente, luego redimidos por `redeemed_on` descendente).
`status` inválido → `422`. `totals` es por moneda (preferida primero) y **solo de los vigentes**:
`currency`, `principal`, `accrued_interest`, `current_value` (capital + interés) y `maturity_value`.

`CdtResponse`: `id`, `name`, `currency`, `principal`, `rate_ea` (puntos porcentuales; `11.5` = 11,5 % E.A.),
`opened_on`, `maturity_on`, `status` (`active|redeemed`), `redeemed_on`, `final_amount`, `realized_interest`
(`final_amount − principal`, solo redimidos), `term_days`, `elapsed_days`, `accrued_interest`, `current_value`,
`maturity_interest`, `maturity_value`, `days_to_maturity` (negativo si ya venció; `null` si está redimido),
`alert` (`ok` | `due_soon` si faltan 1-15 días | `matured` si vence hoy o ya venció y sigue vigente; un redimido
siempre es `ok`), `created_at`, y (Fase 39) `source_account_id` / `source_transfer_id` (cuenta y transferencia
de constitución) y `redeem_account_id` / `redeem_transfer_id` (cuenta y transferencia de redención); todos
`null` si el CDT no está vinculado. `income_transaction_id` (Fase 54): su ingreso "Rendimientos", o `null`. Interés: E.A. compuesto, base 365, **bruto** (sin retención ni GMF), acotado
al plazo. De un CDT redimido, `elapsed_days` y `accrued_interest` se congelan en `redeemed_on` y
`current_value` es `final_amount`.

### `POST /api/v1/cdts/` → `CdtResponse`

Body: `name` (1-100), `currency` (`^[A-Z]{3}$`, default `COP`), `principal` (`> 0`, 2 decimales), `rate_ea`
(`0 < x <= 100`, hasta 4 decimales), `opened_on`, `maturity_on`, `source_account_id?` (Fase 39, D12: crea la transferencia de constitución
cuenta -> CDT en `opened_on`; la cuenta debe ser de la moneda del CDT, `422` si no; otro usuario o inexistente
-> `404`). `422`: `maturity_on <= opened_on`, plazo
> 10 años, `opened_on` fuera de [hoy − 10 años, hoy + 1 año], montos/tasa inválidos, más de 50 CDT.

### `PUT /api/v1/cdts/{id}` → `CdtResponse`

Parcial (`name`, `currency`, `principal`, `rate_ea`, `opened_on`, `maturity_on`, `source_account_id`); con
transferencia de constitución, cambiar capital, apertura, moneda o cuenta de origen la actualiza y reajusta los
saldos en la misma transacción; enviar `source_account_id` en un CDT sin vínculo lo vincula (no se puede
desvincular). Moneda de la cuenta distinta a la del CDT -> `422`. Campo desconocido o `null`
explícito → `422`. Solo vigentes: uno redimido → `409`. Otro usuario o inexistente → `404`.

### `POST /api/v1/cdts/{id}/redeem` → `CdtResponse`

Body opcional `{ redeemed_on?, final_amount?, account_id? }` (`extra="forbid"`). Defaults: hoy y capital +
interés causado a esa fecha. `redeemed_on` futura, anterior a `opened_on` o **anterior a `maturity_on`** (no se redime
antes del vencimiento; también aplica al defecto "hoy") → `422`; ya redimido → `409` (toma
`FOR UPDATE`). **Sin `account_id` no crea transacción ni mueve saldos** (como en la Fase 38). **Con
`account_id`** (Fase 39, D11): crea la transferencia de redención por el **capital** (CDT -> cuenta) y, si
`final_amount > principal`, un ingreso (`Transaction` `income`) por `final_amount − principal` en esa cuenta,
categoría base **"Rendimientos"**, fechado en `redeemed_on`, que cuenta como flujo. La cuenta debe ser de la
moneda del CDT (`422`); `final_amount < principal` con cuenta -> `422` (la pérdida se registra a mano); cuenta
ajena o inexistente -> `404`.

### `GET /api/v1/cdts/{id}/undo-redeem` → `CdtUndoPreview` (Fase 54)

Qué pasaría al deshacer la redención, sin cambiar nada: `account_id`, `account_name`, `currency`, `amount` (lo que sale de la
cuenta: capital más el interés enlazado), `balance_after` y `unlinked_interest` (ingreso que no está enlazado y no se
tocaría, o `null`). Redimido sin cuenta: `amount = 0` y el resto `null`. `409` si no está redimido; `404` ajeno.

### `POST /api/v1/cdts/{id}/undo-redeem` → `CdtResponse` (Fase 54)

Vuelve el CDT a `active` y borra la transferencia de redención y el ingreso enlazado, revirtiendo la cuenta. Se permite
aunque quede en negativo. Mismos errores que la previa; dos a la vez: una `200` y una `409`.

### `DELETE /api/v1/cdts/{id}` → `204`

Borra la fila. Un CDT **vigente** con transferencia de constitución la borra y devuelve el capital a la cuenta
en la misma transacción. Un CDT **redimido con transferencias vinculadas** -> `409` (son historia real;
deshaz antes la redención). Un CDT sin vínculo se borra en cualquier estado, sin tocar nada más.

## Transferencias (Fase 39)

Mueven saldo entre cuentas propias (o entre una cuenta y un CDT, ver arriba). **No son flujo**: no crean
`Transaction` y ningún KPI, dona, Analítica, presupuesto, alerta ni resumen semanal las cuenta. Todos los
endpoints requieren auth; las mutaciones pasan por CSRF. Montos `Decimal`, fechas como en `/transactions`
(`YYYY-MM-DD` en la zona del usuario o datetime).

`TransferResponse`: `id`, `from_account_id`, `to_account_id`, `cdt_id`, `cdt_name`, `amount_out`,
`currency_out`, `amount_in`, `currency_in`, `exchange_rate` (derivada, COP por 1 unidad de la moneda extranjera;
`null` si es de una sola moneda o sin COP; 4 decimales), `date`, `description`, `created_at`, `updated_at`,
`warnings`. Las transferencias con `cdt_id` tienen solo una cuenta (la otra es `null`).

### `GET /api/v1/transfers/` → `PaginatedResponse<TransferResponse>`

Query: `skip` (>= 0), `limit` (1-1000, default 100), `account_id` (origen **o** destino), `start_date`,
`end_date` (rango semiabierto en la zona del usuario; inicio > fin -> `400`). Orden `date` desc, `id` desc.

### `POST /api/v1/transfers/` → `TransferResponse`

Body (`extra="forbid"`): `from_account_id`, `to_account_id` (distintas, si no `422` con `detail` string), `amount_out` (`> 0`),
`amount_in?`, `exchange_rate?`, `date?`, `description?` (<= 500). Las monedas no se envían: salen de las
cuentas. Misma moneda: entra lo que sale (`amount_in` ausente o igual; `exchange_rate` -> `422`). Monedas
distintas: exactamente uno de `amount_in` / `exchange_rate` (`422`); la tasa es siempre COP por 1 unidad
extranjera, solo aplica a pares con COP (sin COP se exige `amount_in`), redondeo `ROUND_HALF_UP` a centavo
(`422` si el monto de entrada da 0 o excede el máximo). Cuentas ajenas, borradas o inexistentes -> `404`;
desborde de saldo `Numeric(14,2)` -> `422`. Las cuentas `credit` se permiten sin reglas especiales.

Header opcional `Idempotency-Key` (Fase 58, máx. 255), única por usuario: repetirla con el mismo body devuelve la transferencia
original como esté hoy, sin mover saldos; con otro body, `409`. Borrar la transferencia libera la clave.

`warnings` (D6): lista, vacía si no aplica. Si tras la operación el saldo de la cuenta **de origen** queda
por debajo de lo comprometido en sus sobres activos, trae `{ code: "BELOW_COMMITTED", account_id, currency,
committed, balance_after }`. Solo informa; nunca bloquea. `GET` siempre devuelve `warnings: []`.

### `GET /api/v1/transfers/{id}` → `TransferResponse`

Otro usuario o inexistente -> `404`.

### `PUT /api/v1/transfers/{id}` → `TransferResponse`

Reemplazo completo de cuentas y montos (mismo body y validaciones que `POST`). `date` ausente o `null`
conserva la fecha; `description` ausente conserva, `null` explícito la limpia. Revierte el efecto anterior y
aplica el nuevo con lock de ambas cuentas en orden de id. Devuelve `warnings`. Una transferencia de un CDT
(`cdt_id` no nulo) -> `409` (se administra desde el CDT).

### `DELETE /api/v1/transfers/{id}` → `204`

Borrado real; revierte los saldos. `409` si pertenece a un CDT; `404` si no existe.

## Movimientos (Fase 39)

### `GET /api/v1/movements/` → `MovementsResponse`

Feed unificado de transacciones (no eliminadas) y transferencias, paginado y ordenado en la base de datos por
`date` desc, `id` desc. Respuesta `{ items, total, page, page_size }`; cada ítem trae `kind`:
`"transaction"` (campos de `TransactionResponse`, incluidos los de sobre) o `"transfer"` (campos de
`TransferResponse`). Query: `skip`, `limit` (1-1000, default 100), `account_id` (una transferencia aparece si
la cuenta es origen o destino), `category_id` (repetible, `?category_id=3&category_id=7`: cualquiera de ellas, Fase 46), `type` (`income|expense`), `search` (<= 100), `start_date`,
`end_date`, `include_transfers` (default `true`). `category_id`, `type` y `search` **excluyen** las
transferencias. Los totales/KPI no salen de este endpoint.

## Dashboard

### `GET /api/v1/dashboard/summary`

Devuelve el resumen financiero del mes consultado, por defecto el **mes actual**. Las monedas
se ordenan por la moneda preferida del usuario primero.

Parámetros (Fase 29, ambos o ninguno):

- `year` (opcional): año del mes a consultar.
- `month` (opcional): mes a consultar, `1..12`.

Sin ninguno de los dos el período es el mes actual y los valores de los campos preexistentes
son los mismos que antes de la Fase 29 (lo único nuevo son los tres campos agregados más
abajo). La resolución del período y el acotado del rango viven en `app/core/periods.py`
(`resolver_mes` y `rango_mes`) y desde la Fase 34 son en la **zona horaria del usuario**
(`User.timezone`), no UTC: el "mes actual", el "mes futuro" que se rechaza y los límites del mes
son los de esa zona. El rango es
semiabierto `[inicio, fin)` — el límite superior es el final de hoy en el mes en curso (QA-057) y el primer
instante del mes siguiente, **exclusivo**, en uno ya cerrado (Fase 31, Decisión B6 — antes era
"hasta el último día a las 23:59:59", y un movimiento del último segundo del mes, con fracción,
quedaba afuera). Ese techo evita que una transacción con fecha de mañana o posterior
cuente como gasto del mes en este endpoint pero no en `category-distribution` /
`cashflow-series`, que sí acotan a `hoy` (Fase 11 §11.4, Fase 17 §17.1.3).

Errores esperados:

- `422` de dominio — `{"detail": "<mensaje>"}`, con `detail` como string:
  - "Se deben enviar `year` y `month`, o ninguno." si viene solo uno de los dos.
  - "`month` debe ser un número entre 1 y 12." si `month` está fuera de rango.
  - "`year` debe ser un año entre 1 y 9999." si `year` está fuera de rango — el piso no es
    cosmético: sin él, `datetime(0, …)` del cálculo del rango lanzaría `ValueError` y el
    cliente vería un `500`.
  - "No se puede consultar un mes futuro." si `(year, month)` es posterior al mes actual del
    servidor.
- `422` de FastAPI — `{"detail": [ ... ]}`, con `detail` como **lista** de errores por campo,
  si `year` o `month` no son enteros (`?year=abc`). Es la primera validación de este archivo
  que usa la 422 de dominio de `app/core/exceptions.py`: las dos formas conviven y conviene
  distinguirlas al parsear la respuesta.

Devuelve (`DashboardSummary`):

- `balances`: array de `{currency, total}` — saldo **actual** (stock) de las cuentas por
  moneda. No depende del mes consultado: no es un saldo histórico ni una foto del mes pedido.
- `monthly_income_by_currency`: array de `{currency, total}` — ingresos del mes por moneda.
- `monthly_expense_by_currency`: array de `{currency, total}` — gastos del mes por moneda.
- `planned_expense` (Fase 36): array de `{currency, total}` — de ese gasto del mes, lo **planeado**
  (pagado con un sobre): suma del monto **total** de las transacciones enlazadas, mismo universo de
  cuentas y mismo rango que `monthly_expense_by_currency`. Es un **desglose**: no resta ni cambia
  ninguna otra cifra (`monthly_flow_balance`, presupuestos y Analítica cuentan el gasto completo).
  Una moneda sin gasto planeado no aparece (`[]` si no hay ninguno).
- `savings_rate` (Fase 47, número | `null`): `monthly_flow_balance / ingresos × 100` a un decimal, en la moneda
  preferida y con las mismas cuentas. `null` si el mes no tiene ingresos; puede ser negativo.
- `monthly_flow_balance` (Fase 11 §11.3, Fase 29, reescrito en Fase 31 — Decisión B9, Q9):
  **siempre** ingresos reales registrados menos gastos reales, en la moneda preferida, del
  período consultado — igual en el mes en curso que en un mes ya cerrado. **Nunca es `null`**:
  sin filas vale `0.00`, y puede ser negativo (a principio de mes, antes de cobrar — es un dato,
  no un error). `User.monthly_income` (el ingreso declarado) **no participa de este cálculo**:
  es una referencia visual que el frontend muestra junto a `monthly_income_by_currency`, sin
  ningún cómputo detrás. Los montos en otras monedas se ignoran, no se convierten — misma
  limitación de "una moneda a la vez" documentada para `cashflow-series` y
  `category-distribution`.
- `monthly_flow_basis`: **obsoleto** (`deprecated: true` en OpenAPI) desde Fase 31 — siempre
  vale `"actual"`. Antes de esa fase tenía dos bases (`"declared"` en el mes en curso,
  `"actual"` en uno cerrado) y el cliente lo usaba para rotular de cuál se trataba; ya no hace
  falta, pero el campo se conserva sin default (un cliente que lo siga leyendo ve siempre
  `"actual"`, nunca un campo ausente).
- `first_transaction_month` (Fase 29): mes `"YYYY-MM"` (en la zona del usuario, Fase 34) de la transacción más antigua del
  usuario, o `null` si no tiene ninguna. Va sobre **todas** las cuentas y respeta el borrado lógico. Es
  el límite inferior de la navegación por mes del frontend.
- `expense_currencies` (Fase 29): monedas distintas con gasto (`type == "expense"`) en el mes
  consultado, sobre **todas** las cuentas, con la preferida primero y el resto alfabético.
  Son las mismas monedas de `monthly_expense_by_currency`; alimenta el selector de moneda del
  frontend, que filtra las barras de `category-distribution`. La preferida **no** se agrega
  si no tiene gasto en el mes.

- `accounts_total`, `committed`, `free_to_spend` (Fase 35, **disponible real**): tres arrays de
  `{currency, total}` con la **misma lista de monedas** (unión de las monedas de cuentas y de
  sobres, preferida primero). `accounts_total` = Σ saldo de **todas** las cuentas, `committed` = Σ saldos de los sobres **activos** y `free_to_spend` =
  `accounts_total − committed`. **Pueden ser negativos** (`free_to_spend < 0` = estás usando
  dinero apartado; el backend no bloquea nada). Son una foto de **hoy**: no dependen de
  `year`/`month`. Sin conversión entre monedas. `balances` no cambia.
- `pending_recurring`, `free_this_month` (Fase 46, **libre este mes**): dos arrays con las mismas monedas y orden que
  `free_to_spend`. `pending_recurring` = ocurrencias sin resolver de las reglas de **gasto** activas hasta fin de mes
  (zona del usuario), incluidas todas las vencidas; lo que se paga con un sobre activo cuenta solo por lo que le falte
  al sobre. `free_this_month = free_to_spend − pending_recurring`; puede ser negativo. Foto de **hoy**.
- `cdt_total`, `net_worth` (Fase 38, **patrimonio total**): dos arrays de `{currency, total}` con la
  misma lista de monedas que `accounts_total` (unión con las monedas de los CDT vigentes, preferida
  primero). `cdt_total` = Σ (capital + interés causado a hoy) de los CDT **vigentes**; `net_worth` =
  `accounts_total + cdt_total`. Foto de hoy (ignoran `year`/`month`). **No alteran** `free_to_spend`,
  `committed` ni `balances`: el CDT no es dinero disponible.

Universo de cuentas: **todas** las del usuario, en todos los campos, igual que
`category-distribution` y `budgets-progress`. `highlighted` no filtra nada (hasta 2026-12-23
`balances` y los agregados del mes sumaban solo las destacadas).

### `GET /api/v1/dashboard/budgets-progress`

Devuelve el progreso de los presupuestos del mes consultado, por defecto el mes actual, con:

- `budget_id`
- `category_id` (Fase 40, D9; aditivo: la vista de categoría busca su presupuesto por id y moneda; también en meses pasados)
- `category_name`
- `category_icon` (string | null, Fase 24 §24.4)
- `amount_limit`
- `spent` — lo que consume el presupuesto: el gasto **sin** lo que cubrieron los sobres (Fase 53)
- `fund_covered` (Fase 53) — lo que pagaron los sobres; fuera de `spent`, `remaining` y `percentage`
- `remaining` (Fase 45, aditivo) — `amount_limit - spent`; negativo si el gasto pasó del límite
- `percentage`
- `currency` — moneda del presupuesto (`Budget.currency`); `spent` solo suma los gastos
  de esa misma moneda (Fase 11 §11.1)

Parámetros:

- `year` / `month` (opcionales, Fase 29): mismo contrato y mismos `422` que
  `GET /api/v1/dashboard/summary` — ambos o ninguno, sin ninguno es el mes actual.
- `currency` (opcional, Fase 17 §17.2.3): si se pasa, solo devuelve los presupuestos de esa
  moneda. **Solo filtra filas — no recalcula `spent`**: cada fila filtrada conserva el
  mismo `spent` (agregado de todas las cuentas del usuario en esa moneda) que sin el
  filtro (Decisión P4 del spec de Fase 17).

Filtra por `Budget.month`/`Budget.year` del período resuelto y calcula `spent` con ese mismo
período, no con el mes en curso: en un mes cerrado el gasto es el de ese mes completo, sin el
techo de "hoy" que sí aplica al mes actual. `spent` se calcula sobre **todas** las cuentas del
usuario (no solo las destacadas) y con el mismo criterio que el motor de alertas
(`app/core/budget_alerts.spent_por_categoria_y_moneda`) — "cuánto gasté" no puede divergir
entre la vista y el aviso.

Antes de calcular, genera las filas de presupuestos recurrentes pendientes del período —
**solo si ese período es el mes actual** (Fase 29). Por eso los presupuestos del mes en curso
"reaparecen" solos al entrar al dashboard, y mirar un mes pasado muestra los presupuestos que
existían, sin filas retroactivas creadas por la plantilla recurrente. Ver "Generación de
presupuestos recurrentes" abajo.

Errores esperados:

- Los mismos `422` de período de `GET /api/v1/dashboard/summary`.

### Generación de presupuestos recurrentes

La generación perezosa de filas a partir de la plantilla `is_recurring` (Fase 8 §3) solo crea filas del mes actual o de
uno posterior, en la zona del usuario; en un mes cerrado no hace nada (Fase 57). La disparan:

- `GET /api/v1/dashboard/budgets-progress`, para el período pedido.
- `GET /api/v1/budgets/?month=&year=`, para el período pedido.
- El motor de alertas (`app/core/budget_alerts.evaluate_budget_thresholds_for_category`), para el mes de la fecha del
  gasto, y cada hora para el mes en curso.

### `GET /api/v1/dashboard/cashflow-series` (actualizado Fase 30)

Devuelve una serie temporal de flujo de caja agrupada por día o por mes, **más los totales
del período calculados por el backend**. El frontend ya no suma en cliente (Q6).

Parámetros:

- `start_date`, `end_date` (Fase 34, B7): cada extremo acepta **dos formatos con el mismo nombre**:
  - **solo-día** `YYYY-MM-DD` → se interpreta en la **zona horaria del usuario** (`User.timezone`):
    `start_date` = 00:00 local de ese día; `end_date` incluye **todo** ese día (hasta las 00:00
    local del día siguiente, exclusivo). Es el formato que debe usar el frontend.
  - **datetime ISO 8601 completo** (`2026-03-10T05:00:00Z`) → instante tal cual; un `end_date`
    datetime es **inclusivo** (`<=`), igual que antes de la Fase 34 (clientes curl / API key). Un
    datetime sin zona se lee como UTC.
  Un valor ilegible → `422` de dominio con `detail` string.
- `period`: `day | month`
- `currency` (opcional): moneda a filtrar; por defecto la preferida del usuario. La serie
  nunca mezcla monedas — se filtra por una sola, no se agrupa (Fase 11 §11.1).
- `account_id` (opcional, corrección UX post-Fase 19): filtra a las transacciones de una
  sola cuenta — mismo contrato que en `category-distribution` (ortogonal a `currency`,
  `404` si la cuenta no existe o no pertenece al usuario autenticado). Agregado para que
  Analítica pueda mostrar el flujo de una cuenta específica en vez de solo la agregada.
- `exclude_category_id` (opcional, repetible, Fase 61): categorías que no cuentan. Quita todos sus movimientos, gastos e
  ingresos, de los buckets y de cada total. Un id inexistente o ajeno no filtra nada.

Salida (`CashflowSeries`):

- `buckets`: array de `{date_label, income, expense, net}` (`net = income - expense` del bucket, Fase 42; campo aditivo) — misma forma y orden que la lista
  anterior, para compatibilidad con el gráfico de barras.
- `total_income`: suma de `income` de todos los buckets (Decimal serializado como string).
- `total_expense`: suma de `expense` de todos los buckets (Decimal serializado como string).
- `planned_expense` (Fase 36): parte de `total_expense` pagada con un sobre (monto total de las
  transacciones enlazadas, mismos filtros). Desglose: no altera `total_expense` ni `net`; `"0.00"` si no hay.
- `net`: `total_income - total_expense` (Decimal serializado como string).
- `savings_rate` (Fase 49, número | `null`): `net / total_income × 100` a un decimal, con los mismos filtros. `null` sin
  ingresos; puede ser negativo. Misma definición que en `/dashboard/summary`.

**Zona del bucket (Fase 34, B8c):** en Postgres cada `date_label` (`YYYY-MM-DD` o `YYYY-MM`) es el
día/mes **en la zona del usuario** (`AT TIME ZONE`), así que un gasto de las 22:00 locales no cae
en el día siguiente. En el modo SQLite offline de desarrollo el bucket sigue siendo **solo UTC**.

Un rango sin transacciones responde `buckets: []`, los totales en `"0.00"` (nunca `null`) y `savings_rate: null`.

### `GET /api/v1/dashboard/category-distribution`

Devuelve la distribución por categoría en un rango de fechas.

Parámetros:

- `start_date`, `end_date` (Fase 34, B7): cada extremo acepta **dos formatos con el mismo nombre**:
  - **solo-día** `YYYY-MM-DD` → se interpreta en la **zona horaria del usuario** (`User.timezone`):
    `start_date` = 00:00 local de ese día; `end_date` incluye **todo** ese día (hasta las 00:00
    local del día siguiente, exclusivo). Es el formato que debe usar el frontend.
  - **datetime ISO 8601 completo** (`2026-03-10T05:00:00Z`) → instante tal cual; un `end_date`
    datetime es **inclusivo** (`<=`), igual que antes de la Fase 34 (clientes curl / API key). Un
    datetime sin zona se lee como UTC.
  Un valor ilegible → `422` de dominio con `detail` string.
- `type` (opcional, default `"expense"`): `income | expense`
- `neto` (opcional, default `false`): si es `true`, calcula gasto neto (`SUM(expense) - SUM(income)`) por categoría. Ignora el parámetro `type`. Solo devuelve categorías con neto positivo.
- `currency` (opcional): moneda a filtrar; por defecto la preferida del usuario. Se aplica
  en ambas ramas (`neto=true` y `neto=false`) — los totales nunca mezclan monedas
  (Fase 11 §11.1).
- `account_id` (opcional, Fase 17 §17.1.3): filtra a las transacciones de una sola cuenta,
  aplicado en ambas ramas (`neto=true` y `neto=false`). `currency` y `account_id` son
  ortogonales: pasar `account_id` NO deriva la moneda de la cuenta — si se quieren ambos,
  pasá `currency=account.currency` explícitamente. `404` si la cuenta no existe o no
  pertenece al usuario autenticado.

Salida:

- `category_id`
- `category_name`
- `category_icon` (string | null, Fase 24 §24.4) — ícono de la categoría
  (`Category.icon`, el mismo campo que ya expone `BudgetProgress.category_icon`);
  `null` para categorías sin ícono asignado
- `total` — cuando `neto=true`, representa el gasto neto
- `rest_total` (Fase 45, aditivo) — suma de `total` de las filas que siguen a esta en la respuesta; `0` en la última

### `GET /api/v1/dashboard/category-monthly-average` (Fase 42)

Promedio mensual de **una** categoría sobre los hasta 6 meses calendario completos anteriores al
mes que contiene `period_start` (panel de detalle de Analítica; se pide bajo demanda al abrirlo).

Parámetros:

- `category_id` (requerido): `404` (`CategoryNotFoundError`) si no existe o no es del usuario ni del sistema.
- `period_start` (requerido): día `YYYY-MM-DD` en la zona del usuario, inicio del período visto. Otro
  formato o un día inexistente → `422`.
- `type` (default `expense`): `income | expense`. `neto` (default `false`): mide `expense - income`,
  igual que en `category-distribution` (ignora `type`).
- `currency` (opcional, default la preferida) y `account_id` (opcional, `404` si es ajena): mismo contrato que
  `category-distribution`.

Salida: `{ category_id, average, months }`. `average` es `Decimal` (string, redondeado a 2 decimales half-up) o `null`; `months` es el
divisor (0 a 6). Los meses sin movimientos cuentan 0; con menos de 6 meses de historia se divide entre
los meses desde el del primer movimiento (mínimo 1); sin movimientos previos al mes visto,
`average = null` y `months = 0`. No incluye transferencias. Regla completa en `BUSINESS_RULES.md` (Dashboard).

## Notificaciones (Fase 13 §13.5)

Las notificaciones las escriben el motor de alertas de presupuestos (una transacción de gasto que
cruza el 80 %/100 % del límite de un presupuesto, evaluado sobre el mes de la fecha de esa
transacción, y una reevaluación horaria del mes en curso, Fase 57; ver §13.3 — el mismo motor que genera los presupuestos recurrentes del mes actual o
posterior, ver "Generación de presupuestos recurrentes") y el resumen semanal automático (Fase 14
§14.3, un `weekly_summary` por usuario y semana ISO, desde el lunes 07:00 en su zona o cuando la app
vuelva a estar encendida, Fase 44). Estos endpoints solo
leen/escriben el estado de la bandeja. Auth: `Bearer`, sin rate limiting (mismo criterio que
budgets/dashboard).

### `GET /api/v1/notifications/`

Lista las notificaciones del usuario actual, más recientes primero, con paginación.

Filtros opcionales:

- `skip` (default: 0, validado `ge=0`)
- `limit` (default: 50, validado `ge=1, le=1000`; `limit=0` o negativo → `422`; `limit>1000` → `422`)

Salida (paginada):

- `items`: array de notificaciones con `id`, `type` (`budget_threshold_80` |
  `budget_threshold_100` | `weekly_summary`), `title`, `body`, `budget_id` (nullable),
  `period_key` (nullable, Fase 14 — semana ISO como `"2026-W37"` para
  `weekly_summary`), `read_at` (nullable), `created_at`
- `total`, `page`, `page_size`

### `GET /api/v1/notifications/unread-count`

Conteo de no leídas para el badge de la campana — `{"count": N}`. Query barata
(`COUNT(*) WHERE user_id=? AND read_at IS NULL`, cubierta por el índice compuesto
`ix_notifications_user_id_created_at`).

### `PATCH /api/v1/notifications/{notification_id}/read`

Marca una notificación como leída (`read_at = now()`). Idempotente.

Errores esperados:

- `404` si la notificación no existe o no es del usuario autenticado (nunca `403`, no filtra
  existencia ajena).

### `PATCH /api/v1/notifications/read-all`

Marca todas las no leídas del usuario como leídas. Devuelve el nuevo conteo de no leídas
(siempre `{"count": 0}` tras la acción) — idempotente.

### `DELETE /api/v1/notifications/read` (Fase 13 §13.7)

Elimina todas las notificaciones **ya leídas** del usuario autenticado — las no leídas nunca
se tocan. Devuelve `{"estado": "OK", "mensaje": "Se eliminaron N notificaciones leídas."}`.

> Nota de orden de rutas: esta ruta se registra ANTES de `DELETE /{notification_id}` — es
> literal, no un parámetro, y FastAPI resuelve por orden de declaración.

### `DELETE /api/v1/notifications/{notification_id}` (Fase 13 §13.7)

Elimina una notificación puntual del usuario autenticado.

Errores esperados:

- `404` si la notificación no existe o no es del usuario autenticado (mismo criterio que el
  resto del archivo: nunca `403`).

## Push web (Fase 13 §13.2)

Suscripciones Web Push para avisos de presupuestos. Las claves del servidor se configuran con
`VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` y `VAPID_SUBJECT` (ver `docker-compose.yml` y `.env`).

### `GET /api/v1/push/vapid-public-key`

Devuelve la clave pública VAPID (base64url) que el frontend necesita para crear la suscripción
del navegador. Endpoint público (sin auth): el `navigator.serviceWorker` lo consulta antes de
tener tokens.

Salida:

- `public_key`

Errores esperados:

- `503` si `VAPID_PUBLIC_KEY` no está configurado en el entorno.

### `POST /api/v1/push/subscribe`

Registra (o actualiza, "upsert" por `endpoint`) la suscripción del navegador del usuario
autenticado.

Entrada:

- `endpoint`: URL asignada por el push service.
- `keys.p256dh` y `keys.auth`: claves base64url que emite el navegador.

Salida: la suscripción con `id`, `endpoint`, `created_at`.

### `DELETE /api/v1/push/subscribe`

Da de baja la suscripción del usuario autenticado. El cuerpo JSON lleva el `endpoint` (el
frontend no guarda el `id` persistido: solo tiene la suscripción que devuelve el navegador).

Entrada:

- `endpoint`

Errores esperados:

- `404` si la suscripción no existe o no pertenece al usuario autenticado.

Cuando un push falla con `404/410 Gone` (el navegador revocó la suscripción), el backend borra
la fila automáticamente al intentar enviar — no requiere acción del cliente.