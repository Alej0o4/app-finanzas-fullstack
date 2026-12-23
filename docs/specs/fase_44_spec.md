# Fase 44 — El resumen semanal llega aunque el equipo esté apagado el lunes

**Estado**: implementada 2026-12-22 (rama `worktree-fase-44-resumen-semanal`). Falta confirmarla en producción. Sin `[NEEDS CLARIFICATION]` abiertos.
**Numeración**: Fase 44. "Págate primero" pasa a la 45 y el cierre de mes a la 46 (mismo movimiento
que hicieron las Fases 41 a 43).
**Alcance**: backend (scheduler, una columna y su migración) y frontend (suscripción push). Sin
cambios en contratos de API.

## Problem Statement

Al dueño no le llegan las notificaciones de los lunes. Hallazgos en el código (2026-12-22):

1. **El aviso se pierde si la app no corre el lunes a las 07:00.** El cron vive en memoria dentro del
   backend (Fase 14, Decisión 14.4.1) y la app corre en un portátil que se enciende para usarla
   (`docs/BACKUPS.md`). Una ejecución perdida no se recupera: al arrancar, APScheduler solo programa
   el lunes siguiente. Con el proceso vivo pero el equipo suspendido pasa lo mismo, porque el
   `misfire_grace_time` por defecto es de 1 segundo (reproducido: una tarea con 3 s de retraso se
   descarta con el log "was missed").
2. **Una suscripción push caducada no se renueva.** Cuando el push service responde 404/410 el backend
   borra la fila (Decisión 13.2.3), pero el navegador conserva la marca `oikos_push_opted_in` y
   `PushOptIn` corta ahí: ni vuelve a registrarse ni muestra el botón.

La causa 1 se dedujo del código y del modo de uso; no se verificó contra la base de producción, que
está en otro equipo (ver "Verificación en producción").

## Solution

1. La tarea corre al arrancar el backend y luego cada hora. Si a un usuario le falta el resumen de la
   semana que cerró, se lo manda; si ya lo recibió, no hace nada.
2. Al abrir la app, si el permiso de notificaciones sigue concedido, se vuelve a registrar la
   suscripción del navegador, o se crea de nuevo si se perdió.

## User Stories

1. Como dueño, quiero recibir el resumen al encender el portátil el lunes por la tarde o el martes,
   para no perderlo por no tenerlo prendido a las 7:00.
2. Como dueño, quiero recibirlo una sola vez por semana, aunque reinicie la app varias veces.
3. Como dueño, quiero que un resumen que ya borré de la bandeja no vuelva a aparecer.
4. Como dueño, quiero que con la app encendida siga llegando el lunes a las 07:00.
5. Como dueño, quiero que al desplegar este cambio no se repita el resumen que ya recibí.
6. Como usuario recién registrado, no quiero un resumen de una semana en la que no usaba la app.
7. Como dueño, quiero que el push siga funcionando aunque el navegador cambie la suscripción.

## Implementation Decisions

Convención de IDs: **D44-n**.

- **D44-1 (dueño)** — Columna `users.last_weekly_summary_period` (`String(10)`, nullable): semana ISO
  (`"2026-W51"`) del último resumen generado. Hace falta porque borrar un aviso borra la fila de
  `notifications` (Fase 13 §13.7): con reintentos, el índice único ya no alcanza para saber que se
  mandó. Es un dato interno; ningún endpoint lo expone.
- **D44-2** — La migración rellena la columna con el `period_key` más reciente de los `weekly_summary`
  de cada usuario (el formato `%G-W%V` ordena bien como texto). Límite aceptado: quien borró ese
  aviso antes de desplegar puede recibirlo una vez más.
- **D44-3** — Un solo job (`id="weekly_summary"`), en el minuto 0 de cada hora y con
  `next_run_time` = ahora, para que también corra al arrancar. `misfire_grace_time=None` y
  `coalesce=True`: una ejecución atrasada corre igual y varias se juntan en una. Es un solo job, y no
  uno de arranque más otro horario, para que `max_instances=1` impida que se solapen.
- **D44-4** — El job no manda nada antes del lunes 07:00 **en la zona del usuario**. Reemplaza el cron
  único de Bogotá y elimina la consecuencia aceptada en la Fase 34 (B10/H8). Para el dueño la hora no
  cambia. No hay límite superior: el resumen se puede recuperar hasta el lunes siguiente a las 07:00
  y solo se manda el de la última semana cerrada; no se acumulan semanas viejas. La semana cerrada se
  deriva del lunes local en curso, no de `ahora − 7 días` (168 h se corren con el horario de verano), y
  una marca igual **o posterior** cuenta como enviada (ambos hallazgos del `/code-review`).
- **D44-5** — La marca se guarda en el mismo commit que el aviso. Si el índice único rechaza el aviso
  (ya existía), se hace rollback y se guarda la marca, para no reintentarlo cada hora.
- **D44-6** — No se manda resumen a quien se registró después de que cerró la semana
  (`created_at` ≥ lunes 00:00 local de la semana en curso).
- **D44-7** — Reactivar el resumen en Ajustes a mitad de semana entrega el de la semana cerrada en la
  hora siguiente, si no se había mandado.
- **D44-8** — El registro push se extrae a `lib/pushSubscription.ts`. La decisión de qué hacer es una
  función pura (`pushSyncAction`): sin permiso → nada; con suscripción → registrarla de nuevo (el
  backend hace upsert por `endpoint`); sin suscripción pero con la marca de opt-in → suscribir otra
  vez; si nunca se activó → nada.
- **D44-9** — `PushSubscriptionSync` corre esa sincronización una vez por carga, en el layout del
  dashboard y en silencio. `PushOptIn` deja de confiar en la marca: muestra "Activar" siempre que el
  navegador no tenga suscripción.

## Testing Decisions

- **Backend** (`tests/test_weekly_summary.py`, por el job completo con `freeze_time`): recuperación un
  miércoles; nada antes del lunes 07:00 local; no reaparece tras borrar el aviso; la marca se
  autocorrige si el aviso ya existía; usuario nuevo excluido; hora local con otra zona; fin del horario de verano; cambio de zona hacia el oeste.
- **Scheduler**: la configuración del job (corre ya, cada hora, sin descarte por retraso).
- **Migración**: relleno desde `notifications`; `alembic check` ya lo cubre la suite.
- **Frontend** (vitest): `pushSyncAction`. El registro real en el navegador se verifica a mano.

## Verificación en producción

En el equipo donde corre producción:

1. **Antes de desplegar**, `pg_dump` (la migración corre sola al arrancar el contenedor).
2. Opcional, para confirmar la causa: contar los resúmenes guardados y las suscripciones push.
3. **Después de desplegar**, el resumen de la semana cerrada debe aparecer en la bandeja en el primer
   minuto, si no se había recibido.
4. Abrir la app una vez en cada dispositivo donde se quiera el push.

## Out of Scope

- Reintentar un push fallido (por ejemplo, sin red al arrancar): el aviso queda en la bandeja.
- Un scheduler persistente o fuera del backend.
- Push de recurrentes pendientes o de CDT por vencer (siguen en `docs/TODO.md`).
- Mandar resúmenes de varias semanas atrasadas.

## Orden de ejecución

1. [backend] Columna en `models.py` + migración con relleno — D44-1, D44-2.
   Depende de: —
2. [backend] `core/weekly_summary.py` y `main.py` — D44-3, D44-4, D44-5, D44-6, D44-7.
   Depende de: 1
3. [backend] Tests del job, del scheduler y de la migración — D44-1 a D44-7.
   Depende de: 2
4. [frontend] [P] `lib/pushSubscription.ts` con vitest, `PushSubscriptionSync` y `PushOptIn` — D44-8, D44-9.
   Depende de: —
5. [verif] `/run-tests`, `pnpm build` y revisión del diff.
   Depende de: 3, 4
6. [docs] `BUSINESS_RULES.md`, `ARCHITECTURE.md`, `API_REFERENCE.md`, `API_CONTRACT.md`,
   `hechos-por-fase.md`, `CHANGELOG.md`, `ROADMAP.md`, `VISION_FINANZAS_RESPONSABLES.md`, `TODO.md`.
   Depende de: 5

## Decisiones resueltas con el usuario (2026-12-22)

| Pregunta | Decisión |
|---|---|
| ¿Columna nueva en `users` (con migración) para recordar la última semana enviada? | Sí (D44-1). |

El resto de decisiones (D44-2 a D44-9) las propuso el agente; el dueño las revisa en la PR.
