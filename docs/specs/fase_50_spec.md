# Fase 50 — Rendimiento

> **Estado:** implementada (2026-12-27); aprobada por el dueño el mismo día.
> **Rama:** `fase-50-rendimiento`, desde `b9b5495`. Sin migración ni dependencias nuevas.
> **Origen:** auditoría `docs/PERFORMANCE.md` (2026-12-27). La Fase 48 sigue reservada para el cierre de mes.

## Problem Statement

En el móvil, el dashboard muestra sus datos a los 5,4 s con red lenta, y a los 6,5 s si pasaron más de 15 min desde el
último uso. El contenido salta mientras carga, registrar un gasto tarda el doble de lo que tarda en guardarse y la suite
del backend cuesta 8,4 min. El backend y la base de datos no son el problema.

## Solution

Implementar U1 a U8, U10 y T1 a T5 de la auditoría, un commit por tarea, midiendo antes y después en la misma máquina.

## User Stories

1. Como dueño, quiero abrir la app después de un rato sin pagar viajes extra, para ver mis cifras antes.
2. Como dueño, quiero tener dos pestañas abiertas sin que una le cierre la sesión a la otra.
3. Como dueño, quiero que el dashboard pida todo de una vez, para no esperar tandas de peticiones.
4. Como dueño, quiero que, si cambié mi zona horaria en otro equipo, los datos se corrijan solos.
5. Como dueño, quiero ver el formulario de login de inmediato y no perder lo que escribí mientras carga.
6. Como dueño, quiero la confirmación de un gasto en cuanto se guarda, aunque dispare una alerta.
7. Como dueño, quiero que nada se mueva bajo mi dedo mientras carga una pantalla.
8. Como dueño, quiero cargar muchos movimientos sin que la lista se ponga pesada.
9. Como desarrollador, quiero una suite rápida y con tiempos reales por test, para correrla más a menudo.

## Decisiones resueltas con el usuario (2026-12-27)

| ID | Decisión |
|---|---|
| Q1 | Dos pestañas que renuevan a la vez se turnan con un bloqueo del navegador (reemplaza la carrera aceptada el 2026-09-27) |
| Q2 | La última zona de la cuenta se recuerda en el dispositivo, en todas las pantallas que esperan la zona, y se borra al cerrar sesión |
| Q3 | El push de una alerta sale después de responder. Si el servidor se reinicia en ese instante se pierde; el aviso en la app no |
| Q4 | Los dos formularios de registro confirman y cierran al guardar. "Confirmar" un recurrente sigue esperando la recarga |
| Q5 | "Por revisar" reserva su hueco solo si la última vez había algo |
| Q6 | `/capture` alinea la tarjeta arriba en móvil y muestra huecos mientras carga; en escritorio sigue centrada |
| Q7 | `/recurring` muestra Reglas, Calendario y Sugerencias cuando "Por confirmar" cargó o falló |
| Q8 | El INP de "Cargar más" se mide con unas 300 filas: la página es de 50, no de 20 como decía la auditoría |
| Q9 | El arranque de Postgres (~7 s, lo paga el primer test) no cuenta para el límite de 2 s por test |
| Q10 | `docs/PERFORMANCE.md` y `.scratch/perf-2026-12-27/` entran en el PR |

Fijadas en el encargo: el token sigue en 15 min, a JS solo se expone la hora de vencimiento, y no hay merge ni despliegue.

## Implementation Decisions

### Sesión (U1)

- **D50-1 — Cookie de vencimiento.** Login, Google y refresh setean además `access_expires_at`: legible por JS, `Path=/`,
  mismos `Secure` y `SameSite`, valor = instante de vencimiento en segundos epoch y `Max-Age` = vida del token menos 30 s.
  Logout, baja de cuenta y el 401 de refresh la borran con las demás. Las otras tres cookies no cambian.
- **D50-2 — Renovar antes de pedir.** Con sesión (`csrf_token` presente) y sin `access_expires_at`, el interceptor de
  request espera una única renovación compartida. Decide **solo por presencia** de la cookie: comparar con el reloj del
  teléfono renovaría en cada petición si está adelantado. Las rutas `auth/*` no esperan. `X-CSRF-Token` se lee **después**
  de renovar, porque la renovación rota esa cookie.
- **D50-3 — Fallos.** Si la renovación da 401, se va a `/login` como hoy (nunca desde una pantalla de auth). Con error de
  red o 5xx la petición original sigue su curso y no hay redirección, para no expulsar a quien está sin conexión. El
  reintento tras un 401 se conserva como red de seguridad y usa la misma renovación compartida.
- **D50-4 — Turnos entre pestañas (Q1).** La renovación corre dentro de `navigator.locks`. Al obtener el bloqueo, si
  `access_expires_at` cambió desde que se pidió, otra pestaña ya renovó y no se repite. Sin esa API, se renueva como hoy.

### Dashboard y zona (U3)

- **D50-5 — Primera tanda.** `dashboard/summary` y `dashboard/budgets-progress` no esperan la zona cuando la URL no trae
  `?month=`. La lista de sobres se pide desde la página, no cuando se pinta la tarjeta de disponible.
- **D50-6 — Zona recordada (Q2).** Un módulo de `lib/` guarda en `localStorage` la última zona de la cuenta. `useTimezone`
  la usa mientras llega `users/me` y con ella `ready` es verdadero. Ajustes muestra solo la zona de la cuenta, nunca la
  recordada. Se borra al cerrar sesión y al borrar la cuenta. Sin almacenamiento, se espera como hoy.
- **D50-7 — Corrección.** Si `users/me` trae otra zona, se guarda y se invalidan los datos que dependen de un rango,
  incluidas las claves que no llevan las fechas (categorías del dashboard y desglose por cuenta). Una respuesta en vuelo con
  el rango viejo no puede quedar en caché. En Transacciones, las fechas sembradas desde un preset se recalculan.
- **D50-8 — Sin parpadeos.** Las tarjetas con moneda y el formulario de ingreso esperado siguen en hueco hasta que llegan
  `summary` y `users/me`, que salen en la misma tanda: nunca se muestra una moneda por defecto ni el formulario por error.

### Carga inicial (U2, U4)

- **D50-9 — Íconos por nombre.** Los 20 íconos del catálogo se importan por nombre desde un mapa en `lib/`. Un ícono
  desconocido usa el `fallback` actual. La API no permite elegir ícono y el historial del catálogo no tiene otros.
- **D50-10 — Login en el HTML.** Solo los dos avisos que leen la URL quedan en `<Suspense>`; el formulario va fuera. Al
  enviar se leen los valores reales de los campos, para no perder lo escrito o autocompletado antes de que cargue el JS.

### Registro (U5, U6)

- **D50-11 — Push después de responder (Q3).** Crear o editar un gasto y confirmar un recurrente guardan el aviso dentro de
  la petición y dejan el envío para `BackgroundTasks`, con sesión propia. El envío recibe el id del aviso, no el objeto. La
  limpieza de suscripciones 404/410 y el log de errores no cambian. El resumen semanal sigue enviando en el momento.
- **D50-12 — Confirmar primero (Q4).** `TransactionCaptureForm` y `TransactionModal` leen el nombre del sobre, muestran el
  aviso, cierran y luego invalidan sin `await`. Invalidan las mismas claves. Onboarding de ingreso y recurrentes no cambian.

### Saltos de layout (U8)

- **D50-13 — "Por revisar" (Q5).** El dispositivo recuerda si la última vez había pendientes, con el mismo módulo de
  D50-6. Si los había, la franja reserva su alto mientras carga.
- **D50-14 — Tarjetas del dashboard.** Los huecos de las tarjetas miden lo mismo que su contenido habitual en móvil.
- **D50-15 — `/capture` (Q6).** Tarjeta arriba por debajo de `sm`; huecos para cuenta, sobre y una cuadrícula de
  categorías. El campo de monto funciona desde el principio.
- **D50-16 — `/recurring` (Q7).** Las secciones siguientes se montan cuando "Por confirmar" cargó o falló, pero sus
  peticiones salen todas a la vez, desde la página.
- **D50-17 — Menú lateral.** En móvil arranca plegado por CSS desde el primer pintado; en escritorio sigue abierto.

### Listas y sugerencias (U7, U10)

- **D50-18 — Filas memorizadas.** La fila de transacción y la de transferencia pasan a componentes con `memo`, con
  funciones estables y nombres ya resueltos. Que baste con esto es hipótesis: se mide antes de seguir.
- **D50-19 — Sin N+1.** La respuesta de una transacción no lee la relación `category`. El contrato no cambia: el campo
  sigue siendo `null`.
- **D50-20 — Sugerencias.** Se piden solo las columnas necesarias. Un filtro en SQL solo se usa si es equivalente a
  `normalizar_nombre` (sin mayúsculas ni espacios de más): agrupar por el texto crudo perdería sugerencias. Los tests no cambian.

### Tests y build (T1 a T5)

- **D50-21 — bcrypt barato (T1).** 4 rondas solo desde `conftest.py`. Un test comprueba el coste normal de la app en un
  proceso aparte, sin `conftest`.
- **D50-22 — `--durations` real (T4).** freezegun ignora los módulos de pytest, sin tocar los archivos que lo usan.
- **D50-23 — Dockerfile (T2).** Se construye en la etapa donde se instalan las dependencias.
- **D50-24 — Tests lentos (T3, Q9).** Primero se mide el `TRUNCATE`; después se decide. No se quita cobertura de
  concurrencia ni de migraciones.
- **D50-25 — Tests de `lib/` (T5).** Renovación de sesión y `validateAmountText`, sin tests de componentes.

### Medición

- **D50-26 — Línea base propia.** Se repite la auditoría en esta máquina antes de tocar código y se compara solo contra
  ella. Se guardan las imágenes de base para repetirlas como control si una cifra es dudosa. Se mide en serie, sin agentes
  trabajando. Corrección de reloj: el desfase sigue (9,09 % y saltos de +2,93 s, comprobado el 2026-12-27).
- **D50-27 — Ajustes del arnés.** Las sesiones frescas del arnés llevan `access_expires_at` y las vencidas no; sin esto se
  mediría una renovación falsa. U5 se mide por HTTP real, con otra petición seguida en la misma conexión: `TestClient`
  espera a las tareas en segundo plano y ocultaría la mejora. Los scripts no cambian qué miden ni sus objetivos.

## Terminado cuando

| Tarea | Criterio |
|---|---|
| U1 | Abrir `/` con sesión vencida no produce ningún 401 y el LCP con caché es ≤ 3.050 ms |
| U2 | Ningún chunk trae lucide completo, el JS inicial de `/` es ≤ 250 KB y las 20 categorías muestran su ícono |
| U3 | `dashboard/summary` sale en la primera tanda y el LCP con caché es ≤ 2.000 ms |
| U4 | El HTML de `/login` incluye el formulario y su LCP es ≤ 2.000 ms |
| U5 | Con un push de 2 s, el POST que cruza el umbral tarda ≤ 50 ms y el aviso llega |
| U6 | La confirmación sale ≤ 100 ms después de la respuesta del POST y las cifras se actualizan solas |
| U7 | INP ≤ 200 ms con unas 300 filas y `movements/` hace ≤ 6 consultas con cualquier `limit` |
| U8 | CLS ≤ 0,1 en las 5 repeticiones de `/`, `/capture`, `/recurring` y `/transactions` |
| U10 | p95 ≤ 60 ms con 10.000 transacciones y las mismas sugerencias |
| T1 | Suite ≤ 150 s y un test protege el coste normal de bcrypt |
| T2 | Imagen sin caché ≤ 53 s y no crece |
| T3 | Causa medida y ningún test, salvo los de migración y el arranque del contenedor, supera 2 s |
| T4 | `--durations=10` coincide con una medición independiente |
| T5 | Hay pruebas de la renovación con varios 401 a la vez y de la validación de montos |

Si tras 3 enfoques una tarea no cumple, se conserva solo si la mejora es medible y nada se rompe; si no, se revierte y se
anota.

## Testing Decisions

Se prueba comportamiento observable, por los puntos de prueba que ya existen: la API en el backend, `lib/` en vitest y el
navegador para lo visual.

- **pytest:** cookie nueva en login, Google, refresh, logout, baja y 401 (D50-1); el test que exige exactamente tres cookies
  pasa a cuatro. Envío posterior con 404/410, error y sin VAPID, al crear, editar y confirmar (D50-11). Consultas de
  `movements/` con varios `limit` (D50-19). Sugerencias con acentos y mayúsculas distintas (D50-20). Coste de bcrypt
  (D50-21).
- **vitest:** varios 401 a la vez, renovación previa, CSRF nuevo tras renovar, 401 frente a error de red, y dos pestañas con
  y sin `navigator.locks` (D50-2 a D50-4). Zona y pendientes recordados, con almacenamiento bloqueado o corrupto (D50-6,
  D50-13). Los íconos del catálogo del backend existen en el mapa (D50-9). `validateAmountText` (D50-25).
- **Navegador, a 412 y 1440 px:** D50-5, D50-7, D50-8, D50-10 y D50-12 a D50-18, porque no hay tests de componentes.
- **Medición:** la tabla "Terminado cuando", más las páginas y endpoints no tocados, para detectar regresiones (D50-22 a
  D50-24, D50-26, D50-27).

## Out of Scope

- U9 (pool para 80 usuarios), CI, tests de componentes y E2E.
- Cambiar la vida del token o la protección de las cookies existentes.
- Teléfono real, Safari, Funnel y latencia del servicio push real: no se pueden medir aquí. El PR dirá qué probar a mano.

## Orden de ejecución

Cada agente trabaja en su propio worktree, creado desde la rama de la fase. Como máximo 4 a la vez, por la memoria de la
máquina. El orquestador integra los commits de uno en uno y mide al terminar cada ola. **Cambio respecto al encargo:** U7
pasa de la ola 3 a la 2, porque U3 y U7 editan la página de Transacciones.

1. [verif] Línea base completa y ajustes del arnés — D50-26, D50-27.
   Depende de: —
2. [backend] T1: bcrypt barato en tests — D50-21.
   Depende de: 1
3. [backend] T4: `--durations` real — D50-22.
   Depende de: 2
4. [frontend] [P] U2: íconos por nombre — D50-9.
   Depende de: 3
5. [frontend] [P] U4: login en el HTML — D50-10.
   Depende de: 3
6. [backend] [P] U5: push después de responder — D50-11.
   Depende de: 3
7. [frontend] [P] U6: confirmar primero — D50-12.
   Depende de: 3
8. [backend] [P] U7, parte API: sin N+1 — D50-19.
   Depende de: 3
9. [frontend] [P] U7, parte lista: filas memorizadas; se integra con el paso 8 en un solo commit — D50-18.
   Depende de: 3
10. [backend] [P] U10: sugerencias — D50-20.
    Depende de: 3
11. [infra] [P] T2: Dockerfile — D50-23.
    Depende de: 3
12. [verif] [P] T5: tests de `lib/` — D50-25.
    Depende de: 3
13. [backend] [P] U1, parte API: cookie de vencimiento, `API_REFERENCE.md` y `API_CONTRACT.md` — D50-1.
    Depende de: 3
14. [frontend] U1, parte cliente; se integra con el paso 13 en un solo commit — D50-2 a D50-4.
    Depende de: 12, 13
15. [frontend] U3: primera tanda y zona recordada — D50-5 a D50-8.
    Depende de: 7, 9, 14
16. [frontend] U8: saltos de layout — D50-13 a D50-17.
    Depende de: 15
17. [backend] T3: tests lentos — D50-24.
    Depende de: 16
18. [verif] Medición final, `/run-tests`, `pnpm build`, navegador, `/code-review` y `security-reviewer` por U1 — D50-26.
    Depende de: 17
19. [docs] `BUSINESS_RULES.md`, `STATE_AND_FETCHING.md`, `ARCHITECTURE.md`, `docs/agents/`, `CHANGELOG.md`, `ROADMAP.md`,
    `TODO.md` y tabla de antes y después en `docs/PERFORMANCE.md` — D50-1 a D50-27.
    Depende de: 18

## Estado de las tareas

Estados: pendiente, en curso, hecha, bloqueada. Se actualiza al terminar cada tarea, con sus cifras y su commit.

| Tarea | Estado | Antes | Después | Commit | Notas |
|---|---|---|---|---|---|
| Línea base | hecha | `b9b5495` | – | `c829770` | Mediana de 5 cargas; reproduce la auditoría. Las cifras están en la columna "Antes" de cada tarea |
| T1 | hecha | suite 499 s | 124 s con T3 (152,5 s sola; peor 124,5; 3 corridas) | `2716a9c` | 1.124 tests. Un test en proceso aparte vigila que la app siga en 12 rondas |
| T4 | hecha | "1.773.571.509 s" | 5,25 s | `b9eb57b` | Los 12 tiempos mayores coinciden con una medición independiente |
| U2 | hecha | JS inicial de `/` 419 KiB | 232 KiB | `9aa04f0` | `/capture` 397 → 208, `/analytics` 525 → 338. Los 20 íconos del catálogo se ven |
| U4 | hecha | LCP 3.260 ms | 1.848 ms (peor 1.920) | `99f751d` | El HTML trae el formulario |
| U5 | hecha | 2.026 ms (peor 2.037) | 33 ms (peor 34) | `8f2a896` | Con push simulado de 2 s: 5 de 5 envíos y avisos |
| U6 | hecha | Registrar → aviso 1.412 ms | 903 ms; 85 ms tras el POST (peor 91) | `0cca6c9` | El tiempo tras el POST se mide dentro de la página |
| U7 | hecha | INP 279 ms (peor 288); 19 y 26 consultas | INP 79 ms (peor 87); 5 consultas | `bbee8db` | Hasta 300 filas. Renders de fila al cargar más ×5: 20.763 → 405 |
| U10 | hecha | p95 172 ms | p95 50 ms (mediana 46) | `111e57f` | Segundo enfoque; el primero (solo menos columnas) dejaba 112 ms. 271 sugerencias idénticas en 250 usuarios aleatorios |
| T2 | hecha | 65,6 s (peor 99,1) | 41,8 s (peor 43,5) | `dfc503d` | 4 builds sin caché de cada versión, alternados. Imagen: 78,0 MB en ambas. Cambio de una línea: 24,5 → 25,5 s |
| T5 | hecha | 108 tests en `lib/` | 131 | `fea5bf4` | 23 tests, escritos y pasados contra el `api.ts` anterior a U1 |
| U1 | hecha | LCP vencida con caché 3.596 ms | 2.432 ms (peor 2.496) | `3734345` | Ningún 401: 13 peticiones y 1 renovación (antes, 21). Dos pestañas vencidas a la vez: 1 renovación |
| U3 | hecha | LCP con caché 2.436 ms | 1.780 ms (peor 1.804) | `be6f64d` | Sin caché: 5.360 → 3.784 ms |
| U8 | hecha | CLS 0,274 / 0,387 / 0,354 / 0,188 | 0,090 / 0,015 / 0 / 0 (mediana = peor) | `2758976` | `/`, `/capture`, `/recurring`, `/transactions`. `/` con caché: 0,027. Ver Desviaciones |
| T3 | hecha | `TRUNCATE` ~460 ms | ~46 ms | `925f3a3` | Causa: `fsync` por cada tabla. Superan 2 s un test de migración (2,2 s) y el arranque del contenedor (4,3 s) |

## Desviaciones

- **D50-20.** El texto decía que `normalizar_nombre` quita acentos. La de recurrentes los conserva (D15, Fase 37), así que
  "Póliza" y "Poliza" siguen sin agruparse. Se mantiene el comportamiento actual y un test lo fija.
- **D50-3.** Solo un 401 de `auth/refresh` lleva a `/login`; antes lo hacía cualquier error, incluida la falta de red.
- **D50-10.** Los campos de login son no controlados, en vez de sincronizar el estado con las refs al enviar: un render
  intermedio borraba lo autocompletado antes de cargar el JS.
- **D50-12.** Las invalidaciones se disparan antes del aviso, en el mismo instante, para que un fallo posterior no las salte.
- **D50-7.** Cambiar la zona en Ajustes usa la misma corrección que la zona recordada; la lista anterior de claves estaba
  duplicada y no incluía recurrentes ni CDT.
- **D50-13 y D50-14.** La primera visita a `/` en un dispositivo no sabe si habrá pendientes, así que ahí queda casi todo
  el CLS (0,09). Con saldo positivo o sin recurrentes da 0,089 a 0,101; en visitas siguientes, 0,038 como máximo.
- **D50-15.** Si fallan las categorías, `/capture` lo dice en vez de quedarse en "Cargando categorías…".
- **Reparto.** Los subagentes no pueden usar git fuera de este worktree: dejan los archivos y el orquestador hace el commit.

## Cierre

- Las 27 decisiones están implementadas; ninguna tarea quedó bloqueada. Medición final completa en `docs/PERFORMANCE.md`.
- 1.124 tests de backend, 158 de frontend, lint, formato y build en verde.
- `security-reviewer` sobre U1: sin defectos. `/code-review`: tres hallazgos, corregidos y probados en navegador (envío del
  login antes de cargar el JS, espera sin límite entre pestañas y comparación de zona entre pestañas).
- Comprobado en Chromium a 412 y 1440 px, tema oscuro: sesión vencida con dos pestañas, zona recordada errónea, cambio de
  zona, registro desde `/capture` y el modal, editar, borrar y cerrar sesión. Sin probar: un teléfono real y el tema claro.
