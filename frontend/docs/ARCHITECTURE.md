# Arquitectura del Frontend

## Resumen

El frontend de Oikos está construido con Next.js App Router, React 19, TypeScript, TanStack Query, Axios, Zustand, Recharts y Tailwind CSS 4.

La aplicación está organizada por dominios funcionales y separa explícitamente la experiencia pública de autenticación, la experiencia protegida del dashboard y una tercera ruta autenticada minimalista para la captura (`/capture`).

## Estructura de alto nivel

- `app/`: rutas, layouts y páginas por dominio.
- `components/`: UI reutilizable, gráficos, modales y navegación.
- `lib/`: cliente HTTP, utilidades y hooks compartidos.
- `store/`: estado global de UI con Zustand.
- `public/`: assets estáticos.

## Flujo de renderizado

1. `app/layout.tsx` monta el layout raíz, la tipografía global y el `QueryProvider`.
2. `QueryProvider` crea una única instancia de `QueryClient` para toda la sesión.
3. `app/(auth)/layout.tsx` centra y simplifica la experiencia de acceso.
4. `app/(dashboard)/layout.tsx` monta la navegación lateral y el contenedor principal de la aplicación autenticada.
5. `app/capture/layout.tsx` centra el formulario de captura sin chrome del shell (sin sidebar ni FAB), con guard de autenticación propio.
6. Las páginas de dominio consumen datos desde el backend a través de `lib/api.ts`.

## Layout raíz

### `app/layout.tsx`

Responsabilidades:

- Definir metadata base.
- Cargar la fuente `Plus Jakarta Sans`.
- Aplicar estilos globales desde `globals.css`.
- Envolver toda la app con `QueryProvider`.

Decisión importante:

- El provider de React Query vive en el layout raíz para compartir caché, invalidaciones y estado de red entre todas las rutas.

## Separación de layouts

### `app/(auth)/layout.tsx`

- Sirve como layout minimalista para login y futuras pantallas públicas de autenticación.
- Centra el contenido y aplica el fondo global.
- No monta sidebar ni navegación del dashboard.

### `app/(dashboard)/layout.tsx`

- Es el shell principal de la aplicación autenticada.
- Monta el `Sidebar` fijo.
- Ajusta el padding del contenido según si el sidebar está abierto o colapsado.
- Encapsula todas las rutas protegidas del negocio.

### `app/capture/layout.tsx`

- Ruta autenticada minimalista para la captura rápida (Fase 10, ítem 10.1): no forma parte
  de ningún route group y convive con `(auth)` y `(dashboard)`.
- No monta `Sidebar`, `FabManager` ni `ConfirmDialog` — el objetivo de "captura en menos de
  8 segundos" compite directamente con el chrome completo del shell.
- Centra el contenido igual que `(auth)/layout.tsx`, pero como es una ruta dentro del flujo
  normal de uso (no un formulario de una sola vía), provee una salida explícita: un link
  "Ver dashboard" hacia `/` en la cabecera.
- Protege la ruta con el hook compartido `useRequireAuth`.
- Tras guardar, `capture/page.tsx` navega a `/`; el login redirige a `/capture` (Decisión
  10.1.4: en todo login, no solo la primera vez). `/` sigue siendo el dashboard sin cambios.

## Cliente de datos

### `components/QueryProvider.tsx`

- Crea el `QueryClient` una sola vez por sesión.
- Configura una política base de caché con `staleTime` de 1 minuto.
- Desactiva `refetchOnWindowFocus` para evitar tráfico innecesario al cambiar de pestaña.

### `lib/api.ts`

- Crea la instancia Axios base.
- Usa `NEXT_PUBLIC_API_URL` como backend target y cae a `http://localhost:8000` en desarrollo.
- Autentica por cookies httpOnly (Fase 26, Decisión F1): `withCredentials: true` en la
  instancia — el JWT viaja como cookie `access_token`/`refresh_token` con cada request, el
  frontend ya no lee/escribe tokens en `localStorage`. El interceptor de request agrega el
  header `X-CSRF-Token` (valor del cookie `csrf_token`, legible por JS) en todo método que no
  sea `GET`/`HEAD` (patrón double-submit, Decisión B5 del backend).
- Renueva la sesión con `POST /auth/refresh` sin body **antes** de pedir cuando hay sesión y falta el
  cookie `access_expires_at` (Fase 50, D50-1 a D50-4); un `401` sigue renovando como red de seguridad.
  Hay una sola renovación a la vez, también entre pestañas (`navigator.locks`). Solo un `401` de la
  renovación redirige a `/login`: sin red o con un 5xx no se expulsa a nadie.

Regla importante:

- La app trata al backend como fuente de verdad. El frontend no recalcula saldos, progreso de presupuestos ni totales agregados.

## Estado de UI

### `store/useUiStore.ts`

- Guarda estado global de interfaz, hoy centrado en el sidebar.
- Controla `isSidebarOpen` y `toggleSidebar`.
- Se usa para coordinar el ancho del layout del dashboard y el estado visual de navegación.

Convención:

- Zustand se reserva para estado de UI; el estado de servidor se maneja con React Query.

## Navegación principal

### `components/Sidebar.tsx`

- Define la navegación del dashboard.
- Usa rutas agrupadas por dominio: dashboard, analítica, cuentas, transacciones, presupuestos y categorías.
- Lee `usePathname()` para resaltar la ruta activa.
- Se apoya en `useUiStore()` para expandir/colapsar la barra lateral.

## Hooks compartidos

### `lib/hooks/useCurrentUser.ts`

- Consulta el usuario autenticado mediante `GET /api/users/me`.
- Centraliza la lectura del perfil actual para no repetir la misma lógica en múltiples páginas.
- Debe usarse solo dentro de la experiencia autenticada.

### `lib/hooks/useTimezone.ts` y `lib/dates.ts` (Fase 34)

- `useTimezone()` es el acceso único a la zona del usuario (`user.timezone` de `useCurrentUser`):
  devuelve `timezone` (`undefined` hasta que carga `/users/me`), `ready` y `displayTimezone` (cae a
  la zona del dispositivo; solo para formatear en pantalla).
- `lib/dates.ts` es el módulo de fechas basado solo en `Intl` (sin librería): "hoy", mes y día de un
  instante, y hora en la zona. `lib/dateRanges.ts` construye **días `YYYY-MM-DD`**, nunca instantes
  UTC de límite: la resolución de rangos la hace el backend. `Date.UTC` queda solo como aritmética de
  calendario puro sobre `y/m/d`. `formatDate`/`formatDateLabel` reciben `timeZone`.

### `lib/hooks/useRequireAuth.ts`

- Guard de autenticación compartido: usa `haySesionActiva()` de `lib/authSession.ts`
  (presencia del cookie `csrf_token` como señal de «hay sesión» — un indicador de UX, no un
  chequeo de seguridad; la fuente de verdad es el 401 real del backend en cada request) y
  redirige a `/login` con `router.replace` si no hay sesión.
- Lo llaman los layouts de las rutas autenticadas: `(dashboard)/layout.tsx` y
  `app/capture/layout.tsx`. Si una futura ruta agrega otro layout autenticado, reutilizar este
  hook en vez de copiar el `useEffect`.

### `lib/hooks/useAccounts.ts`, `useCategories.ts`, `useTransactions.ts` (Fase 25 §25.4)

- Envuelven el `useQuery` + `queryFn` inline que antes se repetía por página (19 call sites
  entre los tres). Solo lecturas — las mutaciones (crear/editar/borrar) siguen viviendo inline
  en cada página, porque sus listas de invalidación son demasiado heterogéneas para un hook
  único.
- `useAccounts`/`useCategories` no toman argumentos obligatorios (aceptan un `{ enabled }`
  opcional para queries condicionales); `useTransactions(params)` recibe el mismo
  objeto de query params que ya arma `transactions/page.tsx` (`skip`, `limit`, `account_id`,
  `category_id`, `start_date`, `end_date`).
- Ver `frontend/docs/STATE_AND_FETCHING.md` para las query keys exactas que usan.

## Componentes compartidos

### `components/modals/TransactionModal.tsx`

- Modal reutilizable para crear transacciones.
- Consulta cuentas y categorías solo cuando está abierto.
- Filtra categorías por tipo de transacción.
- Invalida las queries afectadas al guardar.

### `components/charts/BudgetRing.tsx`

- Visualiza el avance de presupuesto por categoría.
- Usa SVG y colores semánticos del sistema visual.
- Debe mantenerse agnóstico al origen de los datos; solo consume números ya validados.

## Páginas de dominio

Las páginas del dashboard deben limitarse a composición, fetching y UX local.

- `app/(dashboard)/page.tsx`: dashboard principal, resumen, presupuestos y transacciones recientes.
- `app/(dashboard)/analytics/page.tsx`: analítica financiera, cashflow y distribución por categorías. Tocar una rebanada de la dona o una barra del flujo de caja abre el panel de detalle (`DetailPanel` + `components/analytics/AnalyticsDetailPanel.tsx`, Fase 42) sin salir de la página; el estado vive en `?detalle=cat:<id>|bucket:<fecha>` (lógica pura en `lib/analyticsDetail.ts`) y cambiar período, moneda o cuenta lo cierra. `categories/[id]` ya no se enlaza desde Analítica.
- `app/(dashboard)/transactions/page.tsx`: feed de transacciones con filtros.
- `app/(dashboard)/recurring/page.tsx` (Fase 37): reglas recurrentes, por confirmar, calendario de 12 meses y sugerencias. Subcomponentes en `components/recurring/`, queries/mutaciones en `lib/hooks/useRecurring.ts`, keys bajo `['recurring']`. Todo lo calculado (pendientes, calendario, costo mensualizado) llega del servidor; la tarjeta `ReviewStrip` del dashboard enlaza a la página.
- `app/(dashboard)/funds/page.tsx` y `funds/[id]/page.tsx` (Fase 35): lista y detalle de sobres. Los subcomponentes viven en `components/funds/` (`FundCard`, `FundProgress`, `FundEntriesList`, `FundFormModal`, `FundMovementModal`, `AvailableCard` — la tarjeta secundaria "Disponible real" del dashboard) y las queries/mutaciones en `lib/hooks/useFunds.ts`. Todo cálculo (progreso, aporte sugerido, ritmo, runway) llega del servidor.
- `app/(dashboard)/accounts/page.tsx`: listado de cuentas.
- `app/(dashboard)/accounts/[id]/page.tsx`: detalle de cuenta.
- `app/(dashboard)/categories/page.tsx`: listado de categorías.
- `app/(dashboard)/categories/[id]/page.tsx`: detalle de categoría.
- `app/(dashboard)/budgets/page.tsx`: gestión de presupuestos.
- `app/(auth)/login/page.tsx`: acceso al sistema.
- `app/capture/page.tsx`: pantalla de captura rápida (punto de entrada post-login). Solo
  compone `TransactionCaptureForm`; al guardar navega a `/`.

## Onboarding de 3 minutos (Fase 15, criterio unificado en Fase 31 F5)

- **Un solo criterio de destino post-login** (`lib/postLoginDestination.ts`, Fase 31 F5, Q4):
  `has_transaction_history` → `/`; si no → `/capture?onboarding=1`. Lo usan `login/page.tsx`
  y `GoogleAuthButton` por igual — antes cada uno decidía por su cuenta y solo Google mandaba
  el flag (H6 de la spec de Fase 31). El registro con auto-login (§15.1) sigue aterrizando ahí
  directo, sin pasar por `/login`; si `GET /users/me` falla, el fallback es `/capture` sin flag
  (no bloquear el login por una pieza no crítica).
- `?onboarding=1` activa un wizard de hasta dos pasos en `app/capture/page.tsx` (Decisión
  15.0.2, criterio de cada paso ajustado en Fase 31 F5/Q4): primero `OnboardingCurrencyStep`,
  después `OnboardingIncomeStep` — cada uno se muestra **solo si `user.monthly_income == null`**,
  el mismo criterio para los dos pasos. Quien ya fijó su ingreso esperado (por cualquier vía)
  salta directo a `TransactionCaptureForm` con copy guiado ("Ya casi…"), sin volver a preguntar
  moneda ni ingreso — así el criterio es el mismo entrando por contraseña o por Google.
- **Sin parpadeo mientras el usuario carga (H6):** mientras `useCurrentUser()` está en su
  fetch inicial, el wizard no decide ningún paso — muestra un placeholder del tamaño de la
  tarjeta en vez de mostrar el paso de moneda/ingreso un instante a alguien que ya los tiene
  fijados (`user` llega `undefined` antes de resolver, y `undefined == null` es `true`).
- La señal de "primera vez" del aha moment en el dashboard es el propio flag `?onboarding=1`
  con el que `TransactionCaptureForm` redirige al dashboard (Decisión 15.0.1, revisada) — no
  `total === 1` de `GET /transactions/`, que se rompe con la transacción semilla del ingreso
  declarado (el onboarding completo ya deja 2 transacciones antes de la primera captura).

## Reglas de arquitectura

- Las páginas deben componer componentes y queries, no contener lógica de negocio financiera.
- Los cálculos de saldo, presupuesto y métricas agregadas viven en el backend.
- React Query es la fuente de verdad para estado remoto.
- Zustand solo debe usarse para estado de UI o preferencia local.
- Los modales y vistas detalladas deben invalidar queries al mutar datos.
- Los filtros del frontend deben transformarse a parámetros de consulta, no a cálculos locales.
- Las categorías base del sistema llegan con `user_id = null` y se tratan como datos compartidos.

## Sistema visual

- La tipografía global se define desde `app/layout.tsx`.
- Los tokens visuales se centralizan en `globals.css`.
- Las páginas de dominio deben respetar los tokens semánticos existentes.
- Los gráficos deben usar colores explícitos compatibles con SVG/Recharts.

## Validación recomendada

Cuando se cambie esta capa, validar en este orden:

1. `pnpm lint` en el frontend.
2. Verificación manual de login y dashboard.
3. Revisión de caché e invalidaciones en las páginas que mutan datos.
4. Confirmar que el layout del dashboard responde bien en colapsado/expandido.

## Relación con el backend

El frontend consume estos contratos como fuente de verdad:

- `GET /api/auth/login`
- `GET /api/users/me`
- `GET /api/accounts/`
- `GET /api/categories/`
- `GET /api/transactions/`
- `GET /api/budgets/`
- `GET /api/dashboard/summary`
- `GET /api/dashboard/budgets-progress`
- `GET /api/dashboard/cashflow-series`
- `GET /api/dashboard/category-distribution`

Cualquier cambio en esos contratos debe reflejarse en la documentación del backend y en esta arquitectura de frontend al mismo tiempo.
