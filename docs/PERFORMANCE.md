# Rendimiento de Oikos

Historial de mediciones y mejoras. Contiene la progresión, el resultado de la Fase 50 y, desde "Resumen de la auditoría", la auditoría original.

## Progresión

Medianas de la medición completa, con las bases de 10.000 transacciones, Slow 4G y CPU 4×. Al medir de nuevo, agrega una columna y guarda la salida en `.scratch/perf-2026-12-27/resultados/<nombre>/`. Compara solo mediciones de la misma máquina.

| Medida | 2026-12-27, antes (`b9b5495`) | 2026-12-27, Fase 50 (`2758976`) |
|---|---|---|
| LCP de `/` sin caché / con caché | 5.360 / 2.436 ms | 3.784 / 1.780 ms |
| LCP de `/` con sesión vencida, sin caché / con caché | 6.528 / 3.596 ms | 4.452 / 2.432 ms |
| LCP de `/login` / `/capture` | 3.260 / 3.872 ms | 1.848 / 3.416 ms |
| LCP de `/transactions` / `/analytics` | 4.204 / 4.868 ms | 3.100 / 3.564 ms |
| CLS de `/` / `/capture` / `/recurring` / `/transactions` | 0,274 / 0,387 / 0,354 / 0,188 | 0,090 / 0,015 / 0 / 0 |
| JS inicial de `/` / `/capture` / `/analytics` | 419 / 397 / 525 KiB | 232 / 208 / 338 KiB |
| Registrar gasto → aviso | 1.412 ms | 903 ms |
| INP de "Cargar más" | 279 ms | 79 ms |
| p95 de sugerencias de recurrentes | 172 ms | 50 ms |
| Suite del backend | 499 s | 124 s |
| Imagen del frontend sin caché | 65,6 s | 41,8 s |

Los archivos de `resultados/` llevan los tiempos crudos: en API e INP hay que multiplicarlos por 1,091 para corregir el reloj de esta máquina (sección 1).

## Resultado de la Fase 50 (2026-12-27)

Las 14 tareas del alcance (U1 a U8, U10 y T1 a T5) cumplen su criterio. U9 quedó fuera por decisión del dueño. Todo se midió en la misma máquina, con las mismas bases y la misma corrección de reloj, contra una línea base nueva de `b9b5495`. Mediana / peor.

| Página | LCP antes (ms) | LCP después | Datos listos antes | Después | CLS antes | Después |
|---|---|---|---|---|---|---|
| `/login` | 3.260 / 3.512 | **1.848** / 1.920 | – | – | 0 | 0 |
| `/` | 5.360 / 5.384 | **3.784** / 3.796 | 5.387 | 4.291 | 0,274 | **0,090** |
| `/` con sesión de más de 15 min | 6.528 / 6.548 | **4.452** / 4.464 | 6.520 | 4.943 | 0,274 | **0,090** |
| `/` con caché | 2.436 / 2.460 | **1.780** / 1.804 | 2.476 | 2.290 | 0,274 | **0,027** |
| `/` con caché y sesión de más de 15 min | 3.596 / 3.608 | **2.432** / 2.496 | 3.625 | 2.941 | 0,274 | **0,027** |
| `/capture` | 3.872 / 3.884 | **3.416** / 3.428 | 4.538 | 3.510 | 0,387 | **0,015** |
| `/transactions` | 4.204 / 4.228 | **3.100** / 3.104 | 5.557 | 4.479 | 0,188 | **0** |
| `/recurring` | 2.048 / 2.052 | 1.964 / 1.984 | 5.043 | 3.973 | 0,354 | **0** |
| `/budgets` (no tocada) | 2.040 / 2.048 | 1.976 / 1.980 | 4.763 | 3.684 | 0 | 0 |
| `/analytics` (no tocada) | 4.868 / 4.884 | 3.564 / 3.592 | 4.844 | 3.546 | 0 | 0 |

| Medida | Antes | Después | Meta |
|---|---|---|---|
| JS inicial de `/` | 419 KiB | **232 KiB** | ≤ 250 |
| Registrar gasto → aviso | 1.412 ms | **903 ms** (85 tras el POST) | ≤ 100 tras el POST |
| Gasto que cruza un umbral, con push de 2 s | 2.026 ms | **33 ms** | ≤ 50 |
| INP de "Cargar más" | 279 / 288 ms | **79 / 87 ms** | ≤ 200 |
| Consultas de `movements/` (20 y 100 filas) | 19 y 26 | **5 y 5** | ≤ 6 |
| `recurring/suggestions` con 10.000 transacciones, p95 | 172 ms | **50 ms** | ≤ 60 |
| Login: enviar → dashboard con datos | 4.797 ms | 3.597 ms | – |
| Suite del backend | 499 s | **124 s** | ≤ 150 |
| Imagen del frontend sin caché | 65,6 s | **41,8 s** | ≤ 53 |

### Qué se implementó

| Tarea | Cambio | Commit |
|---|---|---|
| U1 | La sesión se renueva antes de pedir datos, guiada por la cookie `access_expires_at`; las pestañas se turnan | `3734345` |
| U2 | Los 20 íconos del catálogo se importan por nombre, no la librería entera | `9aa04f0` |
| U3 | El resumen y los presupuestos no esperan la zona horaria, y el dispositivo recuerda la última | `be6f64d` |
| U4 | El formulario de login va en el HTML; solo los avisos esperan al JS | `99f751d` |
| U5 | El push de presupuestos se envía después de responder | `8f2a896` |
| U6 | El aviso sale sin esperar a que se recarguen las cifras | `0cca6c9` |
| U7 | Filas memorizadas en Transacciones y una consulta menos por cada categoría | `bbee8db` |
| U8 | Huecos con la altura real y menú plegado por CSS en móvil | `2758976` |
| U10 | Primero se leen solo las fechas; completos, solo los grupos con un salto de casi un año | `111e57f` |
| T1 | bcrypt de 4 rondas, solo en los tests | `2716a9c` |
| T2 | El frontend se instala y se construye en la misma etapa de Docker | `dfc503d` |
| T3 | El Postgres desechable de la suite no hace `fsync` | `925f3a3` |
| T4 | freezegun ya no congela el reloj de pytest | `b9eb57b` |
| T5 | Tests de la renovación de sesión y de la validación de montos | `fea5bf4` |

Las decisiones y los intentos descartados están en `docs/specs/fase_50_spec.md`.

### Lo que queda

**Lo que sigue por encima de los objetivos generales de abajo:** el LCP de la primera visita sin caché en `/` (3,8 s), `/capture`, `/transactions` y `/analytics` pasa de 2,5 s, y los datos tardan más de 3 s. Con Slow 4G cada viaje cuesta 0,56 s y quedan el HTML, el JS y la API. Bajarlo más pide renderizar datos en el servidor, que no entraba en la fase.

**El reloj saltó más durante la medición final:** una de cada cinco repeticiones del login mostró 7,2 s. En reloj monótono duró lo mismo que las demás (2.696 ms).

## Resumen de la auditoría

Fecha: 2026-12-27. Commit medido: `b9b5495`, antes de la Fase 50 y sin cambiar código.

- **El backend y la base de datos no son el problema.** Con 10.000 transacciones, casi todos los endpoints responden en menos de 25 ms.
- **El coste está en la primera carga del móvil.** El dashboard muestra sus datos a los 5,4 s con red lenta, y a los 6,5 s si pasaron más de 15 min desde el último uso.
- **La causa mayor es un solo import.** `CategoryIcon.tsx` mete toda la librería de íconos (189 KB comprimidos). Corregirlo en una copia de prueba bajó el LCP de 5,36 a 4,31 s.
- **La pantalla salta al cargar.** El CLS llega a 0,39 en `/capture`, 0,35 en `/recurring` y 0,27 en el dashboard; el límite es 0,1.
- **La suite del backend tarda 8,4 min y el 71 % es bcrypt.** Con hash barato en tests bajó a 2,4 min.

## 0. Reconocimiento

| Área | Estado |
|---|---|
| Backend | FastAPI 0.136.3, SQLAlchemy 2.0.50, Pydantic 2.13.4, uvicorn 0.49.0 (un proceso), Python 3.12 |
| Frontend | Next.js 16.2.9 (App Router, `standalone`), React 19.2.4, TanStack Query 5, Recharts 3, Tailwind 4, Node 22 |
| Base de datos | PostgreSQL 16 (alpine); Alembic migra al arrancar |
| Despliegue | Docker Compose en una máquina propia, publicado con Tailscale Funnel |
| Build | `docker build` por servicio; `pnpm build` es además el único typecheck |
| Tests | `pytest` (Postgres con testcontainers) y `vitest` (solo `lib/`) |

**Flujos:** registro rápido, dashboard, presupuestos y alertas, login y onboarding están implementados. El resumen semanal también, pero no es una pantalla: es un aviso que genera un job.

**Lo que no existe:**

- CI: descartado a propósito en `docs/ROADMAP.md`, aunque sigue como casilla abierta en `docs/TODO.md`.
- Tests E2E y de componentes: descartados en el mismo punto del ROADMAP.
- Seed con volumen: `seed.py` crea unas 77 transacciones. Para esta auditoría lo amplié con un script aparte.
- Métricas de rendimiento: solo hay un `duration_ms` por petición en el log.
- Proveedor de cobertura en vitest.

## 1. Condiciones de medición

- **Hardware:** Ryzen 5 3600 (12 hilos), 7,7 GiB de RAM para WSL2 (kernel 6.18), Docker 29.6.1. Es un PC de escritorio, no la máquina de producción.
- **Entorno:** imágenes de producción construidas desde una copia del commit. Red, Postgres y contenedores propios (`oikos-perf-*`). No se tocaron ni producción ni sus volúmenes.
- **Datos:** bases de 100, 1.000 y 10.000 transacciones repartidas en 24 meses, 150 presupuestos, 7 sobres y gastos pagados con sobre. Sin transferencias.
- **Proxy:** Caddy con TLS y HTTP/2 en un único origen, para imitar Funnel.
- **Móvil simulado:** Chromium sin ventana, 412×823, CPU 4× más lenta, 562,5 ms de latencia por petición y 1,47 Mbps. Son los valores "Slow 4G" de Lighthouse aplicados con DevTools.
- **Repeticiones:** 5 contextos nuevos por escenario; en la API, 5 rondas de 30 peticiones. Se da mediana y peor caso.
- **Scripts y pasos:** `.scratch/perf-2026-12-27/`.

**El reloj de la máquina falsea los tiempos.** Corre un 9 % lento desde el arranque y se corrige a saltos de +2,9 s cada 32 s. Tratamiento:

- API e INP: corregidos ×1,091.
- Cargas de página: sin corregir. La red simulada usa el mismo reloj, así que valen en condiciones nominales; la parte de CPU puede ser hasta un 9 % mayor.
- Tiempos por flujo: 4 muestras salieron 2,92 s más largas por un salto. Se les restó y coinciden con las demás.
- Planes SQL y tiempos de BD: sin corregir.
- Builds, arranque y lint: medidos con un reloj no afectado. Los de pytest tienen un error de ±3 s.

**Límites:** no se midió en un teléfono real, ni en Safari, ni a través de Funnel. El service worker estuvo desactivado en todas las cargas. El TTFB de las cargas (565 ms) es casi todo latencia simulada; el servidor entrega el HTML en 1,2 ms.

## 2. Línea base

### Carga de páginas (10.000 transacciones; mediana / peor)

"Datos listos" es cuando desaparecen los indicadores de carga. En `/login` y `/register` no aplica.

| Página | FCP (ms) | LCP (ms) | Datos listos (ms) | CLS | TBT (ms) |
|---|---|---|---|---|---|
| Objetivo | ≤ 1.800 | ≤ 2.500 | ≤ 3.000 | ≤ 0,1 | ≤ 200 |
| `/login` | 3.148 / 3.160 | **3.148** / 3.160 | – | 0 | 0 |
| `/register` | 1.416 / 1.860 | 1.416 / 1.860 | – | 0 | 6 / 31 |
| `/` | 2.052 / 2.060 | **5.360** / 5.372 | **5.380** / 5.396 | **0,274** | 173 / 177 |
| `/` con sesión de más de 15 min | 2.048 / 2.064 | **6.500** / 6.524 | **6.529** / 6.567 | **0,274** | 180 / 195 |
| `/` con caché | 692 / 696 | 2.464 / 2.484 | 2.463 / 2.530 | **0,274** | 192 / 224 |
| `/` con caché y sesión de más de 15 min | 692 / 696 | **3.612** / 3.636 | **3.624** / 3.675 | **0,274** | 195 / 224 |
| `/capture` | 1.924 / 1.932 | **3.876** / 3.888 | **4.510** / 4.541 | **0,387** | 120 / 125 |
| `/budgets` | 2.036 / 2.044 | 2.036 / 2.044 | **4.781** / 4.800 | 0 | 207 / 222 |
| `/transactions` | 2.048 / 2.060 | **4.216** / 4.220 | **5.557** / 5.565 | **0,188** | 236 / 239 |
| `/analytics` | 2.076 / 2.076 | **4.864** / 4.960 | **4.848** / 4.929 | 0 | **544** / 614 |
| `/recurring` | 2.048 / 2.056 | 2.048 / 2.056 | **5.028** / 5.063 | **0,354** | 236 / 252 |

El volumen de datos no cambia la carga: el LCP del dashboard es 5.372, 5.352 y 5.360 ms con 100, 1.000 y 10.000 transacciones.

*Objetivos:* LCP y CLS son los del encargo. FCP y TBT son los umbrales "bueno" de Lighthouse. "Datos listos" en 3 s deja medio segundo tras el LCP para la última petición.

### Interacciones (mediana / peor)

| Acción | INP (ms), objetivo ≤ 200 | Tiempo hasta el resultado (ms) | Objetivo |
|---|---|---|---|
| Abrir el botón "+" | 44 / 44 | – | – |
| Abrir "Gasto rápido" | 105 / 105 | 121 / 129 | ≤ 200 |
| Teclear el monto | 44 / 44 | – | – |
| Elegir categoría | 52 / 61 | – | – |
| **Registrar gasto → confirmación** | 70 / 70 | **1.414** / 1.416 (el POST, 677) | ≤ 750 |
| Cambiar de mes | 35 / 35 | 770 / 781 | ≤ 800 |
| Dashboard → Transacciones | 79 / 87 | 1.243 / 1.258 | ≤ 1.300 |
| **"Cargar más" (hasta 120 filas)** | **279** / 410 | – | – |
| Analítica: "Este año" | 26 / 26 | 931 / 958 | ≤ 1.000 |
| Abrir formulario de presupuesto | 105 / 105 | – | – |
| Abrir avisos (resumen semanal) | 113 / 122 | – | – |
| Login: enviar → dashboard con datos | 35 / 35 (teclear) | 4.808 / 4.820 | ≤ 3.500 |
| Onboarding: carga → primer paso | – | 4.645 / 5.037 | ≤ 3.000 |
| Onboarding: moneda → ingreso | 35 / 35 | 856 / 862 | ≤ 900 |
| Onboarding: registrar → dashboard | – | 1.357 / 1.391 | ≤ 750 |

*Objetivos:* un viaje de red simulado cuesta unos 565 ms. Cada acción debería costar un viaje más un pequeño margen, no dos.

### JavaScript, recursos y navegador

| Métrica | Actual | Objetivo | Cómo se midió |
|---|---|---|---|
| JS inicial de `/` (gzip) | 419 KB | ≤ 250 KB | Scripts del HTML |
| JS inicial de `/capture` | 397 KB | ≤ 250 KB | Ídem |
| JS inicial de `/analytics` | 525 KB | ≤ 350 KB | Ídem |
| JS inicial de `/login` | 201 KB | ≤ 200 KB | Ídem |
| JS total de `/` con precargas | 589 KB, 90 peticiones | ≤ 400 KB | Navegador |
| Dependencias más pesadas | lucide 189 KB (en dos chunks casi iguales), Recharts 114 KB, react-dom 69 KB | lucide ≤ 10 KB | Chunks del build |
| Fuentes | Una precargada de 27 KB, `swap`, propia | Mantener | Build |
| Imágenes | Solo íconos de la PWA (8 KB) | Mantener | `public/` |
| Caché de `/_next/static` | `immutable`, 1 año; segunda visita con 0 KB de JS | Mantener | Cabeceras y navegador |
| Compresión | gzip en el frontend; ninguna en la API (respuesta mayor: 17 KB) | Suficiente | Cabeceras |
| Re-renders en reposo | 0 en 5 s | 0 | Hook de React DevTools |
| Re-renders en 5 × "Cargar más" | 20.763, unos 18.378 sin cambios en props ni estado (aproximado) | ≤ 3.000 | Ídem |
| Memoria tras 200 navegaciones | 13,1 → 13,8 MB; nodos estables en 1.004 | Sin crecimiento sostenido | Heap tras forzar el recolector |
| Errores de consola | 0 (salvo los 401 esperados al renovar sesión) | 0 | Todos los flujos |

No se encontraron fugas de memoria.

### API (un cliente; p50 / p95 / peor, en ms)

| Endpoint | 100 tx | 10.000 tx | Consultas SQL |
|---|---|---|---|
| `POST auth/login` | 205 / 226 / 226 | 209 / 228 / 228 | – |
| **`recurring/suggestions`** | 8 / 12 / 14 | **161 / 170 / 184** | 5 |
| `POST transactions/` (gasto) | 19 / 20 / 33 | 23 / 26 / 43 | – |
| `cashflow-series`, 24 meses | 6 / 7 / 8 | 19 / 21 / 24 | 3 |
| `movements/?limit=20` | 13 / 14 / 15 | 18 / 19 / 76 | 19 |
| `dashboard/summary` | 14 / 15 / 69 | 14 / 15 / 16 | 14 |
| `funds/` | 12 / 13 / 17 | 12 / 13 / 14 | 10 |
| `DELETE transactions/{id}` | 10 / 11 / 67 | 10 / 13 / 103 | – |
| `category-distribution`, 24 meses | 5 / 5 / 6 | 10 / 10 / 11 | 2 |
| `auth/refresh` (n=20) | no medido | 9 / – / 14 | – |
| `dashboard/budgets-progress` | 8 / 9 / 61 | 9 / 10 / 64 | 6 |
| `transactions/?limit=5` | 8 / 9 / 11 | 9 / 10 / 11 | 5 a 9 |
| Los demás de lectura | ≤ 8 / ≤ 9 | ≤ 8 / ≤ 9 | 1 a 5 |
| Cálculo del resumen semanal (n=50) | 1,5 / – / 17 | 1,8 / – / 11 | – |

*Objetivo:* p95 ≤ 50 ms en lecturas y ≤ 100 ms en escrituras; así el servidor pesa menos de una décima parte de un viaje de red móvil. El login queda fuera: su coste es bcrypt y es intencional.

`auth/refresh` con 100 transacciones no se midió porque no depende del volumen.

### Base de datos

- **Consultas lentas:** la más lenta tardó 15 ms (la de sugerencias; 5 ms en Postgres). La siguiente, `cashflow-series` de 24 meses, 12 ms.
- **Índices faltantes:** ninguno necesario. `EXPLAIN` muestra que las consultas del mes usan `ix_transactions_user_id_date`. Hay recorridos completos solo cuando se pide casi toda la tabla, y ahí son lo correcto.
- **N+1:** uno confirmado, ver U7.
- **Índice redundante:** `ix_transactions_id` duplica la clave primaria (240 KB). Coste despreciable; no merece tarea.

### Usuarios concurrentes (10.000 transacciones, 12 s por nivel)

| Usuarios | p50 / p95 / peor (ms) | Errores |
|---|---|---|
| 1 | 6 / 14 / 73 | 0 |
| 5 | 29 / 57 / 123 | 0 |
| 10 | 62 / 114 / 191 | 0 |
| 20 | 122 / 229 / 338 | 0 |
| 40 | 257 / 473 / 918 | 0 |
| 80 | ~30.000 | 36 de 126 (500, pool de conexiones agotado) |

Rendimiento máximo aproximado: 110 a 165 peticiones/s (con ±25 % de error por el reloj). *Objetivo:* 0 errores con 10 usuarios, muy por encima del uso real. Se cumple.

### Tests, build y despliegue (mediana / peor)

| Métrica | Actual | Objetivo | n |
|---|---|---|---|
| **Suite del backend (1.102 tests)** | **501 s** / 509 s | ≤ 150 s | 5 |
| Tests inestables | 0 | 0 | 5 |
| Cobertura del backend | 96 % | ≥ 95 % | 1 |
| Vitest (108 tests) | 1,1 / 1,3 s | ≤ 5 s | 5 |
| Cobertura del frontend | No medido: falta el proveedor | – | – |
| `pnpm install` en frío / caliente | 8,5 / 10,5 s; 2,4 / 2,5 s | Mantener | 3 / 5 |
| `next build` en frío / con caché | 16,1 / 18,1 s; 15,8 / 16,4 s | ≤ 20 s | 5 |
| Imagen frontend sin caché | 58 / 63 s | ≤ 60 s | 5 |
| Imagen frontend tras cambiar una línea | 33 / 38 s | ≤ 30 s | 5 |
| Imagen backend sin caché | 40 / 42 s | ≤ 60 s | 5 |
| Imagen backend tras cambiar una línea | 1,8 / 2,0 s | Mantener | 5 |
| Tamaño de imagen backend / frontend | 373 / 326 MB | Mantener | 1 |
| Arranque backend / frontend | 2,2 / 2,2 s; 1,0 / 1,2 s | ≤ 5 s | 5 |
| Memoria en reposo tras arrancar | Backend ~88 MB, frontend 35–46 MB | ≤ 150 MB | 5 |
| Memoria del backend tras la carga | 130 MB | ≤ 200 MB | 1 |
| CPU en reposo | Backend 0,1 %, frontend 1,2 % | ≤ 2 % | 1 |
| ESLint | 9,0 / 10,2 s | ≤ 15 s | 5 |
| Ruff sin caché | 0,02 / 0,07 s | Mantener | 5 |

*Objetivos:* 150 s es lo que ya se alcanzó en la prueba de T1. Los demás están cerca del valor actual, para detectar regresiones sin pedir trabajo.

**Los 10 tests más lentos** (mediana / peor en s, ×1,091):

| Test | s |
|---|---|
| `test_migracion_fechas_fase34::test_upgrade_mueve_la_medianoche…` | 9,2 / 9,3 |
| `test_accounts::TestAccountsSummary::test_sums_all_accounts…` (paga el arranque del contenedor) | 7,0 / 7,3 |
| `test_recurring_concurrency::TestConfirmarVsSobre[retirar]` | 3,1 / 3,2 |
| `test_recurring_concurrency::TestConfirmarVsSobre[borrar]` | 3,0 / 3,2 |
| `test_soft_delete::TestUpdatedAt::test_updated_at_changes_on_put…` | 2,4 / 2,5 |
| `test_migracion_resumen_fase44::test_upgrade_marca…` | 2,3 / 2,3 |
| `test_migrations::test_alembic_check…` | 2,2 / 2,2 |
| `test_api_keys::TestRateLimitPorUsuario::…across_different_users` | 2,0 / 2,3 |
| `test_seed::test_run_seed_twice…` | 1,8 / 1,9 |
| `test_concurrency::…opposite_direction_updates_never_deadlock…` | 1,7 / 1,8 |

**Cobertura de los flujos principales:**

| Flujo | Backend | Frontend |
|---|---|---|
| Registro de gasto | 93 % (`api/transactions`) | Formulario sin test |
| Dashboard | 97 % | Sin test |
| Presupuestos y alertas | 90 % / 98 % | Sin test |
| Resumen semanal | 95 % | No aplica |
| Login | 99 % | Sin test (`api.ts`, `authSession.ts`) |
| Onboarding | Solo por piezas | Sin test |

## 3. Tareas

"Confirmada" indica que la causa se aisló o se observó directamente. "Hipótesis" indica que encaja con los datos, pero falta probarla. La mejora es "medida" solo si se probó.

### Grupo 1: lo que siente el usuario

Ordenado de la operación más lenta a la más rápida. Las dos tareas que no dependen de un tiempo (U8 y U9) van al final.

| ID | Operación | Tiempo actual | Prioridad |
|---|---|---|---|
| U1 | Abrir la app tras más de 15 min | 6,5 s (3,6 s con caché) | Alta |
| U2 | Primera carga de cualquier pantalla con sesión | 5,4 s | **Muy alta** |
| U3 | Dashboard: peticiones en cadena | 5,4 s (2,5 s con caché) | Alta |
| U4 | Abrir `/login` | 3,1 s | Alta |
| U5 | Registrar un gasto que dispara una alerta | Hasta 5 s más | Media |
| U6 | Registrar un gasto normal | 1,4 s | Alta |
| U7 | "Cargar más" en transacciones | 279 ms de INP | Media |
| U10 | Sugerencias de recurrentes | 161 ms | Baja |
| U8 | Saltos de layout | CLS hasta 0,387 | Alta |
| U9 | Colapso con 80 usuarios | 30 s | No hacer ahora |

#### U1. La sesión vencida añade dos viajes de red

- **Problema:** el token de acceso dura 15 min. Al volver después, todas las peticiones fallan con 401, se renueva la sesión y se repiten.
- **Evidencia:** LCP de 5.360 → 6.500 ms sin caché y de 2.464 → 3.612 ms con caché. De 13 a 21 peticiones.
- **Causa (confirmada):** la cascada muestra 7 respuestas 401, luego `auth/refresh`, luego los 7 reintentos.
- **Archivos:** `frontend/lib/api.ts`, `backend/app/core/security.py`, `backend/app/core/auth_cookies.py`.
- **Solución:** guardar cuándo vence el token en un dato legible por JS y renovar antes de lanzar las peticiones. Alternativa más simple: alargar la vida del token. Es una decisión de seguridad tuya.
- **Mejora esperada:** unos 570 ms renovando antes; hasta 1.150 ms alargando el token (estimado).
- **Esfuerzo:** M (S si se alarga el token). **Riesgo:** medio, toca autenticación.
- **Terminado cuando:** abrir `/` con sesión vencida no produce ningún 401 y el LCP con caché es ≤ 3.050 ms.

#### U2. Se descarga la librería de íconos completa

- **Problema:** se envían miles de íconos para usar unos 20 en categorías.
- **Evidencia:** un chunk de 770 KB (189 KB gzip) en 11 páginas. `/capture` usa otro chunk casi igual, así que se descarga dos veces.
- **Causa (confirmada con experimento):** `import * as Icons from 'lucide-react'` impide descartar los que no se usan.
- **Archivos:** `frontend/components/ui/CategoryIcon.tsx:3`, `backend/app/core/default_categories.py` (lista de íconos).
- **Solución:** importar por nombre los 20 íconos de las categorías predefinidas. Alcanza: la API no permite elegir ícono. Un ícono desconocido seguiría usando el `fallback` actual.
- **Mejora medida** en una copia de prueba, contra un control repetido:

| | Antes | Después |
|---|---|---|
| LCP de `/` | 5.360 ms | 4.312 ms |
| Datos listos en `/capture` | 4.541 ms | 3.464 ms |
| JS descargado en `/capture` | 628 KB | 250 KB |
| TBT de `/` con caché | 196 ms | 117 ms |

- **Esfuerzo:** S. **Riesgo:** bajo. Al añadir una categoría predefinida hay que añadir su ícono; conviene un test que lo compruebe.
- **Terminado cuando:** ningún chunk contiene lucide completo, el JS inicial de `/` es ≤ 250 KB y todas las categorías muestran su ícono.

#### U3. El dashboard espera al usuario para pedir sus datos

- **Problema:** las peticiones van en tres tandas: `users/me`, luego los datos del dashboard, luego los sobres.
- **Evidencia:** primera tanda a los 4.135 ms, segunda a los 4.756 ms y `funds/` a los 5.394 ms. Cada tanda cuesta un viaje de unos 565 ms.
- **Causa (confirmada):** todo depende de `ready`, que espera la zona horaria del usuario. Pero en el mes en curso `summary` y `budgets-progress` se piden sin fecha: el backend ya la resuelve.
- **Archivos:** `frontend/app/(dashboard)/page.tsx`, `frontend/hooks/useMonthParam.ts`, `frontend/lib/hooks/useTimezone.ts`, `frontend/components/funds/AvailableCard.tsx`.
- **Solución:** lanzar esas dos peticiones sin esperar cuando no hay `?month=`. Para las que sí necesitan rango, recordar la última zona horaria conocida.
- **Mejora esperada:** unos 565 ms en la cifra principal (estimado).
- **Esfuerzo:** M. **Riesgo:** medio: con una zona recordada incorrecta se pediría otro rango; hay que revalidar al llegar `users/me`.
- **Terminado cuando:** `dashboard/summary` sale en la primera tanda y el LCP con caché es ≤ 2.000 ms.

#### U4. `/login` llega en blanco

- **Problema:** no se ve nada hasta que carga y ejecuta el JavaScript.
- **Evidencia:** pinta a los 3.148 ms; `/register`, con un peso de JS similar, a los 1.416 ms. El HTML de `/login` no contiene texto.
- **Causa (confirmada):** `useSearchParams` obliga a usar `<Suspense>`, y su `fallback` es `null`.
- **Archivos:** `frontend/app/(auth)/login/page.tsx:240`.
- **Solución:** leer los parámetros en un componente pequeño (solo afectan a dos avisos) y dejar el formulario fuera del `<Suspense>`.
- **Mejora esperada:** acercarse a `/register`, unos 1.700 ms menos (estimado).
- **Esfuerzo:** S. **Riesgo:** bajo.
- **Terminado cuando:** el HTML de `/login` incluye el formulario y su LCP es ≤ 2.000 ms.

`/`, `/capture` y otras usan el mismo patrón, pero su contenido depende de datos y ganarían menos.

#### U5. Registrar un gasto espera al servicio de notificaciones

- **Problema:** si el gasto cruza el 80 % o el 100 % de un presupuesto, la respuesta espera al envío del push.
- **Evidencia:** 22 ms un gasto normal; 2.034 ms (peor 2.043) con un servicio push simulado que tarda 2 s. El código permite hasta 5 s por dispositivo.
- **Causa (confirmada):** el envío es síncrono, dentro de la petición. La latencia del servicio push real no se midió: habría que enviar avisos a un tercero.
- **Archivos:** `backend/app/core/notification_dispatch.py`, `backend/app/core/budget_alerts.py`, `backend/app/api/transactions.py`.
- **Solución:** guardar el aviso como ahora y enviar el push después de responder (`BackgroundTasks`), con su propia sesión de base de datos.
- **Mejora esperada:** la respuesta deja de depender del servicio externo; ~25 ms en ambos casos (estimado).
- **Esfuerzo:** M. **Riesgo:** medio: la limpieza de suscripciones caducadas debe seguir funcionando.
- **Terminado cuando:** con un push de 2 s, el POST que cruza el umbral tarda ≤ 50 ms y el aviso sigue llegando.

#### U6. La confirmación del gasto espera a recargar los datos

- **Problema:** el aviso "Gasto registrado" aparece cuando ya se recargaron las consultas activas, no cuando el gasto se guardó.
- **Evidencia:** 1.414 ms en total; el POST termina a los 677 ms. Más de la mitad es espera extra.
- **Causa (confirmada):** `onSuccess` hace `await Promise.all([...invalidateQueries])` antes de confirmar.
- **Archivos:** `frontend/components/forms/TransactionCaptureForm.tsx`, `frontend/components/modals/TransactionModal.tsx`.
- **Solución:** confirmar y cerrar primero; invalidar sin `await`.
- **Mejora esperada:** unos 700 ms menos, a ~700 ms (estimado). También mejora el final del onboarding.
- **Esfuerzo:** S. **Riesgo:** bajo: las cifras del dashboard se actualizan medio segundo después del aviso. Hay que comprobar que el nombre del sobre siga saliendo en el mensaje.
- **Terminado cuando:** la confirmación aparece ≤ 100 ms después de la respuesta del POST y las cifras se actualizan solas.

#### U7. "Cargar más" se pone pesado con la lista larga

- **Problema:** al añadir 20 filas se vuelven a pintar todas las anteriores.
- **Evidencia:** INP de 279 ms (peor 410) al llegar a 120 filas. Unos 18.400 de 20.800 re-renders sin cambios. Además `movements/` hace una consulta por cada categoría distinta: 10 con 20 filas y 21 con 100.
- **Causa del re-render (confirmada en parte):** no hay filas memorizadas en ningún componente. Que baste con memorizarlas es hipótesis.
- **Causa del N+1 (confirmada):** al validar la respuesta, Pydantic lee la relación `category`, que SQLAlchemy carga una a una, y el validador la descarta.
- **Archivos:** `frontend/components/transactions/TransactionList.tsx`, `frontend/app/(dashboard)/transactions/page.tsx`, `backend/app/schemas/transactions.py:101`, `backend/app/services/movements.py`.
- **Solución:** extraer la fila a un componente con `memo` y funciones estables. En el backend, evitar que la respuesta lea esa relación.
- **Mejora esperada:** INP < 200 ms y 10 a 21 consultas menos por página (estimado). En tiempo de API son pocos milisegundos.
- **Esfuerzo:** M. **Riesgo:** bajo.
- **Terminado cuando:** el INP es ≤ 200 ms con 120 filas y `movements/` hace ≤ 6 consultas con cualquier `limit`.

#### U10. Las sugerencias de recurrentes crecen con el historial

- **Problema:** es el único endpoint cuyo tiempo crece claramente con los datos.
- **Evidencia:** 8 → 161 ms de 100 a 10.000 transacciones. Con 5 peticiones a la vez, unos 810 ms cada una.
- **Causa (confirmada con perfil):** carga 7.422 transacciones completas y las agrupa en Python. Postgres tarda 5 ms de los 161.
- **Archivos:** `backend/app/services/recurring.py:481`.
- **Solución:** pedir solo las columnas necesarias y filtrar en SQL los grupos con una sola aparición.
- **Mejora esperada:** ≤ 60 ms (estimado).
- **Esfuerzo:** M. **Riesgo:** medio: la detección de cargos anuales tiene reglas finas; sus tests deben pasar sin cambios.
- **Terminado cuando:** p95 ≤ 60 ms con 10.000 transacciones y las mismas sugerencias.

#### U8. El contenido salta al cargar

- **Problema:** los bloques cambian de tamaño cuando llegan los datos. Se puede tocar algo equivocado.
- **Evidencia y causa:**

| Página | CLS | Causa |
|---|---|---|
| `/capture` | 0,387 | La tarjeta centrada crece al llegar categorías, cuentas y sobres (confirmada) |
| `/recurring` | 0,354 | La sección de pendientes reemplaza un hueco de 112 px por una lista mucho más alta (hipótesis) |
| `/` | 0,274 | 0,16 al sustituir los huecos de las tarjetas por su contenido; ~0,11 mientras llega la primera tanda, probablemente por la franja "Por revisar" (hipótesis) |
| `/transactions` | 0,188 | El menú lateral arranca abierto y se pliega en móvil tras cargar el JS (hipótesis) |

- **Archivos:** `frontend/app/capture/layout.tsx`, `frontend/components/forms/TransactionCaptureForm.tsx`, `frontend/components/ReviewStrip.tsx`, `frontend/app/(dashboard)/page.tsx`, `frontend/components/recurring/PendingRecurringSection.tsx`, `frontend/store/useUiStore.ts:24`, `frontend/app/(dashboard)/layout.tsx`.
- **Solución:** reservar el espacio real con huecos de la misma altura, alinear la tarjeta de captura arriba en móvil y arrancar el menú plegado en móvil por CSS.
- **Mejora esperada:** CLS ≤ 0,1 en las cuatro (estimado).
- **Esfuerzo:** M. **Riesgo:** bajo, visual.
- **Terminado cuando:** CLS ≤ 0,1 en las 5 repeticiones de cada página.

#### U9. Colapso con 80 usuarios simultáneos

- **Problema:** el servidor deja de responder durante unos 30 s y devuelve errores 500.
- **Evidencia:** 36 errores en 126 peticiones con 80 usuarios; ninguno hasta 40.
- **Causa (confirmada):** se agota el pool de 15 conexiones (`QueuePool limit of size 5 overflow 10`).
- **Archivos:** `backend/app/core/database.py`.
- **Solución:** si hiciera falta, ajustar el pool al número de hilos (40).
- **Mejora esperada:** sin errores a 80 usuarios (estimado). **Esfuerzo:** S. **Riesgo:** bajo.
- **Prioridad:** no hacer ahora. La app tiene un usuario y `AGENTS.md` descarta trabajo de escala.
- **Terminado cuando:** 80 usuarios durante 12 s sin errores.

### Grupo 2: tests, build y despliegue

Ordenado de más lento a más rápido.

| ID | Operación | Tiempo actual | Prioridad |
|---|---|---|---|
| T1 | Suite del backend | 501 s | **Muy alta** |
| T2 | Construir la imagen del frontend | 58 s | Baja |
| T3 | Los tests más lentos | 9 s el peor | Baja |
| T4 | `--durations` da cifras falsas | – | Baja |
| T5 | Flujos del frontend sin tests | – | Media, decisión tuya |

#### T1. La suite gasta el 71 % del tiempo en bcrypt

- **Problema:** correr los tests cuesta 8,4 min.
- **Evidencia:** 1.815 operaciones de bcrypt de ~0,19 s: unos 353 s. La preparación de `test_user` se repite 712 veces.
- **Causa (confirmada con experimento):** los tests usan el mismo coste de hash que producción.
- **Archivos:** `backend/tests/conftest.py`; `backend/app/core/security.py:63` solo como referencia.
- **Solución:** bajar bcrypt a 4 rondas solo en los tests, desde `conftest.py`. Producción no cambia.
- **Mejora medida:** 501 → **146 s** (peor 150, n=5), con los 1.102 tests en verde.
- **Esfuerzo:** S. **Riesgo:** bajo, si el cambio vive únicamente en `conftest.py`.
- **Terminado cuando:** la suite tarda ≤ 150 s y un test comprueba que la app conserva el coste normal de bcrypt.

#### T2. La imagen del frontend copia de más

- **Problema:** 58 s sin caché y 33 s tras cambiar una línea.
- **Evidencia:** `pnpm build` 21 s, `pnpm install` 12 s, copiar `node_modules` entre etapas 6,5 s.
- **Causa (confirmada):** cualquier cambio repite el build completo. Guardar `.next/cache` no ayuda: ahorra 0,3 s.
- **Archivos:** `frontend/Dockerfile`.
- **Solución:** construir en la misma etapa donde se instalan las dependencias, para no copiarlas.
- **Mejora esperada:** ~6 s sin caché (estimado); poca o ninguna en cambios pequeños.
- **Esfuerzo:** S. **Riesgo:** bajo. **Prioridad:** baja, se despliega pocas veces.
- **Terminado cuando:** la construcción sin caché tarda ≤ 53 s y la imagen no crece.

#### T3. Esperas fijas en algunos tests

- **Problema:** unos pocos tests tardan de 2 a 9 s.
- **Evidencia:** la tabla de los 10 más lentos. `test_soft_delete.py:387` duerme 1,1 s. Los tests con `real_client` gastan ~0,6 s al terminar.
- **Causa:** la espera de `test_soft_delete` está confirmada. Que el `TRUNCATE` de `conftest.py:532` explique los 0,6 s es hipótesis.
- **Archivos:** `backend/tests/conftest.py`, `backend/tests/test_soft_delete.py`, `backend/tests/test_migracion_fechas_fase34.py`.
- **Solución:** aislar primero el coste del `TRUNCATE`. Hacerlo solo después de T1.
- **Mejora esperada:** no estimada; falta aislar la causa.
- **Esfuerzo:** M. **Riesgo:** medio: son tests de concurrencia y migraciones. **Prioridad:** baja.
- **Terminado cuando:** la causa está medida y ningún test, salvo los de migración, supera los 2 s.

#### T4. `pytest --durations` da cifras falsas

- **Problema:** muestra tests de 1.773 millones de segundos y oculta los lentos de verdad.
- **Evidencia:** los 10 primeros de `--durations=10` son valores imposibles en las 5 corridas.
- **Causa (hipótesis fuerte):** los tests con freezegun congelan también el reloj de pytest.
- **Archivos:** los 14 archivos de `backend/tests/` que usan `freeze_time`, `backend/tests/conftest.py`.
- **Solución:** configurar freezegun para ignorar los módulos de pytest.
- **Mejora esperada:** poder ver los tests lentos sin herramientas extra.
- **Esfuerzo:** S. **Riesgo:** bajo. **Prioridad:** baja.
- **Terminado cuando:** `--durations=10` coincide con la tabla de este informe.

#### T5. Los flujos principales no tienen tests en el frontend

- **Problema:** U1, U3 y U6 tocan código sin ninguna prueba automática.
- **Evidencia:** vitest solo cubre 7 archivos de `lib/`. No hay pruebas del formulario de captura, login ni onboarding.
- **Causa (confirmada):** `vitest.config.ts` solo incluye `lib/`, por decisión del ROADMAP.
- **Archivos:** `frontend/vitest.config.ts`, `frontend/lib/api.ts`, `frontend/lib/authSession.ts`, `frontend/lib/validateAmount.ts`.
- **Solución:** sin reabrir esa decisión, añadir pruebas de `api.ts` (renovación de sesión) y `validateAmount.ts`, que ya están en `lib/`.
- **Mejora esperada:** red de seguridad para U1; no acelera nada.
- **Esfuerzo:** S. **Riesgo:** bajo. **Prioridad:** media; hacerla antes que U1.
- **Terminado cuando:** hay pruebas de la renovación con varios 401 a la vez y de la validación de montos.

## 4. Orden recomendado

1. **T1 y U2:** esfuerzo pequeño y mejora ya medida. T1 primero, porque acelera todo lo demás.
2. **U6 y U4:** esfuerzo pequeño, se notan a diario.
3. **U8 y U3:** la sensación de estabilidad y la velocidad del dashboard.
4. **T5 y U1:** juntas; antes hay que decidir entre renovar antes o alargar el token.
5. **U5, U7 y U10.** T2, T3 y T4 cuando sobre tiempo. U9 no.

## 5. No medido

| Qué | Por qué |
|---|---|
| Teléfono real, Safari, Funnel y la máquina de producción | Solo se usó este PC, con contenedores aislados |
| Efecto del service worker | Sus descargas escapan a la red simulada; se desactivó |
| Login con Google | El cliente OAuth está deshabilitado; la imagen se construyó sin él |
| Latencia real del servicio push | Exigiría enviar avisos a un tercero |
| Cobertura del frontend | Falta el proveedor y no se podían instalar dependencias |
| Datos con transferencias | El seed no las crea |
| Más de 10.000 transacciones | Fuera del encargo |
