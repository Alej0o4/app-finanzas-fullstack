# Fase 42 — Panel de detalle de Analítica (drawer / bottom sheet)

**Estado:** especificada el 2026-12-05 a partir del `/grilling` de
`.scratch/montos-y-detalle-analitica/grilling.md` (decisiones D-B1 a D-B15 y D-E1, tomadas por el
dueño) y su prototipo visual `.scratch/montos-y-detalle-analitica/mockup.html`. Marcadores
`[NEEDS CLARIFICATION]` abiertos: ninguno. Las decisiones D42-1 a D42-6 (forma del backend, `net` por
barra, historial del cierre, foco, API de los gráficos, tests) las tomó el agente al redactar y el
dueño las revisa en `/analyze-spec`.

**Numeración:** segunda de las dos fases independientes del grilling (la primera es la Fase 41,
`AmountInput`). «Págate primero» y «Cierre de mes» pasan a la 43 y 44 (ver `fase_41_spec.md`).

## Problem Statement

Desde Analítica, tocar una rebanada de la dona o una barra del flujo de caja manda a otra página
(`categories/[id]` o `/transactions` con filtros). El dueño se pierde: no puede volver rápido a donde
estaba, con el mismo período, moneda y cuenta, y tiene que reconstruir su lugar. Quiere ver el detalle
**sin salir** de Analítica.

## Solution

Tocar una rebanada de la dona o una barra del flujo de caja abre un **panel de detalle** sobre la misma
pantalla: un drawer lateral en escritorio y un bottom sheet en móvil. El panel muestra el encabezado
(color, nombre, % del período), tres cifras y la lista de movimientos con los mismos filtros que el
gráfico (período, moneda, cuenta). Se puede cambiar de categoría con el panel abierto, «atrás» o Esc lo
cierran en un paso y recargar la página lo reabre. Para editar o borrar, un enlace al pie lleva a
Transacciones con el filtro puesto.

## User Stories

1. Como dueño, quiero tocar una rebanada de la dona y ver el detalle de esa categoría sin salir de
   Analítica, para no perder mi lugar.
2. Como dueño, quiero tocar una barra del flujo de caja y ver el detalle de ese día o mes, para saber
   qué movimientos lo componen.
3. Como dueño, quiero que el panel sea un drawer lateral en escritorio y un bottom sheet en móvil,
   para que se sienta nativo en cada pantalla.
4. Como dueño, quiero que el drawer no tape ni bloquee la dona, para poder tocar otra rebanada y ver
   otra categoría al instante.
5. Como dueño, quiero que, al cambiar de categoría con el panel abierto, el contenido cambie sin
   cerrarse, para comparar sin esperar animaciones.
6. Como dueño, quiero que «atrás» cierre el panel en un solo paso aunque haya cambiado de categoría
   varias veces, para no quedar atrapado en un historial largo.
7. Como dueño, quiero que Esc, el ✕ y (en móvil) tocar fuera cierren el panel, para cerrarlo como
   cualquier diálogo.
8. Como dueño, quiero que el foco vaya al panel al abrir y vuelva a la rebanada o barra al cerrar,
   para poder usarlo con teclado.
9. Como dueño, quiero ver en el encabezado el color, el nombre y el % del período de la categoría, para
   ubicarla de un vistazo.
10. Como dueño, quiero ver el **total**, la cantidad de **movimientos** y el **promedio mensual** (6 m)
    de una categoría, para saber si este mes fue normal.
11. Como dueño, quiero ver **gasto, ingreso y neto** de una barra del flujo de caja, para entender ese
    día o mes.
12. Como dueño, quiero ver la barra de presupuesto si la categoría tiene uno, para saber cómo voy.
13. Como dueño, quiero que el promedio mensual diga «—» cuando no hay historia previa, para no ver un
    número inventado.
14. Como dueño, quiero que el total del encabezado sea exactamente el de la rebanada o barra tocada,
    para que nunca difiera de lo que veo.
15. Como dueño, quiero que la lista respete el período (semana, mes, año o rango personalizado), la
    moneda y la cuenta de Analítica, y deje fuera las transferencias, para que coincida con el gráfico.
16. Como dueño, quiero que, al tocar una barra de un mes a medias en un rango personalizado, la lista se
    recorte al rango visto, para que cuadre con el total de la barra.
17. Como dueño, quiero ver los primeros 20 movimientos y un «Cargar más», para que abra rápido.
18. Como dueño, quiero un enlace «Ver en Transacciones →» al pie con el filtro ya puesto, para editar o
    borrar cuando haga falta.
19. Como dueño, quiero que el panel sea solo de lectura, para no borrar algo por accidente desde un
    resumen.
20. Como dueño, quiero poder compartir o recargar la URL con `?detalle=...` y que reabra el mismo panel,
    para retomar donde estaba.
21. Como dueño, quiero que un `?detalle=` de una categoría borrada o sin movimientos se ignore en
    silencio, para no ver un panel vacío ni un error.
22. Como dueño, quiero que cambiar el período, la moneda o la cuenta cierre el panel, para que nunca
    muestre datos de otro filtro.
23. Como dueño, quiero que las barras en 0 sigan sin ser clicables, para que el panel nunca abra vacío.
24. Como dueño, quiero que el panel muestre skeleton al cargar y un estado de error con «Reintentar»,
    para saber qué pasa.
25. Como dueño, quiero que `categories/[id]` siga existiendo completo (edición y presupuesto) desde
    `/categories` y desde los presupuestos del dashboard, para no perder esa vista.
26. Como dueño, quiero que el panel tape el banner de instalación igual que un modal, para no
    superponer cosas.

## Implementation Decisions

- **D42-1 · Promedio mensual en el backend** (D-B5; resuelve el pendiente 2 del grilling). **Endpoint
  nuevo y pequeño** `GET /dashboard/category-monthly-average`, no un parámetro de `category-distribution`:
  se pide **bajo demanda al abrir el panel** y para **una sola** categoría; agregarlo a la dona sumaría
  una consulta por categoría a cada carga de Analítica y del dashboard, y cambiaría el contrato de un
  endpoint que usan varias pantallas. Parámetros: `category_id` (404 `CategoryNotFoundError` si no existe o no es del
  usuario ni del sistema, el mismo chequeo que ya hace `POST /transactions`; `category-distribution` no
  lo hace porque agrupa, así que se reutiliza el de transacciones), `period_start` (día `YYYY-MM-DD` en la
  zona del usuario, inicio del período visto), `currency`, `account_id` opcional (404 si es ajena),
  `type` (`income|expense`) y `neto`, con la misma semántica que en `category-distribution` (para que el
  promedio sea de la misma medida que la rebanada). Respuesta: `{ category_id, average: Decimal | null,
  months: int }`. Regla: ventana de hasta **6 meses calendario completos** anteriores al mes que contiene
  `period_start` (sin incluirlo ni a ese mes), misma moneda y cuenta; los meses sin gasto cuentan 0; si el
  primer movimiento de la categoría (mismos filtros) es posterior al inicio de la ventana, `months` es la
  cantidad de meses calendario desde el mes de ese primer movimiento (inclusive) hasta el fin de la
  ventana (mínimo 1); sin movimientos previos, `average = null` y `months = 0`. `average = suma / months`
  calculada en el backend con `Decimal`. La aritmética de calendario usa `app/core/periods.py` con la zona
  del usuario inyectada (prohibido `datetime(...)` naive). Excluye transferencias (no son `Transaction`).
  Documentado en `BUSINESS_RULES.md` y `API_REFERENCE.md` (+ `API_CONTRACT.md`).
- **D42-2 · `net` por barra del flujo de caja** (D-B4). Para no calcular `ingreso − gasto` en el
  frontend, `CashflowData` (buckets de `GET /dashboard/cashflow-series`) gana un campo **aditivo** `net`
  (= `income − expense`, calculado en el backend). Ningún consumidor existente se rompe. El panel de
  barra usa `income`, `expense` y `net` del mismo bucket que la barra (D-B9).
- **D42-3 · Contenedor adaptativo** (D-B1, D-B14). Un único componente reutilizable (`DetailPanel`) en
  `components/`, con corte a **768 px por CSS** (sin JS ni `matchMedia`): lateral en ≥768 px, hoja
  inferior debajo. Recibe título, encabezado, cifras, contenido y un `onClose`; no sabe de Analítica.
  Diseñado para enchufarlo luego al dashboard sin reescribirlo (por eso no se agrega ahora).
- **D42-4 · Modalidad y foco** (D-B2). Drawer **no modal**: sin velo, la dona sigue activa, `role="complementary"`
  con `aria-label`, Esc y ✕ cierran, el foco va al panel al abrir y vuelve al elemento que lo abrió al
  cerrar (la fila de leyenda con su botón «Ver detalle de X» es la vía de teclado de la dona; si el
  elemento ya no existe, al contenedor del gráfico). Sheet **modal**: velo, `role="dialog"`, foco
  atrapado, reutilizando `useDialogFocus` y `useDialogCounter`. Como el mismo componente cambia de
  comportamiento por ancho, la modalidad se aplica por CSS (velo) y el atrapado de foco **solo cuando el
  viewport es < 768 px** (un único `matchMedia` de lectura para ese efecto, no para el layout).
  La navegación por teclado sobre las barras del flujo de caja **no** existe hoy y no se agrega aquí.
- **D42-5 · Disparadores y API de los gráficos** (D-B3). `CategoryDonutChart` y `CashflowChart` dejan de
  recibir `categoryHref`/`bucketHref` y hacen `router.push`; reciben callbacks opcionales
  `onCategorySelect(categoryId)` y `onBucketSelect(dateLabel)`. Sin callback no son clicables (el
  dashboard principal, que los usa sin enlaces, no cambia). La regla de barras en 0 no clicables
  (`docs/UI_SYSTEM.md`) se mantiene. Una barra clicable devuelve su `date_label` (`YYYY-MM-DD` o
  `YYYY-MM`).
- **D42-6 · Estado en la URL e historial** (D-B7, D-B8). Un único query param, junto a los de período que
  ya existen: `?detalle=cat:<id>` o `?detalle=bucket:<YYYY-MM-DD|YYYY-MM>`. Un parser/serializador **puro**
  lo valida (`validateDetalleParam`) y un valor mal formado se trata como ausente. **Abrir desde cerrado**
  agrega una entrada al historial (`router.push`); **cambiar de categoría con el panel abierto**
  la **reemplaza** (`router.replace`, como el resto de los params de Analítica, que ya usan `replace`).
  **Cerrar** con ✕, Esc o tocar fuera: si el panel se abrió dentro de esta sesión de la página
  (se recuerda con un marcador en el estado de `history`), `router.back()` para no dejar entradas
  duplicadas; si llegó por URL (recarga o enlace), `router.replace` quitando el param. «Atrás» del
  navegador cierra en un paso en ambos casos.
- **D42-7 · Contenido** (D-B4, D-B6, D-B9, D-B10). Encabezado: color/nombre y % del período (el que ya
  calcula la dona; para barra, la etiqueta del día/mes). Tres cifras: categoría → *Total · Movimientos ·
  Prom. mensual (6 m)* (+ barra de presupuesto si la categoría tiene presupuesto en el mes: sale de la fila de la
  categoría en `GET /dashboard/budgets-progress?year&month` ya existente, misma key `budgets.progress(month)`;
  solo cuando el período es un mes, en los demás sin barra); barra → *Gasto · Ingreso · Neto*. «Total» es el **valor de la rebanada** del endpoint
  `category-distribution` ya cargado en la página (no se vuelve a sumar); «Movimientos» es `total` de la
  lista paginada de `GET /transactions`. Lista: `GET /transactions` con `category_id` (o sin categoría para
  barra), rango (día o mes, recortado al rango visto como hoy en `bucketHref`), `currency` y `account_id`
  de Analítica, y `type` igual al de la dona (sin `type` en modo neto o en barra); sin cambios de backend.
  Primeros **20** + «Cargar más» (patrón de `TransactionList`). Pie: «Ver en Transacciones →»
  (filtro de categoría/rango/cuenta ya puesto). **Solo lectura**: no se reutilizan las acciones de
  editar/borrar de `TransactionList`. Sin mini-gráfico (D-B4).
- **D42-8 · Cierre por cambio de filtros y obsolescencia** (D-B11, D-B12). Cambiar período, `ref`,
  rango personalizado, moneda o cuenta elimina `detalle` en la **misma** actualización de URL
  (`useQueryParamsBatch`, un solo `router.replace`). Un `detalle` cuya categoría no aparece en la dona
  cargada (o cuya barra no tiene datos) se descarta en silencio y se limpia de la URL **solo cuando los
  datos ya cargaron** (nunca mientras cargan, para no cerrar un panel válido en una recarga).
- **D42-9 · `categories/[id]` no cambia** (D-B13). Analítica deja de enlazarla: `categoryHref` y
  `bucketHref` de la página se eliminan; la lógica de «recortar el mes a medias» pasa a una función pura
  reutilizada por el panel y por el enlace del pie. `categoryDetailHref` sigue usándose desde `/categories`
  y el dashboard.
- **D42-10 · Alcance de pantallas** (D-B14). Solo Analítica. Sin arrastre para cerrar el sheet (D-B15).
- **D42-11 · Estados y moneda.** Skeleton mientras carga la lista y las cifras, `QueryErrorState` con
  «Reintentar» si falla, y montos con `formatCurrency` en la moneda de Analítica. El promedio muestra «—»
  cuando `average` es `null`. Query keys nuevas en `lib/queryKeys.ts` y documentadas en
  `frontend/docs/STATE_AND_FETCHING.md`.
- **D42-12 · Tests y herramienta.** Las funciones puras del panel (parseo de `detalle`, recorte de mes a
  medias, selección/obsolescencia) se prueban en unitario con el runner que resuelva la Fase 41 (D41-8);
  el backend con pytest sobre Postgres. Si D41-8 fuera «sin runner», esa parte se verifica a mano.

## Testing Decisions

- **Qué es un buen test:** comportamiento externo (qué responde el endpoint, qué devuelve cada función
  pura), no estructura interna. Costuras: (1) **API HTTP** del endpoint nuevo (`TestClient` sobre
  Postgres, el motor por defecto desde la Fase 32), (2) funciones puras de frontend.
- **Backend** (archivo nuevo, estilo `test_fase40_categoria.py` y `test_dashboard.py`): promedio con 6
  meses completos; con menos de 6 meses de historia (divide entre meses transcurridos, mínimo 1); sin
  historia (`null`/`0`); meses sin gasto cuentan 0; no incluye el mes del período visto ni meses
  posteriores; filtra por moneda y por cuenta; `type` income vs. expense y `neto`; excluye transferencias;
  404 para categoría o cuenta ajenas; borde de mes en una zona que no es UTC (patrón de
  `test_zona_horaria.py`); y `cashflow-series` expone `net = income − expense` por bucket. Invariante:
  el «Total» del panel de una categoría coincide con la fila de `category-distribution` (H4).
- **Frontend puro:** parseo y serialización de `detalle` (válidos, mal formados, vacío); recorte del mes a
  medias (mes completo, primer/último mes de un rango personalizado); decisión de obsolescencia.
- **Prior art:** `test_fase40_categoria.py` (endpoint por categoría), `test_zona_horaria.py` (invariantes
  entre endpoints en varias zonas), `test_dashboard.py`.
- **Manual** (paso final): escritorio y móvil (≤767 px), teclado (foco al abrir/cerrar, Esc, trampa en
  sheet), «atrás» tras cambiar de categoría varias veces, recarga con `?detalle=`, `?detalle=` obsoleto,
  cambio de período/moneda/cuenta con el panel abierto, USD, rango personalizado con mes a medias, barra
  en 0, cuenta sin movimientos.
- Gates: `/run-tests` (pytest, ruff, eslint, prettier) y `pnpm build`.

## Out of Scope

- Editar o borrar desde el panel (D-B6): se hace en Transacciones.
- Mini-gráfico, línea de tendencia o comparativa mes a mes (D-B4).
- Panel en el dashboard principal (D-B14): el componente queda listo, no se enchufa.
- Arrastrar para cerrar el sheet (D-B15).
- Serie por categoría mes a mes en el backend: solo el promedio de 6 meses.
- Navegación por teclado sobre las barras del flujo de caja.
- Cambios en `categories/[id]` o en `/transactions`.
- Cambios de modelos o migraciones: no hay.

## Further Notes

- El comportamiento actual que se reemplaza lo describen `docs/specs/fase_40_spec.md` y el commit
  `98b0801` (PR #31, drill-down y hover animado de Analítica).
- Los hechos del código verificados al redactar: `GET /transactions` ya filtra por `category_id`,
  `currency`, `type`, `account_id` y rango de días; `category-distribution` no tiene serie por mes;
  `CashflowData` no tenía `net`.
- Si la Fase 41 ya está mergeada, el panel no necesita campos de monto; las dos fases son independientes.

## Decisiones resueltas con el usuario (2026-12-05)

Las del `/grilling`: D-B1 → D42-3; D-B2 → D42-4; D-B3 → D42-5; D-B4 → D42-7; D-B5 → D42-1; D-B6 → D42-7;
D-B7/D-B8 → D42-6; D-B9 → D42-7; D-B10 → D42-7; D-B11/D-B12 → D42-8; D-B13 → D42-9; D-B14/D-B15 → D42-10.
A confirmar en `/analyze-spec`: D42-1 (endpoint aparte), D42-2 (`net` aditivo), D42-4 (focus trap solo
<768 px), D42-6 (cierre con `back()` vs `replace`), D42-5 (callbacks en vez de `href`).

## Orden de ejecución

1. [backend] Endpoint `GET /dashboard/category-monthly-average` + schema + ventana de 6 meses en
   `app/api/dashboard.py` (o servicio) con `periods.py` — D42-1. Depende de: —
2. [backend] Campo `net` en `CashflowData` y en el cálculo de `cashflow-series` — D42-2.
   Depende de: 1  (mismo archivo `dashboard.py` y mismo módulo de schemas que el paso 1; no es `[P]`)
3. [backend] Tests de 1 y 2 (pytest sobre Postgres) — D42-1, D42-2, D42-12. Depende de: 1, 2
4. [docs] `BUSINESS_RULES.md`, `backend/docs/API_REFERENCE.md` y `frontend/docs/API_CONTRACT.md`
   (endpoint nuevo + `net`); regenerar tipos con `pnpm gen:types` contra el backend de dev (`:8001`) —
   D42-1, D42-2. Depende de: 1, 2
5. [frontend] [P] Funciones puras: `validateDetalleParam`, recorte de mes a medias (extraído de
   `bucketHref`) y obsolescencia + tests unitarios — D42-6, D42-8, D42-9, D42-12. Depende de: —
6. [frontend] [P] `DetailPanel` genérico (drawer/sheet, modalidad, foco, Esc, ✕, `useDialogFocus`,
   `useDialogCounter`) — D42-3, D42-4, D42-10. Depende de: —
7. [frontend] Hooks y query keys (`useCategoryMonthlyAverage`, lista paginada del panel) y
   `STATE_AND_FETCHING.md` — D42-7, D42-11. Depende de: 4
8. [frontend] Contenido del panel: `CategoryDetailContent` y `BucketDetailContent` (cifras, presupuesto,
   lista 20 + «Cargar más», pie, skeleton/error) — D42-7, D42-11. Depende de: 5, 6, 7
9. [frontend] `CategoryDonutChart` y `CashflowChart`: `onCategorySelect`/`onBucketSelect` en vez de
   `href`; barras en 0 siguen sin ser clicables — D42-5. Depende de: —
10. [frontend] Integración en `analytics/page.tsx`: param `detalle` con push/replace/back, cierre al cambiar
    filtros, descarte de `detalle` obsoleto, retiro de `categoryHref`/`bucketHref` — D42-6, D42-8, D42-9.
    Depende de: 8, 9
11. [docs] `UI_SYSTEM.md`, `COMPONENTS_GUIDE.md` (`DetailPanel`) y `frontend/docs/ARCHITECTURE.md` si
    aplica — D42-3. Depende de: 10
12. [verif] `/run-tests`, `pnpm build` y recorrido manual completo (lista de Testing Decisions) en el
    stack de dev — todas las decisiones. Depende de: 3, 10, 11

## Desviaciones registradas al cerrar (2026-12-05)

- **`history.pushState`/`replaceState` nativo con marcador.** Abrir desde cerrado usa `window.history.pushState` y cambiar de categoría `replaceState`, en vez de `router.push`/`router.replace` (D42-6): `router.push` no deja escribir un marcador en el estado de la entrada, y Next integra el API nativo con `useSearchParams`. El marcador (`oikosDetalle`) lleva un id aleatorio por montaje de la página; `detalleCloseAction` decide `back()` solo si coincide. Tras una recarga o al volver a la página el id no coincide y se cierra con `router.replace`, para que `back()` no saque al usuario de Analítica.
- **El drawer empuja el contenido.** Con el drawer abierto la página añade `md:pr-[25rem]` para que la dona siga visible y clicable (D42-4); entre 768 y ~1000 px los gráficos quedan estrechos.
- **Cierre al cambiar `type` o `neto`** de la dona (se suma a D42-8): esos handlers incluyen `detalle: null` en la misma actualización de URL. `reference` y el modo de serie no cierran el panel.
- **Barra de presupuesto oculta con filtro de cuenta.** `budgets-progress` es global y el Total de la rebanada está filtrado por cuenta; se contradirían, así que la barra solo aparece con período «mes» y «Todas las cuentas».
- **Modo neto:** la lista no lleva `type` y mezcla ingresos y gastos; el panel lo avisa con una línea sobre la lista. Las cifras no cambian.
- **Casos límite sin resolver:** el promedio mensual no tiene «Reintentar» propio (si falla muestra «—»; solo la lista reintenta), y pasar de una categoría a una barra remonta `DetailPanel` (parpadeo de foco).
- **Corrección posterior al merge (2026-12-06):** la primera versión pasaba `{ ...window.history.state, oikosDetalle }` a
  `history.pushState`. Con las marcas internas de Next (`__NA`) el `pushState` parchado de Next no sincroniza
  `useSearchParams`: la URL cambiaba pero el panel **no abría** (solo abría al recargar). Ahora el estado lleva solo
  `{ oikosDetalle }` y Next agrega las suyas. Verificado en navegador (Chrome for Testing): abrir, cambiar de categoría
  (1 sola entrada de historial), «atrás», ✕ en sesión y tras recargar, Esc, barra del flujo, recarga con `?detalle=`,
  cambio de período y vista móvil.
