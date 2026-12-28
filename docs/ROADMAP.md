# Roadmap — Oikos

> Visión de producto, qué está en curso y qué sigue. El historial de fases completadas (Fase 0 a
> Fase 32) vive en `docs/CHANGELOG.md`, con un resumen por fase; las decisiones numeradas del
> `/grilling` de cada una, el estado del código relevado y las verificaciones están en
> `docs/specs/fase_NN_spec.md`. Este archivo ya no los repite. El registro original de los
> `/grilling` de las Fases 26–32 (tablas Q1–Qn que las specs citan) se movió sin cambios a
> `docs/archive/ROADMAP_fases_26-32.md`.
>
> Dirección de producto vigente (2026-10-17): `docs/VISION_FINANZAS_RESPONSABLES.md`.
>
> Formato: `[ ]` pendiente · `[x]` resuelto (con fecha).

---

## Cambio de enfoque vigente — 2026-10-17: de "anotar gastos" a "finanzas responsables"

Pausa en el desarrollo para repensar el rumbo. Oikos sigue siendo personal, pero deja de ser solo
un registro de gastos: pasa a ayudar a **llevar las finanzas de forma responsable y a planear**
(gastos anuales o periódicos, fondo de emergencia, ahorro, regalos, ropa, metas). La idea central
es una primitiva nueva, el **dinero comprometido pero no gastado** (el *sobre*), y una cifra que
sale de ella: **disponible real = saldo de las cuentas − lo comprometido**. Convive con el stock
(*¿cuánto tengo?*) y el flujo (*¿cuánto gasté este mes?*), no los reemplaza.

**Documento de dirección con cada feature y su justificación:**
[`docs/VISION_FINANZAS_RESPONSABLES.md`](VISION_FINANZAS_RESPONSABLES.md). Resumen y orden:

| Fase (tentativa) | Feature | Por qué en ese lugar |
|---|---|---|
| 35 ✅ | **Sobres virtuales** (provisiones, fondo de emergencia, metas) + **disponible real** | **Completada 2026-10-17** (ver `docs/CHANGELOG.md`). Primitiva de la que cuelga todo; aditiva, sin tocar `Transaction`. |
| 36 ✅ | **Gasto contra sobre** | **Completada 2026-10-17** (ver `docs/CHANGELOG.md`). Hizo reales las provisiones: un gasto se paga con un sobre y se muestra como "planeado" sin cambiar el gasto real. |
| 37 ✅ | **Recurrentes + calendario de cargos anuales** | **Completada 2026-10-18** (ver `docs/CHANGELOG.md`). Una regla propone la transacción y el dueño la confirma o salta; calendario de 12 meses y sugerencias de cargos anuales. Base del pronóstico y de los sobres sugeridos. |
| 38 ✅ | **CDT** (módulo independiente) | **Completada 2026-10-18** (ver `docs/CHANGELOG.md`). Aislado del fondo de emergencia; suma al patrimonio total. Desde la Fase 39 puede vincularse a cuentas. |
| 39 ✅ | **Transferencias entre cuentas + CDT vinculado** | **Completada 2026-10-24** (ver `docs/CHANGELOG.md`). Cierra QA-030; mover dinero propio no es flujo; constitución y redención de CDT mueven saldos. |
| 40 ✅ | **Dashboard navegable y detalle de categoría con presupuesto** | **Completada 2026-10-24** (ver `docs/CHANGELOG.md`). Tarjetas de presupuesto y filas de gasto por categoría llevan al detalle por mes y moneda. Ver `docs/specs/fase_40_spec.md`. |
| 46 ✅ | **Libre este mes, filtros de transacciones y moneda del dashboard** | **Completada 2026-12-23** (ver `docs/CHANGELOG.md`). Ajustes de uso diario; el disponible descuenta los recurrentes del mes. Ver `docs/specs/fase_46_spec.md`. |
| 47 ✅ | **Págate primero** y tasa de ahorro | **Completada 2026-12-23** (ver `docs/CHANGELOG.md`). Al guardar un ingreso propone repartirlo en los sobres de su cuenta. Ver `docs/specs/fase_47_spec.md`. |
| 48 | **Cierre de mes con puntaje de cumplimiento** | Necesita jobs mensuales por zona del usuario y datos de todo lo anterior. |
| 49 ✅ | **Tasa de ahorro en Analítica** | **Completada 2026-12-23** (ver `docs/CHANGELOG.md`). La tasa del período elegido, bajo "Balance Neto". Ver `docs/specs/fase_49_spec.md`. |
| 50 ✅ | **Rendimiento** | **Completada 2026-12-27** (ver `docs/CHANGELOG.md`). Primera carga, sesión vencida, saltos de layout, registro y suite. Sin migración. Ver `docs/specs/fase_50_spec.md`. |
| 51 ✅ | **Google y correos deshabilitados** | **Completada 2026-12-28** (ver `docs/CHANGELOG.md`). Verificación de email y recuperación por correo detrás de `EMAIL_FLOWS_ENABLED`, apagado. Sin migración. Ver `docs/specs/fase_51_spec.md`. |

**Qué NO cambia:** sigue siendo un solo dueño (nada de esto reabre seguridad/auth), el listón de
calidad (Alembic, tests, servicios, `DomainError`) y que el backend es la fuente de verdad de todo
cálculo financiero. **Fuera por ahora:** posiciones en fondos de inversión. **En el backlog:**
simulador "¿me lo puedo permitir?", clasificación necesidad/deseo/ahorro y pronóstico de caja.

**Estado:** dirección acordada el 2026-10-17; las **Fases 35 (sobres + disponible real) y 36 (gasto contra sobre) están implementadas** (2026-10-17), el resto sigue sin implementar. Cada fase pasa por el workflow
completo de `docs/WORKFLOW.md`; las decisiones de diseño que siguen abiertas están en el
documento de dirección, marcadas *Pendiente de `/grilling`*.

---

## Cambio de enfoque previo — 2026-09-19: vuelta a uso personal

Oikos deja de perseguir el objetivo de "producto que cualquier persona pueda usar" del
2026-08-22. No hay plan de publicarlo, comercializarlo ni abrirlo a usuarios externos en el
futuro cercano — vuelve a ser una herramienta personal para su único dueño/desarrollador.

**Qué NO cambia:** el listón de calidad de código. Alembic, tests automatizados, versionado de
API y la capa de arquitectura (`app/services/`, `app/schemas/`, `app/core/exceptions.py`)
siguen en scope — no porque haya un modelo de amenaza multi-usuario, sino porque hacen que sea
más fácil seguir agregando features sin que el código se pudra. Mantenibilidad, escalabilidad
(del código, no de infraestructura) y modularidad siguen siendo objetivos explícitos.

**Qué SÍ cambia:** dejar de invertir esfuerzo en seguridad, autenticación y resistencia a abuso
más allá de lo que ya existe. El baseline llegado a la Fase 26 (cookies `httpOnly` + CSRF,
verificación de email, rate limiting básico, la corrección del account-takeover de Google OAuth
en Fase 23) se considera suficiente para un solo usuario de confianza. No proponer trabajo nuevo
de seguridad/auth salvo que algo esté roto de verdad (ej. el login de Google caído en
producción, ver `docs/TODO.md`) o el usuario lo pida explícitamente. El esfuerzo por defecto va
a features que mejoren el trackeo y análisis de gastos — ver "Backlog priorizado" abajo.

Los hallazgos de la auditoría del 2026-09-15 (`CODE_REVIEW.md`) calibrados para un modelo de
amenaza multi-usuario (TTL/scopes de API keys, rate limiting distribuido) pasaron de "pendiente"
a "fuera de scope" con este cambio; los demás se resolvieron en las Fases 23–26.

## Contexto histórico (resumen)

- **2026-08-22 — pivote a producto multi-usuario** (revertido arriba). Dejó cosas que se
  quedaron: Alembic, testing automatizado y versionado de API (Fase 7), y el **cambio de stock a
  flujo**: el dashboard responde *"¿cuánto gasté este mes y cuánto me queda?"*, con los saldos de
  cuentas como vista secundaria. `Account.balance` sigue siendo dato de cara al usuario, así que
  su fiabilidad (idempotencia, reconciliación, bugs de moneda) sigue en scope. Decisiones de
  entonces: autenticación por email + Google (Fase 20), push web con PWA y VAPID (Fase 13).
- **El MVP en cinco componentes**, todo implementado (Fases 8–15, ver changelog): captura de
  transacción en 3 toques, categorías default curadas y personalizables, dashboard mensual,
  presupuestos con alertas al 80 % y 100 %, y resumen semanal automático — más el onboarding de
  3 minutos.
- **Fases 16–32:** automatizaciones móviles (API keys, captura por nombre), categorías y analítica
  por cuenta, correos con marca y Google OAuth, ajustes de cuenta, cierre del account-takeover,
  capa de servicios/schemas/excepciones, sesión en cookies `httpOnly` (26), navegación por mes y
  selector de moneda (29–30), corrección de la QA del 2026-09-26 (31) y suite de tests sobre
  Postgres por defecto (32). Todas completadas — ver `docs/CHANGELOG.md`.

---

## Completada — Fase 33: corrección de la tercera pasada de QA (2026-10-04)

**Decisión del dueño (2026-10-04): se aplaza la fase de ingresos y gastos recurrentes** (ver más
abajo) **hasta cerrar todo lo relacionado con QA.** Son suficientes hallazgos como para dedicarles
una fase con el **workflow completo** de `docs/WORKFLOW.md` (`/grilling` → `/to-spec` →
`/analyze-spec` → implementar → `/run-tests` → `/code-review` → `/analyze-spec` de cierre → docs
de cierre → PR), no un flujo corto. La numeración pasa: esta es la **Fase 33**; la unificación de
zonas horarias quedó como Fase 34 (completada, ver abajo) y recurrentes como **Fase 35 probable**.

La tercera pasada (stack dev aislado + Playwright con Chromium, cubriendo lo que la segunda dejó
pendiente: escritura en la UI, onboarding, modales, estados de error, push/alertas de punta a
punta y el borde domingo/lunes del resumen semanal) encontró **QA-034 a QA-041**; el `/analyze-spec` de la spec sumó **QA-042**. Reporte con
pasos, causas y capturas: `.scratch/qa-2026-10-03/REPORTE_QA_3.md`. Lo que sí quedó verificado en
verde: saldos tras crear/editar/borrar desde la UI, onboarding con cuenta nueva, alertas 80 %/100 %
sin duplicados y push real con FCM.

**Estado: implementada (2026-10-04), spec en `docs/specs/fase_33_spec.md`.** Los hallazgos
están en `docs/TODO.md` como `QA-034` a `QA-042`, resueltos. Una sola PR (rama `fix/qa-tercera-pasada`),
backend primero y frontend en paralelo.

| Ítem | Qué pasa | Lado |
|---|---|---|
| **QA-037** 🔴 | El job del lunes 07:00 (Bogotá) resume la semana que *acaba de empezar* (`weekly_summary.py:160-163`, cron en `main.py:162`): llega "no registraste gastos" aunque la semana cerrada tuviera gasto (W41 = 0 vs W40 = 1.850.000 en dev). Los tests no lo cazan porque llaman a la función con la fecha ya elegida. | backend |
| **QA-038** 🟠 | `_limites_semana` devuelve límites *naive* en hora de Bogotá y se comparan contra `Transaction.date` (`timestamptz`, UTC): ventana corrida 5 h. Caso reproducido: total 57 en vez de 60 (entra un gasto de la semana anterior, se pierde uno propio). Se corrige junto con QA-037, mismo archivo. | backend |
| **QA-040** 🟠 | Con el backend caído, `/accounts`, `/categories` y `/analytics` muestran datos vacíos sin error ni "Reintentar"; Cuentas enseña "Balance Total $ 0" como si fuera real. Mismo patrón que QA-004/QA-010. | frontend |
| **QA-034** 🟡 | En móvil (390 px) el aviso "Instalar" (PWA, `fixed z-50`) tapa el botón "Guardar" del modal de transacción. | frontend |
| **QA-035** 🟡 | "Nueva transacción" no valida la cuenta: manda `account_id: 0`, el backend responde 404 y el toast dice "no existe o no te pertenece". | frontend |
| **QA-036** 🟡 | En móvil el panel de notificaciones (`absolute left-0 w-80` anclado a la campana del sidebar) se sale 68 px de la pantalla y corta los textos. | frontend |
| **QA-039** 🟡 | El confirm de borrado (`useConfirmStore`) no tiene `role="dialog"`/`alertdialog` ni `aria-modal` y el foco no entra; la corrección de QA-014 solo cubrió `ModalShell`. | frontend |
| **QA-041** 🟢 | Voseo visible (8 textos en 3 archivos: Ajustes, paso de moneda del onboarding, gráfico de flujo) frente al tuteo del resto y mayúsculas CSS en "De"/"P. M." de las fechas de 4 feeds. `?onboarding=1` **se deja**: es el mecanismo de la Fase 15 (Decisión 15.5.1), no una fuga. | frontend |
| **QA-042** 🟢 | El email del usuario en el Sidebar se ve `Qa3@Test.com` por un `capitalize` de CSS. Hallado al analizar la spec de la Fase 33. | frontend |

**Decisiones del `/grilling` (2026-10-04):**

- **QA-037:** el job pasa `ahora − 7 días`; `build_weekly_summary` no cambia. El texto del resumen
  pasa a hablar de "la semana pasada".
- **QA-038:** límites aware en la constante `America/Bogota`; sin más cambios de zona en esta fase.
- **Choque de `period_key`** (el cron del 28-sep guardó `2026-W40` con contenido falso y el primer
  resumen correcto lo reutilizaría): SQL puntual que borra los `weekly_summary` existentes, sin
  migración; dev lo corre el agente, prod el dueño antes del lunes 5-oct 07:00 Bogotá.
- **QA-040:** componente de error compartido, reemplaza los usos inline; Cuentas no muestra el
  total mientras falle la query; se auditan también `accounts/[id]`, `categories/[id]` y `/settings`.
- **QA-034:** el banner "Instalar" se oculta con un modal o confirm abierto. **QA-036:** hoja fija
  en móvil, popover absoluto desde `sm`.
- **QA-039:** estándar de QA-014 (`alertdialog`, `aria-modal`, foco inicial en "Cancelar", trampa
  de foco, restaurar foco), reutilizando la lógica de `ModalShell`.
- **QA-035:** error en línea "Elige una cuenta." y preselección con una sola cuenta.
- **QA-041:** todo a tuteo (8 textos visibles, no los comentarios), mayúsculas solo en la primera letra de las fechas; `?onboarding=1` se deja como está (resuelto al redactar la spec). **QA-042:** quitar `capitalize` del email del Sidebar.

**Fuera de la fase, a propósito:** la unificación de zonas horarias (ver Fase 34 abajo).

**Cierre esperado de la fase:** reproducir cada hallazgo con un test o un paso de Playwright antes
de corregirlo; para QA-037/QA-038, un test del *job* con `freeze_time` en lunes 12:00Z y los dos
casos de borde de domingo; y una cuarta pasada corta de verificación en el stack dev aislado.
Nunca verificar contra el stack por defecto de Docker, que es producción.

---

## Completado — Flujo corto: bugs de la segunda pasada de QA (2026-10-03)

El flujo corto de QA-014/016/017/018 ya está mergeado. La segunda pasada del `qa-engineer`
(352 tests en verde, lint limpio, saldos de las 65 cuentas dev cuadrados) encontró QA-023 a
QA-033. Todo lo corregible sin decisión de producto se agrupa en **un solo flujo corto** de
`docs/WORKFLOW.md` (fix → test → `/run-tests` → `/code-review` → PR), en este orden:

**Estado: completado y mergeado (2026-10-03).** 406 tests en verde, lint limpio.

| Ítem | Qué se hizo | Lado |
|---|---|---|
| **QA-023** 🔴 | Validación `Query(ge/le)` en `budgets.py` (`month` 1–12, `year` 2020–2100); guarda de rango en `ensure_recurring_budgets_for_period`; `BudgetResponse` sin `ge/le` (mata el 500 eterno); estado de error + "Reintentar" en `budgets/page.tsx`. Limpieza SQL de basura provista para dev (`-p oikos-dev`) y prod (manual). | backend + frontend |
| **QA-024** 🔴 | Lápida del soft-delete: `select()` Core en `budget_recurrence.py` para que la fila borrada bloquee su período; borrar = saltar ese mes, la recurrencia sigue. Copy del confirm actualizado. | backend |
| **QA-025** 🟠 | `Query(ge/le)` en `transactions.py` (`le=1000`), `accounts.py` (`le=200`), `notifications.py` (`le=1000`). Patrón `^[A-Z]{3}$` en schemas de request (`AccountBase`, `TransactionBase`, `BudgetBase`, `PreferencesUpdate`); response models redeclarados sin patrón (tolerancia a filas heredadas). | backend |
| **QA-026** 🟡 | `PUT /transactions` usa `model_fields_set`: ausente conserva, `null` explícito limpia (aplicado a `description` y `payment_method`; `date` queda `is not None` porque el response exige `datetime`). | backend |
| **QA-027** 🟡 | `PUT /categories` bloquea cambio de `type` si hay transacciones o presupuestos activos → `ConflictError` 409. Reembolsos cruzados previos intactos. | backend |
| **QA-028** 🟡 | Validador `strip` + no-vacío en `CategoryBase.name` y `AccountBase.name` (compartido en `schemas/common.py`). Unicidad por usuario y `type` entre activas, comparando normalizado (NFKD→ascii→strip→lower). Pre-chequeo en API, sin restricción en DB. | backend |
| **QA-031** 🟢 | Eliminada query redundante de `cuenta_vieja` en `PUT /transactions`; se pasa `transaccion_db.account_id` (mismo efecto, `ledger` ya no-opera sobre soft-deleted). | backend |

Decisiones tomadas al implementar: **QA-024 → lápida** (la fila borrada es tombstone); **QA-028 → unicidad por (usuario, type)**; **moneda minúsculas → 422** (no normalizar). Aprobadas en el flujo corto, sin `/grilling` adicional.

**Lo que la segunda pasada no cubrió** (escritura en la UI, onboarding, modales, estados de error y
carga, push y alertas de punta a punta, borde domingo/lunes del resumen semanal) **se verificó en
la tercera pasada (2026-10-04)** con Playwright ya con Chromium — ver la Fase 33 arriba.

**Decisiones de producto separadas (no entran al flujo corto):**

- **QA-029** 🟡 — Una cuenta de crédito no puede crearse con deuda inicial (`AccountCreate.balance`
  exige `ge=0`); el seed solo logra −250.000 por vía interna. Decidir: permitir saldo negativo
  solo en crédito, o un campo "deuda inicial".
- ~~**QA-030**~~ ✅ — Transferencias entre cuentas: **resuelto en la Fase 39 (2026-10-24)**. Mover dinero propio
  ya no infla flujo, dona ni alertas (`transfers`, `/movements`; ver `docs/CHANGELOG.md`).
- **QA-032 / QA-033** 🟢 — Desfase UTC/Bogotá visible en el dashboard (ya aceptado) y tarjeta
  "Balance" que ignora monedas distintas de la preferida sin advertencia. Candidatas a un aviso
  discreto en UI; sin prioridad.

Los hallazgos entran a `docs/TODO.md` como `QA-023+` al implementar. Nunca verificar contra el
stack por defecto de Docker, que es producción.

---

## Completada — Fase 34: zona horaria por usuario (2026-10-04)

Spec: `docs/specs/fase_34_spec.md`; resumen en `docs/CHANGELOG.md`. `User.timezone` (default
`America/Bogota`, detectada en el registro, editable en Ajustes) es la única fuente de día, semana
y mes; `core/periods.py` concentra los límites con zona y el frontend manda días, no instantes UTC.
Cerró QA-032, la discrepancia entre el resumen semanal y Analítica / `/transactions`, y la deuda de
mes/semana UTC de las Fases 29–31. Los datos históricos `00:00Z` se movieron a `17:00Z` con una
migración de datos. **Pendientes del dueño antes de desplegar:** respaldo, reporte
`scripts/fase34_reporte_x1.py --confirmo-copia` sobre una copia real, rebuild de la imagen
(`tzdata`) y prueba manual del borde de las 19:00 Bogotá.

---

## Completada — Fase 35: sobres virtuales + disponible real (2026-10-17)

**Implementada** (spec `docs/specs/fase_35_spec.md`, historia en `docs/CHANGELOG.md`). Quedan sus decisiones de diseño tomadas por el agente a revisar por el dueño (spec, "Decisiones tomadas por el agente"). Lo que sigue en el nuevo enfoque es la **Fase 36 (gasto contra sobre)**, que exige `/grilling` previo.

**Ajustes post-uso acordados el 2026-10-17 — ✅ implementados** (detalle, orden de ejecución, tests y
desvíos en `docs/specs/fase_35_spec.md`, "Ajustes post-uso"). Salieron de la primera prueba del dueño y de
la revisión de D1–D10; fueron juntos en una rama antes de la Fase 36:

| # | Cambio | Qué toca |
|---|---|---|
| A1 | **Borrar sobres** (`DELETE /funds/{id}`, con sus movimientos, cualquier estado/saldo; archivar se mantiene). Revisa D4. | backend + frontend |
| A2 | **Mensaje de "cuota cumplida"** con la próxima cuota estimada (`next_month_contribution`) en vez de que el sugerido desaparezca sin explicación. | backend + frontend |
| A3 | **Desglose completo por cada moneda** en la tarjeta "Disponible real" (hoy solo la principal). | solo frontend |
| A4 | **`annual_expense` exige `target_date`** (única diferencia real frente a `goal`; se descartó unificar los dos tipos). Sin migración. | backend + frontend |

Contexto original de la decisión:

**Cambia (2026-10-17):** con el nuevo enfoque de finanzas responsables (ver arriba), la Fase 35 ya
no es recurrentes sino **sobres virtuales + disponible real**. Los recurrentes pasan a la
**Fase 37** y el contenido no cambia (ver más abajo). Motivo: los sobres cambian cómo se piensa el
dinero y no dependen de los recurrentes; los *sinking funds* ya no "se apoyan" en ellos, los
recurrentes más bien alimentan sugerencias de sobres. Detalle, diseño base y decisiones abiertas:
`docs/VISION_FINANZAS_RESPONSABLES.md` §2.1 y §2.2. Antes de implementar toca `/grilling` →
`/to-spec` → `/analyze-spec`.

## Completada — Fase 37: recurrentes y calendario de cargos anuales (2026-10-18)

**Implementada** (spec `docs/specs/fase_37_spec.md`, historia en `docs/CHANGELOG.md`; 783 tests en Postgres 16).
Tabla nueva `recurring_rules` (migración `a9c3d6e1f845`), servicio `app/services/recurring.py` y router
`/api/v1/recurring`; página `/recurring` y tarjeta "N por confirmar" en el dashboard. Aditiva: no toca
`Transaction`, `ledger.py` ni ninguna cifra existente.

- **Propone, no registra solo:** cada ocurrencia vencida se confirma (monto editable) o se salta, en orden.
- **Pendientes perezosas:** se calculan desde `next_date`, sin job nuevo.
- **Frecuencias** semanal, mensual y anual; pausar y reanudar sin acumular atrasos.
- **Calendario de 12 meses** con costo mensualizado (`monthly_commitment`, informativo) y **sugerencias**
  de cargos anuales detectados en el historial.
- **Revisión del dueño (2026-10-18):** D1–D20 se mantuvieron una por una. Único cambio: `PUT /accounts/{id}`
  bloquea el cambio de moneda de una cuenta con reglas (`400`, como con sobres).
- **Queda (ver `docs/TODO.md`):** sobres sugeridos desde el calendario, pagar la ocurrencia con un sobre,
  push de pendientes, guardar sugerencias descartadas y el pronóstico de caja 30/60/90 días.

La **Fase 38 (CDT)** se completó el 2026-10-18 y la **Fase 39 (transferencias, QA-030, y CDT vinculado a cuentas)**
el 2026-10-24. La **Fase 40 (dashboard navegable)** se completó el mismo día. El 2026-12-05 se insertaron y completaron dos molestias de uso diario: **Fase 41** (`AmountInput`, montos legibles) y **Fase 42** (panel de detalle de Analítica); El 2026-12-17 se completó la **Fase 43** (ajustes de uso diario: dona/flujo recordados y presupuestos); El 2026-12-22 se completó la **Fase 44** (el resumen semanal se recupera si el equipo estaba apagado el lunes) y la **Fase 45** (dashboard más limpio, en dos columnas); lo que sigue después es la 46 (págate primero).

## Fase 37 (antes 35): ingresos y gastos recurrentes

**✅ Implementada (2026-10-18)** — spec `docs/specs/fase_37_spec.md`, historia en `docs/CHANGELOG.md`.
Las decisiones D1–D20 las tomó el agente sin `/grilling`; el dueño las revisó una por una el 2026-10-18 y las mantuvo (propone/confirma,
ocurrencias perezosas sin job, semanal/mensual/anual, calendario de 12 meses, detección solo de cargos
anuales). Abajo, el texto original de las preguntas abiertas (histórico).

**Aplazada (2026-10-04) hasta cerrar la Fase 33 (QA) y la 34 (zonas horarias), ya completadas;
renumerada de nuevo el 2026-10-17** (era la Fase 33, luego la 35). Contenido sin cambios. El
scheduler ya existe desde la Fase 14. Preguntas abiertas: ¿la regla genera la transacción sola o
propone una para confirmar?; qué hacer con los días en que el scheduler no corrió; frecuencia
(mensual, semanal, día 31); cómo se edita o se salta una ocurrencia; qué cuenta y moneda usa la
regla. Incluye el calendario de compromisos de 12 meses y la detección de cargos anuales (ver
`docs/VISION_FINANZAS_RESPONSABLES.md` §2.4). Las specs y el changelog anteriores a esta fecha que
dicen "Fase 35 (recurrentes)" son históricos y no se reescriben.

---

## Pendientes abiertos

- [x] **Login con Google caído en producción** — cerrado 2026-12-28: deshabilitado a propósito (Fase 51).
- [ ] **Acceder y verificar el flujo completo desde celular vía Tailscale** (heredado de Fase 4A)
      — sigue siendo el canal de acceso diario real.
- [ ] **Seed automático tras el primer startup en Docker** (heredado de Fase 4B) — conveniencia
      personal, no bloqueante. Relacionado con QA-016 (orden seed/arranque).
- [ ] **Script `scripts/deploy.sh`** (git pull → `docker compose up --build -d`) (heredado de
      Fase 4B) — conveniencia personal.
- [x] **Generar credenciales reales de Google Cloud Console** — descartado 2026-12-28 con el login de Google
      (Fase 51); se retoma si se reactiva.
- [ ] **Evaluar reemplazar Lucide** por otra librería de íconos (Fase 12) — cambio de ~20
      archivos para un beneficio principalmente estético, sin prioridad.
- [ ] **Deuda aceptada de las Fases 29–31**, sin fecha: ~~filtro de cuentas destacadas
      inconsistente entre `summary` y el resto~~ (resuelto 2026-12-23: suman todas), mes/semana en UTC frente a
      hora Bogotá (incluye la fecha por defecto del modal, que propone el día siguiente después
      de las 19:00) y `GET /budgets/?month=&year=` en meses cerrados (con efecto de escritura; el caso de períodos inválidos es QA-023, en curso).
- [x] **Apagar la recurrencia de un presupuesto desde la UI** *(resuelto 2026-10-03, flujo corto — `docs/specs/corto_recurrencia_presupuestos_spec.md`)* (hallado al revisar el PR #11,
      relacionado con QA-024; ya existía antes). Desmarcar "Repetir cada mes" en el mes actual
      no detiene la serie: `ensure_recurring_budgets_for_period` clona desde la fila recurrente
      más reciente de *otro* período, así que el mes siguiente se regenera desde una plantilla
      anterior que el usuario no ve. Hoy la única forma de cortarla es editar esa fila vieja.
      Flujo corto con `/grilling` corto primero: decidir si desmarcar corta la serie hacia
      adelante desde ese mes (recomendado) o apaga toda la serie de la categoría. Test: serie
      de 3 meses → desmarcar el actual → el siguiente no se genera.
- [ ] **Candidatas a flujo corto aparte** (observaciones de la QA que no son bugs): aviso en
      Ajustes de que el ingreso declarado se reinterpreta al cambiar la moneda principal, cobertura
      baja de `email.py`/`user_deletion.py`/`weekly_summary.py`, warnings de pytest (`SAWarning`,
      `DeprecationWarning`, `passlib`/`crypt`), `pnpm.onlyBuiltDependencies` y borrar el modo
      SQLite opt-in del conftest si nunca se usa (Fase 32, Q2).

- [ ] **Montos legibles + panel de detalle en Analítica** *(`/grilling` cerrado 2026-12-05, spec pendiente)* —
      dos fases independientes surgidas del uso diario: (A) `AmountInput` con separador de miles en
      todos los campos de monto; (B) reemplazar la navegación de Analítica (dona y flujo de caja →
      `categories/[id]` o `/transactions`) por un panel de solo lectura (drawer en escritorio, sheet
      en móvil) con estado en la URL y un «promedio mensual» calculado en el backend. Decisiones,
      hechos del código, mockup y puntos abiertos (numeración de fase: choca con 41/42 tentativas)
      en `.scratch/montos-y-detalle-analitica/grilling.md`. Siguiente paso: `/to-spec`.

- [x] **Ajustes de uso diario: dona, flujo de caja y presupuestos** *(resuelto 2026-12-17, Fase 43 — ver `docs/CHANGELOG.md`)* *(spec en `docs/specs/fase_43_spec.md`)* — cuatro
      molestias halladas al probar la app, agrupadas en una sola etapa con el workflow completo.
      **Fase 43**; "págate primero" pasó a la 44 y el cierre de mes a la 45 (mismo
      movimiento que hicieron las Fases 41/42).
      Solo frontend, sin migración.
      1. **Recordar la configuración de la dona y del flujo de caja** (`type`, `neto`, `reference`,
         `series`) en `localStorage`, por dispositivo; la URL explícita gana y lo guardado rellena lo
         que falte al entrar.
      2. **Presupuestos: solo categorías activas** (no ocultas), conservando la actual al editar.
      3. **Tarjeta de presupuesto → detalle de la categoría** (mes visible y moneda del presupuesto),
         con editar/borrar visibles en pantallas táctiles.
      4. **Dona con referencia "ingreso total" y porcentajes > 100 %: no es un bug y no se cambia.**
         El porcentaje es correcto (la dona reparte el anillo por proporción entre categorías y la
         referencia solo cambia el denominador de la etiqueta); decisión del dueño 2026-12-17: dejarla
         tal cual, sin aviso ni porción "Sin gastar".

Ver también `docs/TODO.md` para deuda técnica y bugs confirmados no ligados a una fase específica.

---

## Backlog priorizado — reordenado 2026-09-19 para uso personal

Criterio de prioridad: ¿esto hace que trackear, entender **y planear** mis propias finanzas sea más
fácil o más claro? (Desde el 2026-10-17 el criterio incluye planear, no solo registrar.) Ya no hay
criterio de "adquisición", "retención de usuarios" ni "efecto wow" de marketing. Las Fases 27–34
salieron de otras fuentes (deuda de modularidad, ajustes post-Fase 29, la QA, la infraestructura de
tests y la zona horaria) y no consumieron filas de esta tabla, salvo la Fase 29. Las filas Alta de
abajo siguen el orden de `docs/VISION_FINANZAS_RESPONSABLES.md` §4.

| Prioridad | Feature | Nota |
|---|---|---|
| ✅ Hecho | **Sobres virtuales + disponible real** (provisiones, fondo de emergencia, metas) | **Fase 35, completada 2026-10-17.** Absorbe la fila de *sinking funds* (validado por YNAB). Primitiva del enfoque de finanzas responsables: dinero comprometido pero no gastado. Aditiva, sin tocar `Transaction`. |
| ✅ Hecho | **Gasto contra sobre** | **Fase 36, completada 2026-10-17.** `fund_id` en transacciones; `planned_expense` como desglose; sin tocar `ledger.py`. Deuda: presupuestos no distinguen lo planeado (D8), ver `docs/TODO.md`. |
| ✅ Hecho | **Automatización de ingresos/gastos recurrentes** + calendario de cargos anuales | **Fase 37, completada 2026-10-18** (decisiones D1–D20 revisadas y mantenidas por el dueño). Propone y el dueño confirma; calendario 12 meses; sugerencias de cargos anuales. Lo que quedó está en filas aparte de esta tabla. El pronóstico de caja 30/60/90 días ya tiene su base. |
| ✅ Hecho | **CDT** (capital, tasa E.A., vencimiento, interés causado, aviso) | **Fase 38, completada 2026-10-18** (D1–D16 confirmadas por el dueño el 2026-10-24). Módulo independiente; no se mezcla con el fondo de emergencia. Desde la **Fase 39 (2026-10-24)** el CDT puede vincularse a cuentas: constituir y redimir mueven saldos vía transferencias y la ganancia entra como ingreso "Rendimientos". |
| ✅ Hecho | **Págate primero** (reparto a sobres al registrar un ingreso) y tasa de ahorro | **Fase 47, completada 2026-12-23.** Queda abierto lo anotado en `docs/TODO.md`. |
| Media | **Avisos de recurrentes por confirmar y de CDT por vencer** | Hoy ambos se ven solo dentro de la app. Sale de `docs/TODO.md` (Fase 37 D2 y Fase 38 D3). Exige un job o escritura perezosa; el push y la bandeja ya existen. |
| Media | **Ciclo del sobre anual**: sugerirlo desde el calendario y renovarlo tras pagarlo | Al ver un cargo anual, proponer su sobre y la cuota mensual; una vez pagado (hoy queda `active` en 0 como "Pagado"), prepararlo para el año siguiente. Visión §2.4. |
| Media | **Cierre de mes con puntaje de cumplimiento** | **Fase 48** (era 42). Necesita jobs mensuales por zona del usuario. |
| Media | **Simulador "¿me lo puedo permitir?"**, **clasificación necesidad/deseo/ahorro**, **pronóstico de caja 30/60/90 días** | Backlog del enfoque de finanzas responsables; se evalúan tras sobres y recurrentes. |
| Media | **Filtro por categoría** (dashboard/Analítica) | Separado de la Fase 29 el 2026-09-26 — el dueño quiere revisarlo más a fondo antes de decidir alcance (¿una o varias categorías? ¿qué gráficos filtra? interacción con "ocultar categoría" de la dona). `GET /transactions/` ya soporta `category_id`; `category-distribution`/`cashflow-series` todavía no. |
| Media | **Reembolsos como gasto negativo en toda la app** | Sale de la Q15 del grilling de la Fase 31. Hoy un ingreso en una categoría de gasto (p. ej. los amigos devuelven su parte del restaurante) solo se netea en la dona de Analítica (`?neto=true`): la tarjeta del dashboard y los KPIs lo cuentan como ingreso, y los presupuestos y sus alertas cuentan el gasto completo. Tratarlo como gasto negativo toca 5–6 cálculos del backend y varios contratos — a definir en su propio `/grilling`. |
| Media | **Gráfico de ahorro por mes en Analítica** | Separado de la Fase 49 por decisión del dueño (2026-12-23): una barra por mes con lo ahorrado y su porcentaje. `cashflow-series` ya trae `net` por mes; faltaría la tasa por bucket. |
| Media | **Vistas de tendencia / comparación entre meses** | Encaja con el objetivo explícito de "que me facilite el análisis de mi dinero" — a definir alcance en una próxima sesión de spec. |
| Media | **Registro por nota de voz con IA** | Conveniencia de captura personal, no "efecto wow" de marketing. Depende de la captura por nombre (Fase 16, ya lista). |
| Baja | **Llevar el tipo desde Analítica a `/transactions`** | El filtro por tipo existe desde la Fase 46 (`?type=income\|expense`); falta que "Ver en Transacciones" del panel de Analítica lo ponga en el enlace. |
| Baja | **Filtro por moneda en `/transactions`** | Sale del `/code-review` del clic en Analítica (2026-11-28): con USD o una moneda distinta a la preferida y "Todas las cuentas", los totales del gráfico son de una sola moneda pero la lista de destino mezcla monedas. El filtro por tipo llegó sin este en la Fase 46. |
| Baja | **`◀ ▶` en los chips de `/transactions`** | Separado de la Fase 30 (Q3). Mismo patrón que Analítica (`?ref=`, título dinámico); falta decidir cómo convive con las fechas editadas a mano. |
| Baja | **Multi-moneda ampliado** (tasas de cambio) | El modelo ya soporta agrupación por moneda; la conversión no está y no se necesita todavía. |
| Baja | **Recuperar el reparto de un ingreso tras "Ahora no"** | Hoy hay que aportar sobre por sobre desde `/funds` (Fase 47). |
| Baja | **Proponer reparto con un ingreso recurrente del mes anterior** | El salario del 30 confirmado el 1 queda con fecha del mes pasado y no propone reparto (Fase 47). |
| Baja | **Editar la frecuencia y la fecha de inicio de una regla recurrente** | Hoy exige borrarla y crearla de nuevo (Fase 37 D6). |
| Baja | **Recordar las sugerencias de recurrentes descartadas** | No se guardan y vuelven a salir (Fase 37 D15). |
| Baja | **Plegar por mes el calendario de recurrentes en móvil** | Hoy son 12 tarjetas apiladas. |
| Baja | **Meta del fondo de emergencia según el gasto esencial** | Hoy usa el gasto promedio total (Fase 35 D3). Depende de la clasificación necesidad/deseo/ahorro. |

---

## Fuera de scope (no hacer)

- **Interés neto (retención, GMF) y renovación de un CDT**, y **sincronización offline** *(2026-12-28)* — descartadas por el dueño al limpiar `docs/TODO.md`.
- ~~**Tracking de inversiones con vinculación de brokers**~~ — Es un producto distinto. Diluye la propuesta de valor. Como mucho, un campo manual de "patrimonio neto" en el futuro. *(2026-10-17: la única excepción planeada es el **CDT** manual de la Fase 38; las posiciones en fondos de inversión quedan fuera por ahora.)*
- ~~**Tarjetas de crédito avanzadas** (puntos, millas, intereses de mora, cuotas)~~ — Cada banco calcula distinto y las reglas cambian constantemente. Pesadilla operativa sin equipo dedicado.
- ~~**Temas visuales dinámicos**~~ — El modo claro/oscuro actual es suficiente. Ya implementado.
- ~~**Multi-idioma / i18n**~~ — Lanzamiento en español. Ya no aplica: sin plan de usuarios fuera de LATAM ni de usuarios externos en absoluto.
- ~~**CI/CD**~~ — Sin equipo ni usuarios externos que protejan de una regresión ajena; `run-tests` manual sigue siendo suficiente. Tests de componentes de frontend (React Testing Library): también fuera; Vitest solo para funciones puras de `lib/` entró con la Fase 41.
- ~~**Apple Sign-In**~~ — Evaluado en Fase 20 y descartado: Developer Program pago (99 USD/año) y complejidad desproporcionada para un proyecto web-only.
- ~~**Rol admin en la API**~~ — Evaluado en Fase 21 y descartado: el proyecto no tiene ningún concepto de roles hoy (authz es siempre "¿sos el dueño del recurso?") y agregarlo solo para operaciones de mantenimiento es desproporcionado. Se usa un script de management en su lugar.
- ~~**Rate limiting distribuido**~~ *(2026-09-19, antes "diferido")* — `slowapi` en memoria alcanza mientras el backend siga en un worker único, y con el pivote a uso personal no hay razón para escalar a múltiples réplicas. Diseño (Redis + `storage_uri`) queda documentado en `docs/specs/fase_07_spec.md` §2.6.1 por si algún día cambia el contexto, pero no es trabajo planeado.
- ~~**TTL obligatorio y scopes en API keys**~~ *(2026-09-19, antes "pendiente de decisión de producto")* — eran decisiones de "producto" pensadas para múltiples usuarios con distintos niveles de confianza. Con un solo dueño de todas las keys, el riesgo que mitigarían no aplica.
- ~~**App nativa iOS/Android**~~ *(2026-09-19, movida desde el backlog)* — la única justificación real (widgets, push nativas, Face ID) era secundaria incluso bajo el enfoque de producto; sin necesidad de distribución a otros usuarios, no justifica el esfuerzo frente a la PWA ya existente (Fase 13).
- ~~**Endurecimiento de seguridad adicional más allá de la Fase 26**~~ *(2026-09-19)* — el baseline actual (cookies httpOnly + CSRF, verificación de email, rate limiting básico, fix del account-takeover de Google OAuth) se considera suficiente para un solo usuario de confianza. No se audita ni se invierte tiempo de desarrollo en esto salvo que algo esté roto de verdad.
