# Contexto del producto y hechos por fase — Oikos

> Dirección del producto y hechos operativos de cada fase. Salió de `AGENTS.md` el 2026-12-22, que
> conserva solo las reglas que valen siempre. Al cerrar una fase, sus hechos se agregan aquí. La
> historia completa está en `docs/CHANGELOG.md`.

## Dirección del producto

**El 2026-08-22 el proyecto pasó de "app personal de un solo usuario" a producto para
cualquier persona, y el 2026-09-19 volvió atrás.** Oikos no se va a lanzar, promocionar ni
abrir a usuarios externos en el futuro previsible: es una herramienta de finanzas personales
de su único dueño/desarrollador. La vuelta **no** deshace la primera arquitectónicamente: las
migraciones con Alembic, el testing automatizado y el versionado de API siguen en scope porque
hacen el código más fácil de extender, no por un modelo de amenazas multi-usuario. Lo que sí
cambia es la prioridad: **el hardening de seguridad, las features de auth y la resistencia a
abuso dejan de perseguirse activamente.** El baseline entregado hasta la Fase 26 (ver abajo) se
considera suficiente para un solo usuario de confianza en un despliegue personal — no proponer
trabajo nuevo de seguridad/auth salvo que algo esté roto de verdad o el dueño lo pida. Por
defecto, invertir el esfuerzo en features que mejoren el registro y el análisis de gastos. Leer
`docs/ROADMAP.md` (backlog actual) y `docs/CHANGELOG.md` (historia fase a fase) antes de
proponer arquitectura.

El cambio conceptual central de la primera vuelta se mantiene: la app original se basa en
**stock** (las cuentas tienen saldos; el dashboard responde *"¿cuánto tengo?"*). El MVP
construido en las Fases 8-15 se basa en **flujo** (el dashboard responde *"¿cuánto gasté este
mes y cuánto me queda?"*). Ambos conviven — los saldos de cuentas siguen visibles en una vista
secundaria — pero la cifra principal del dashboard es el flujo mensual
(`monthly_income − gastos del mes`).

**Nuevo enfoque (2026-10-17): de "anotar gastos" a "finanzas responsables".** Tras una pausa de
desarrollo, Oikos pasa de registrar y analizar gasto a **planear**: gastos anuales o periódicos,
fondo de emergencia, ahorro, metas, regalos y ropa. Sigue siendo una herramienta personal de un
solo dueño (nada de esto reabre seguridad/auth). Se agrega una **tercera capa** a las dos
existentes: stock (*¿cuánto tengo?*), flujo (*¿cuánto gasté este mes?*) y **compromiso**
(*¿cuánto de lo que tengo ya tiene dueño?*). Su primitiva es el **sobre** (*fund*): dinero
comprometido pero no gastado, una capa de asignación sobre las cuentas (no una cuenta; no toca
`Account.balance` ni `ledger.py`), y de ella sale el **disponible real = saldo de las cuentas −
lo comprometido en sobres**. El flujo sigue siendo la cifra principal del dashboard hasta que un
`/grilling` decida otra cosa. Orden acordado (numeración tentativa): **Fase 35** sobres +
disponible real, **36** gasto contra sobre, **37** recurrentes + calendario de cargos anuales (era
la 35), **38** CDT, **39** transferencias entre cuentas, **40** dashboard navegable y detalle de categoría, **41** `AmountInput` (montos legibles), **42** panel de detalle de Analítica, **43** ajustes de uso diario (dona/flujo recordados, presupuestos), **44** "págate primero", **45** cierre de mes con puntaje (41–43 son molestias de uso diario insertadas el 2026-12-05 y el 2026-12-17; "págate primero" y el cierre de mes se corrieron a 44/45). Regla ya decidida:
el **fondo de emergencia solo cuenta dinero líquido** y el CDT es un módulo aparte, nunca parte del
fondo. **Las Fases 35 a 43 (2026-10-17 a 2026-12-17) están implementadas** y lo demás no; cada feature con su justificación, el diseño base y las
decisiones abiertas están en [docs/VISION_FINANZAS_RESPONSABLES.md](../VISION_FINANZAS_RESPONSABLES.md)
(los nombres de tablas y columnas ahí son propuestas sin verificar contra `models.py`). La Fase 35
original (recurrentes) pasó a la Fase 37; las menciones anteriores a esta fecha son históricas.

## Fases 0–35: historia y zona horaria

**Las Fases 0–35 están completas** (2026-07-06 a 2026-10-17) — ver `docs/CHANGELOG.md` para la
historia completa y `docs/specs/fase_NN_spec.md` para el detalle de implementación de cada
fase. En producción, no solo planeado: el dashboard de flujo, alertas de presupuesto + push
notifications, el resumen semanal, el onboarding de 3 minutos, atajos móviles con API keys,
analytics por cuenta, un sistema de categorías personalizable, email transaccional con marca,
login con Google OAuth, ajustes de cuenta self-service (moneda + baja), una capa de
servicios/schemas/excepciones de dominio (`app/services/ledger.py`, `app/schemas/*`,
`app/core/exceptions.py` — la capa de excepciones cubre todos los routers desde la Fase 28, no
solo un piloto) y sesión en cookies `httpOnly` con protección CSRF (Fase 26). Las Fases 27–28
(2026-09-19) cerraron la última deuda de modularidad abierta — `transactions/page.tsx`
descompuesto en subcomponentes, `DomainError` en todo el repo — a propósito, antes de retomar el
backlog de features (ver `docs/ROADMAP.md`). La Fase 29 (2026-09-26) lo retomó: el dashboard se
navega por mes (`?month=YYYY-MM`, respaldado por `?year=&month=` opcionales en
`GET /dashboard/summary` y `/budgets-progress`), Analytics por semana/mes/año (`?ref=`), y ambos
tienen selector de moneda. La Fase 30 (2026-09-26) alineó `/transactions` a la misma semana
calendario (chip "Esta semana", UTC) y movió los totales KPI de Analytics al servidor:
`GET /dashboard/cashflow-series` ahora devuelve un objeto
`{ buckets, total_income, total_expense, net }`, no una lista. La Fase 31 (2026-09-27) corrigió
los hallazgos del primer QA: `PUT`/`DELETE /transactions` con row-lock, `422` por rango de
montos, rangos de mes semiabiertos, el balance de flujo del dashboard es siempre ingreso real −
gasto real (`monthly_income` es solo una referencia visual), y el override de Docker para dev
queda aislado de producción. La Fase 32 (2026-10-02) movió el default de la suite de tests del
backend a Postgres 16 desechable vía `testcontainers` (SQLite quedó como opt-in explícito), hizo
que el marker `postgres` pasara a ser de aislamiento (`concurrencia`) y agregó una guardia que
corre `alembic check`: editar `models.py` sin migración ahora falla en la suite, no en el `CMD`
de Docker. La Fase 33 (2026-10-04) cerró la tercera pasada de QA (QA-034 a QA-042: resumen semanal
de la semana que cerró, `QueryErrorState` con "Reintentar", confirm de borrado accesible). La
**Fase 34 (2026-10-04) dio a cada usuario una zona horaria guardada**: `User.timezone` (IANA,
default `America/Bogota`, detectada del navegador en el registro por email y Google, editable en
Ajustes con `PATCH /users/me/preferences`, `422` si es inválida) es la única fuente de día, semana
y mes del backend. Toda la aritmética de calendario vive en `app/core/periods.py` (funciones
puras con `ahora` y la zona inyectados, límites aware en UTC y **superior exclusivo**; prohibido
construir `datetime(...)` naive o resolver "actual" desde UTC fuera de ahí) y la validación en
`app/core/timezones.py`. El dashboard, las cuentas, los presupuestos y alertas, Analítica,
`/transactions` y el resumen semanal (se eliminó `SUMMARY_TIMEZONE`; el cron siguió único hasta la Fase 44, lunes
07:00 Bogotá) usan la zona del usuario, así que los totales de un mismo período coinciden. Las
fechas `start_date`/`end_date` aceptan solo-día `YYYY-MM-DD` (en la zona del usuario) o datetime, y
el `date` de una transacción solo-día de hoy conserva la hora real y el de otro día queda a las
12:00 locales. El frontend manda días (nunca instantes UTC de límite), formatea con `Intl` en la
zona (`useTimezone`, `lib/dates.ts`) y el cambio de zona en Ajustes invalida todo lo que depende de
fechas. Una migración de datos (`c7d3e9a4b1f6`) movió las fechas históricas `00:00Z` a `17:00Z`
(= 12:00 Bogotá).

## Fases 35–43: hechos vigentes

**Fase 35 — sobres y disponible real (hecho operativo vigente):** `Fund`/`FundEntry`
(`/api/v1/funds`, `app/services/funds.py`, libro append-only: el saldo de un sobre es
`SUM(fund_entries.amount)`, sin columna `balance`) son una capa de asignación sobre las cuentas —
aportar o retirar **no** crea transacción ni toca `Account.balance`/`ledger.py`.
`GET /dashboard/summary` suma `accounts_total`, `committed` y `free_to_spend` (disponible real, por
moneda, sobre todas las cuentas; puede ser negativo y **no bloquea nada**). El flujo mensual sigue
siendo la cifra principal. Se hizo **sin `/grilling`**: las decisiones D1–D10 de
`docs/specs/fase_35_spec.md` las tomó el agente y el dueño las revisó y confirmó (2026-10-24). Despliegue: `pg_dump`
previo; la migración `d5f2a8c1e703` corre sola en el `CMD` de Docker. **Ajustes post-uso (2026-10-17,
implementados):** `DELETE /funds/{id}` borra el sobre y su libro (archivar sigue exigiendo saldo 0);
`FundResponse.next_month_contribution`; `annual_expense` exige `target_date` (`422`); sin migración nueva.

**Fase 39 — transferencias (hecho operativo vigente):** `Transfer` (`/api/v1/transfers`, `/api/v1/movements`,
`app/services/transfers.py`, tabla `transfers`) mueve dinero propio entre cuentas y **no es flujo**: no cuenta en
KPI, dona, presupuestos ni Analítica. `ledger.py` y `reconciliar_cuenta` **ahora incluyen** las transferencias en el
saldo. Entre monedas distintas el servidor deriva la tasa de los dos montos. `GET /movements` mezcla transacciones y
transferencias (UNION). **CDT vinculado opcional** (`source_account_id`/`destination_account_id`): crear
constituye (transferencia cuenta→CDT), redimir con cuenta acredita y registra el interés como ingreso
"Rendimientos"; `/transfers` no acepta `cdt_id` (esas nacen solo desde `/cdts`). Cuentas con transferencias no se
borran, archivan ni cambian de moneda. Cierra QA-030. Decisiones D1–D17 de `docs/specs/fase_39_spec.md`, tomadas por
el dueño en un `/grilling`. Despliegue: `pg_dump` previo; la migración `c2f8a5d1e764` corre sola en el `CMD` de
Docker; el dueño ya corrió **a mano** `scripts/fase39_corregir_bancolombia.py --confirmo-copia` (verificado contra el
extracto, 2026-10-24); los dólares se reclasifican desde la UI.

**Fase 38 — CDT (hecho operativo vigente):** `Cdt` (`/api/v1/cdts`, `app/services/cdt.py`) es un módulo
**aislado por defecto**: sin cuentas vinculadas no toca `Account.balance`, `Transaction` ni `ledger.py`; desde la
Fase 39 puede vincularse a cuentas (ver abajo) y entonces sí mueve saldos vía transferencias. El interés causado lo calcula el backend (E.A. compuesto, base
365, `Decimal`, bruto, acotado al plazo); `alert` = `due_soon` (≤ 15 días) / `matured`, solo en la UI (sin job ni
push). **Redimir sin cuenta solo cambia de estado** y guarda `redeemed_on` + `final_amount`; con cuenta de destino
(Fase 39) crea la transferencia de retorno. `GET /dashboard/summary` suma `cdt_total` y `net_worth` (cuentas + CDT vigentes);
`free_to_spend`, `committed` y el fondo de emergencia **no cambian** (solo cuentan dinero líquido). Se hizo
**sin `/grilling`**: las decisiones D1–D16 de `docs/specs/fase_38_spec.md` las tomó el agente y el dueño las
revisó y confirmó (2026-10-24). Despliegue: `pg_dump` previo; la migración `b4e7a2d9c613` (tabla nueva) corre sola en el
`CMD` de Docker.

**Fase 37 — recurrentes y calendario (hecho operativo vigente):** `RecurringRule` (`/api/v1/recurring`,
`app/services/recurring.py`) propone una transacción por ocurrencia y el dueño la confirma o salta
(`POST /recurring/{id}/confirm|skip`, solo la ocurrencia más antigua, `409` si la fecha no coincide); las
pendientes se calculan perezosamente desde `next_date` (sin job nuevo; el scheduler sigue siendo solo el resumen
semanal). Confirmar crea una transacción normal (moneda de la cuenta, `ledger.registrar_impacto`, alertas de
presupuesto): `Transaction` y `ledger.py` no cambiaron y ninguna cifra existente se mueve. `GET /recurring/calendar`
(12 meses, `monthly_commitment` informativo) y `GET /recurring/suggestions` (cargos anuales detectados). Se hizo
**sin `/grilling`**: las decisiones D1–D20 de `docs/specs/fase_37_spec.md` las tomó el agente y el dueño las revisó una
por una el 2026-10-18 y las mantuvo. Despliegue: `pg_dump` previo; la migración `a9c3d6e1f845` (tabla nueva) corre sola en el `CMD` de
Docker.

**Fase 36 — gasto contra sobre (hecho operativo vigente):** un gasto se paga con un sobre mandando
`fund_id` en `POST`/`PUT /transactions` (solo `expense`, de la **misma cuenta** del sobre; sin
transferencias). Se aplica `min(gasto, saldo)` como un `withdrawal` enlazado por
`fund_entries.transaction_id` (reajustes y devoluciones: `adjustment` con el mismo `transaction_id`); el
gasto **sigue siendo gasto real** en flujo y Analítica (en presupuestos no desde la Fase 53) y solo se desglosa como
`planned_expense` (`/dashboard/summary` y `/cashflow-series`). Orden de locks transacción → sobre →
cuentas; la lógica vive en `app/services/funds.py` y `ledger.py` no cambió. Borrar un sobre con gastos
enlazados se permite (las transacciones quedan como gasto normal). El fondo de emergencia excluye solo la parte
que cubrió el sobre (Fase 56). Decisiones D1–D17 de `docs/specs/fase_36_spec.md`, tomadas por el dueño en un `/grilling`.
Despliegue: `pg_dump` previo; la migración `e8a1c4d7b290` (solo un índice) corre sola en el `CMD` de Docker.

**Fase 42 — panel de detalle de Analítica (hecho operativo vigente):** tocar una rebanada de la dona o una barra del flujo en `/analytics` abre un panel (`DetailPanel`, estado en `?detalle=`), no navega. `GET /dashboard/category-monthly-average` calcula en el backend el promedio mensual de una categoría sobre hasta 6 meses completos anteriores (redondeado a 2 decimales) y cada bucket de `cashflow-series` trae `net`. Sin migración, sin cambios de modelos. La Fase 41 (`AmountInput`, montos con miles en todos los campos de dinero) y la 42 se hicieron sin `/grilling` propio de arquitectura: las decisiones D-A y D-B las tomó el dueño; las D41/D42 técnicas las propuso el agente. Despliegue: nada especial (reconstruir la imagen del frontend por la nueva devDependency `vitest` solo afecta al build local).

**Fase 43 — ajustes de uso diario (hecho operativo vigente):** solo frontend, sin migración. Analítica recuerda en `localStorage` (clave `oikos:analytics-chart-prefs:v1`, `lib/chartPrefs.ts`) los cuatro ajustes de dona y flujo (`type`, `neto`, `reference`, `series`): la URL explícita manda y lo guardado rellena lo que falte al entrar (no se restaura si la URL trae `detalle`). El modal de presupuestos solo ofrece categorías no ocultas (conserva la actual al editar) y cada tarjeta de `/budgets` lleva al detalle de la categoría (mes visible y moneda del presupuesto). La dona con referencia "ingreso total" y porcentajes > 100 % **funciona como se diseñó** (el anillo siempre se reparte por proporción; la referencia solo cambia el porcentaje): no es un bug. Spec `docs/specs/fase_43_spec.md`.

**Fase 44 — resumen semanal recuperable (hecho operativo vigente):** la app corre en un portátil que no siempre está encendido el lunes a las 07:00, y el cron en memoria perdía el aviso. Ahora el job `weekly_summary` corre al arrancar el backend y cada hora (`misfire_grace_time=None`) y manda el resumen de la semana cerrada a quien le falte, desde el lunes 07:00 en la zona del usuario. `users.last_weekly_summary_period` (interna) recuerda la última semana generada, porque borrar un aviso borra su fila. En el frontend, `PushSubscriptionSync` vuelve a registrar la suscripción push en cada carga. Consecuencia para tests: un modelo `User` del ORM no sirve contra un esquema migrado a una revisión anterior (usar SQL crudo). Despliegue: `pg_dump` previo; la migración `f3b6d9a2c581` corre sola en el `CMD` de Docker. Spec `docs/specs/fase_44_spec.md`.

**Fase 45 — dashboard en dos columnas (hecho operativo vigente):** el dashboard resume: `ReviewStrip` junta recurrentes por confirmar y CDT por vencer, `BudgetProgressBars` muestra los 4 presupuestos con mayor `percentage` y las categorías se cortan en 5, con "Ver N más" en el mismo sitio. `budgets-progress` trae `remaining` (límite − gastado, puede ser negativo) y cada fila de `category-distribution` trae `rest_total` (suma de las filas que le siguen), que es de donde sale el monto de "otras categorías". El patrimonio total (`NetWorthLine`) vive en `/accounts` y lee `dashboard.summary()`. `BudgetRing` solo se usa en los detalles de cuenta y de categoría.

**Fase 46 — libre este mes, filtros y moneda del dashboard (hecho operativo vigente):** `GET /dashboard/summary` trae `pending_recurring` y `free_this_month` (`recurring.por_pagar_este_mes`): el disponible real menos los gastos recurrentes sin resolver hasta fin de mes. `recurring_rules.fund_id` (opcional) dice con qué sobre se paga una regla, para no restar dos veces lo apartado; confirmar enlaza el gasto. Orden de locks: regla → sobre → cuenta. `GET /movements/` acepta `category_id` repetido, y el frontend necesita `paramsSerializer: { indexes: null }` porque axios manda `category_id[]`, que FastAPI ignora sin error. `users.show_other_currencies` (apagado por defecto, solo en Ajustes) decide si el dashboard muestra otras monedas; filtra el frontend, ningún endpoint. Despliegue: `pg_dump` previo; la migración `a9d4c7e2b516` corre sola en el `CMD` de Docker. Spec `docs/specs/fase_46_spec.md`.

**Fase 47 — págate primero (hecho operativo vigente):** guardar un ingreso (modal, captura rápida, `/capture`) o confirmar uno recurrente abre `IncomeSplitDialog`, montado en el layout del dashboard y activado por `store/useIncomeSplitStore.ts`. `GET /funds/split-proposal?transaction_id=` decide todo (qué ingresos califican, qué sobres, cuánto) y `items: []` significa no abrir nada; `POST /funds/split` aporta a todos o a ninguno. `funds.monthly_contribution` (excluyente con `target_date`) da cuota a los sobres sin fecha. `savings_rate` sale en `GET /dashboard/summary`. Para tests con `freeze_time`: una transacción sin `date` toma el `now()` real de Postgres. Despliegue: `pg_dump` previo; la migración `b7e2f4a9c318` corre sola en el `CMD` de Docker. Spec `docs/specs/fase_47_spec.md`.

**Fase 49 — tasa de ahorro en Analítica (hecho operativo vigente):** `GET /dashboard/cashflow-series` trae `savings_rate` en la raíz (no por bucket), calculada con la misma función que `/dashboard/summary` (`_tasa_de_ahorro` en `app/api/dashboard.py`). `AnalyticsSummary` la muestra bajo "Balance Neto" con `savingsCaption` (`lib/savings.ts`), la misma frase del dashboard. Sin migración. Spec `docs/specs/fase_49_spec.md`.

**Fase 50 — rendimiento (hecho operativo vigente):** sin migración ni dependencias nuevas. Cuarta cookie `access_expires_at` (legible por JS, solo la hora de vencimiento): el frontend renueva la sesión antes de pedir, por **presencia** de la cookie y nunca contra el reloj. La última zona de la cuenta se recuerda en `localStorage` (`lib/deviceMemory.ts`) y `useTimezoneSync` corrige la caché si era otra: **toda query nueva que dependa de fechas añade su raíz en `lib/timezoneCorrection.ts`**. `CategoryIcon` usa el mapa `lib/categoryIcons.ts`: una categoría nueva del catálogo exige añadir ahí su ícono (lo vigila un test). El push de presupuestos sale después de responder. En los tests, bcrypt usa 4 rondas y el Postgres desechable no hace `fsync`. Las cifras y el arnés para repetirlas están en `docs/PERFORMANCE.md` y `.scratch/perf-2026-12-27/`. Spec `docs/specs/fase_50_spec.md`.

**Fase 51 — Google y correos deshabilitados (hecho operativo vigente):** `EMAIL_FLOWS_ENABLED` (default `false`, leída en `app/core/email.py`; en el frontend, `lib/features.ts`) apaga la verificación de email y la recuperación por correo. La suite corre con la variable en `true` (`conftest.py`) y `test_email_flows.py` prueba el default. `email_verified` no se toca: sigue diciendo la verdad. Sin migración. Spec `docs/specs/fase_51_spec.md`.

**Fase 52 — recurrentes pagados a mano (hecho operativo vigente):** registrar un movimiento parecido a un recurrente pendiente abre `RecurringMatchDialog` (layout del dashboard, `store/useRecurringMatchStore.ts`), que al cerrarse pasa los ingresos al reparto de la Fase 47. En `/recurring`, "Ya lo pagué" (`LinkPaymentModal`) elige el movimiento. `POST /recurring/{id}/link` solo avanza `next_date` y guarda `transactions.recurring_rule_id`/`recurring_occurrence`, que también guarda `confirm`. Es la única FK con `ON DELETE SET NULL`. Despliegue: `pg_dump` previo; la migración `c4d8e1f7a263` corre sola en el `CMD` de Docker. Spec `docs/specs/fase_52_spec.md`.

**Fase 53 — sobres y presupuestos (hecho operativo vigente):** `budget_alerts.spent_por_categoria_y_moneda` devuelve lo que cuenta para el presupuesto y, aparte, lo que pagaron los sobres (`fund_covered` en `budgets-progress`). Dashboard y avisos salen de ahí; el total de la categoría, Analítica y el resumen semanal siguen con el gasto completo. Aportar y retirar aceptan `Idempotency-Key`, guardada en `fund_entries.idempotency_key`; la tabla `idempotency_keys` sigue siendo solo de transacciones y del reparto. Despliegue: `pg_dump` previo; la migración `d1f5b9c3e847` corre sola en el `CMD` de Docker. Spec `docs/specs/fase_53_spec.md`.

**Fase 54 — CDT y su ingreso "Rendimientos" (hecho operativo vigente):** `cdts.income_transaction_id` enlaza el ingreso de la redención. `PUT`/`DELETE /transactions` lo protegen con `_rechazar_si_es_de_cdt` (`409`), y toda respuesta de transacción trae `cdt_id` (`movements.adjuntar_enlaces`, único sitio que adjunta sobre y CDT). `POST /cdts/{id}/undo-redeem` deshace la redención. Las transferencias de CDT se crean y borran con `crear_de_cdt`/`borrar_de_cdt` (`services/transfers.py`), y las fechas de los payloads pasan por `periods.instante_de_fecha`. Despliegue: `pg_dump` previo; la migración `e2a7c4b8d916` enlaza los redimidos sin ambigüedad y corre sola en el `CMD` de Docker. Spec `docs/specs/fase_54_spec.md`.

**Fase 55 — decimales y miles al teclear (hecho operativo vigente):** en `AmountInput`, un punto tecleado es decimal hasta el tercer dígito y ahí pasa a miles (`1.500` es mil quinientos); la coma es siempre decimal. `applyAmountInput` devuelve `dots` y lo recibe en el cambio siguiente. Reemplaza D41-3. En la tasa (6 decimales), `4000.125` sigue siendo decimal. Spec `docs/specs/fase_55_spec.md`.

**Fase 56 — cuotas y "pagado" de los sobres (hecho operativo vigente):** la cuota del mes sale de `aportado_en_el_mes` (solo movimientos manuales, sin bajar de 0) en todos los sobres. `is_paid` lo calcula `ciclo_pagado` en `services/funds.py` y es la única regla: la usan el reparto y la interfaz. `promedio_gasto_mensual` descuenta solo lo que cubrió el sobre. Con el sobre archivado, `_devolver` escribe dos `adjustment` que se compensan; el segundo no lleva `transaction_id`, así que "sin transacción" ya no equivale a "manual": hay que mirar también `type`. Sin migración. Spec `docs/specs/fase_56_spec.md`.

**Fase 57 — presupuestos y avisos (hecho operativo vigente):** `ensure_recurring_budgets_for_period` recibe `tz` y no crea nada en meses cerrados. `PUT /budgets/{id}` propaga el límite a los meses posteriores ya generados con el monto anterior y deja una lápida al mover un recurrente. La memoria de los avisos es `budgets.alerted_threshold`, no `notifications`; `_marcar_avisado` la escribe con un `UPDATE` condicionado. El job `budget_alerts` reevalúa el mes en curso cada hora y al arrancar. Despliegue: `pg_dump` previo; la migración `f3b8d5a1c627` corre sola en el `CMD` de Docker. Spec `docs/specs/fase_57_spec.md`.

**Fase 58 — reintentos y ediciones simultáneas (hecho operativo vigente):** `POST /transfers/` admite `Idempotency-Key`, guardada en `transfers.idempotency_key` con la huella en `request_hash` (`app/core/idempotency.py`). `POST`/`PUT /transactions/` dan `422` si `currency` no es la de la cuenta, y bloquean la cuenta después del sobre. `GET /transactions/{id}` es nuevo: `EditTransactionModal` relee con él al abrirse. En el frontend, la clave sale de `useIdempotencyKey`, `refetchOnWindowFocus` está activo y las vistas usan `isLoadingError`. Despliegue: `pg_dump` previo; la migración `a9c4e2f7b513` corre sola en el `CMD` de Docker. Spec `docs/specs/fase_58_spec.md`.

**Fase 59 — recurrentes: reanudar y sugerencias (hecho operativo vigente):** `recurring_rules.source_name` (obligatoria) guarda el cargo del que salió la regla o su primer nombre; `sugerencias` descarta por `name` y por `source_name`, y compara las descripciones con `nombre_del_cargo` (100 caracteres). Quien cree un `RecurringRule` por ORM debe llenarla. `RecurringResponse.resume_discards` alimenta la confirmación de `RecurringRuleCard`. Despliegue: `pg_dump` previo; la migración `b6d1f8a3c294` corre sola en el `CMD` de Docker. Spec `docs/specs/fase_59_spec.md`.

**Fase 60 — sobres y comprometido por cuenta (hecho operativo vigente):** `GET /accounts/availability` da por cuenta lo que `dashboard/summary` da por moneda. Lo pendiente se calcula solo en `por_pagar_por_cuenta` (`services/recurring.py`) y `por_pagar_este_mes` lo suma; cuadra porque un sobre solo paga reglas de su cuenta. En el frontend, `useAccountsAvailability` cuelga del prefijo `['dashboardSummary']`, así que no hay invalidaciones nuevas. Sin migración. Spec `docs/specs/fase_60_spec.md`.

**Fase 61 — Analítica responde a las categorías ocultas (hecho operativo vigente):** ocultar una categoría en la dona manda `exclude_category_id` (repetible) a `cashflow-series` y a la lista del panel de una barra; quita sus gastos y sus ingresos. `category-distribution` no lo recibe, porque la leyenda necesita las ocultas. Lo oculto vive en el estado de la página y se olvida al recargar (decisión del dueño). Sin migración. Spec `docs/specs/fase_61_spec.md`.
