# Guía de Componentes

## Objetivo

Este documento resume los componentes reutilizables del frontend y las reglas para extenderlos sin romper consistencia visual o de datos.

## Principio general

Antes de crear un nuevo componente, revisar si ya existe una pieza reutilizable para:

- navegación;
- modales;
- gráficos;
- layout de listas;
- formularios de alta y edición.

## Componentes principales

### `components/QueryProvider.tsx`

Responsabilidad:

- Proveer `QueryClientProvider` a toda la app.

Cuándo tocarlo:

- Solo si cambian las reglas globales de caché o refetch.

### `components/Sidebar.tsx`

Responsabilidad:

- Navegación principal del dashboard.
- Toggle de colapso/expansión.
- Resaltar ruta activa.

Reglas:

- No meter lógica de negocio en el sidebar.
- Mantener el mapa de rutas alineado con el dashboard real.

### `components/modals/TransactionModal.tsx`

Responsabilidad:

- Crear transacciones desde un modal reutilizable.

Props principales:

- `isOpen`
- `onClose`
- `onSuccess?`
- `defaultType?`
- `title?`

Comportamiento:

- Carga cuentas y categorías solo cuando el modal está abierto.
- Filtra categorías por tipo de transacción, o por todas (toggle "+ Mostrar todas las
  categorías", Fase 31 F3) vía `lib/categoryVisibility.ts` — ver la misma regla documentada
  en `EditTransactionModal` arriba, compartida entre los dos modales.
- `noValidate` con errores de campo por debajo de cada input (Fase 31 F2/H13) — antes
  dependía de los globos nativos del navegador, a diferencia del resto de la app; el monto
  se valida con `lib/validateAmount.ts`.
- Invalida las queries afectadas al guardar.

Reglas:

- No duplicar este formulario en otras pantallas.
- Si se modifica el payload, actualizar también la documentación de API.

### `components/modals/EditTransactionModal.tsx`

Responsabilidad:

- Editar una transacción existente (contraparte de `TransactionModal`, que solo crea).

Props principales:

- `isOpen`, `transaction`, `accounts`, `categories`, `isSaving`, `onClose`, `onSave`.

Comportamiento:

- Extraído de `transactions/page.tsx` en Fase 27 (`docs/specs/fase_27_spec.md`) — antes vivía
  inline en la página.
- Owns el estado del formulario internamente; el padre lo monta con `key={editSessionKey}`
  (incrementado en cada apertura) para forzar un reset limpio en vez de un `useEffect`
  sincronizando props → estado.
- Validación por campo con foco automático en el primer error (mismo patrón que `TransactionModal`),
  con `lib/validateAmount.ts` para el monto (Fase 31 F2).
- **Toggle de categorías "+ Mostrar todas las categorías / ← Solo del tipo"** (Fase 31 F3,
  igual que `TransactionModal`): arranca **activado** si la categoría original de la
  transacción es de la otra naturaleza que su tipo (un reembolso — un ingreso en una
  categoría de gasto). La lista visible sale de `lib/categoryVisibility.ts`
  (`getVisibleCategories`), compartida con `TransactionModal` — categorías ocultas
  ("oculta para mí", Fase 18) no se listan salvo la categoría original de la transacción, que
  siempre aparece (así el `<select>` nunca arranca en blanco). Si al cambiar el tipo o al
  apagar el toggle la categoría elegida deja de estar entre las opciones visibles, se resetea
  a "Selecciona…" y el error de campo pide elegir una — lo que se ve en el `<select>` es
  siempre lo que se envía.

Reglas:

- No duplicar este formulario en otras pantallas.
- No duplicar la regla de categorías visibles — usar `getVisibleCategories`.

### `components/charts/BudgetRing.tsx`

Responsabilidad:

- Pintar el estado de ejecución de un presupuesto.

Props principales:

- `categoryName`
- `budgetAmount`
- `spentAmount`
- `percentage` — **Fase 31 F9 (Q12, QA-012)**: el porcentaje real que ya calcula el backend
  (`BudgetProgress.percentage`). El componente ya NO lo recalcula con `spent / limit` — regla
  de `AGENTS.md` de no recomputar agregados del backend en el cliente. Los dos consumidores
  (`app/(dashboard)/page.tsx` y `app/(dashboard)/accounts/[id]/page.tsx`) lo pasan.

Comportamiento:

- El texto muestra `percentage` redondeado a entero, **sin tope** (106%, no 100%) — el mismo
  número que la notificación de presupuesto excedido.
- El anillo se dibuja en dos vueltas superpuestas (Fase 31 F9, Q16): la primera es
  `min(percentage, 100)`, con los colores de siempre (primario, warning desde 80%, danger
  desde 100%); la segunda, solo cuando `percentage > 100`, es `min(percentage − 100, 100)` —
  el exceso, dibujado en el token `--color-danger-strong` (ver `UI_SYSTEM.md`). Tope visual en
  200% (una segunda vuelta completa); el texto sigue mostrando el valor real sin tope.
- Usa colores semánticos para estados normal, warning y danger.

Reglas:

- No pasarle cadenas sin convertir a número.
- No depender de variables CSS dentro de SVG si el render es inestable; preferir colores compatibles con SVG/Recharts.
- No recalcular `percentage` en el componente ni en los consumidores — viene del backend.

### `components/ui/Switch.tsx`

Responsabilidad:

- Toggle booleano accesible: un `<input type="checkbox" role="switch">` estilizado (Fase 14 §14.6.2, primera página de Ajustes).

Props principales:

- `label?: string`
- `description?: string`
- Hereda todas las props estándar de input incluyendo `checked`, `onChange`, `disabled` e `id`.

Reglas:

- Para estados binarios de preferencias (p. ej. `weekly_summary_enabled`), no para acción destructiva.
- Mientras una mutación persiste el cambio, pasar `disabled` para evitar toggles encadenados; si la mutación falla, revertir al valor confirmado por el servidor y mostrar error.

### `components/ui/AmountInput.tsx` (Fase 41)

Campo de dinero: **todo monto, límite, saldo, meta o tasa de cambio usa este componente** en lugar
de `<Input type="number">`. Envuelve a `Input` (hereda `label`, `error`, `className` y `ref`, que los
formularios usan para el foco automático al error) y muestra el texto con miles es-CO
(`15.000.000`, `1.234,50`) mientras se escribe.

- **Contrato:** `value` y `onChange(clean)` manejan el valor **limpio** (`"15000000"`, `"1234.50"`,
  `""`; nunca `"12."`). El estado del formulario, `Number(...)` al enviar y `validateAmountText`
  quedan iguales: se valida siempre el valor limpio.
- `currency?` (`COP`/`USD`/`EUR`) muestra el código como prefijo dentro del campo (prop `prefixText`
  de `Input`); pasarlo donde el formulario ya conoce la cuenta o la moneda.
- Al **teclear**, `,` es siempre el decimal. `.` también, hasta el tercer dígito: ahí pasa a miles y el
  campo lo muestra (`1.50` es 1,5; `1.500`, mil quinientos; `0.500` nunca son miles). El campo recuerda
  cuál se tecleó en `dots` (`DotMemory`, Fase 55).
- Al **pegar** rige la heurística de `interpretPasted` (`1.500` y `1,500` son miles; `1.500,25` y
  `1,500.25` decimal), que ignora los separadores sueltos de los extremos (`$50.000,00.`).
- Tope: 12 enteros y 2 decimales. Sin `min`/`max`/`step`.
- Si `value` cambia desde afuera (abrir editar, resetear), el texto visible se resincroniza.
- La lógica pura vive en `lib/amountFormat.ts` y se prueba con `pnpm test` (vitest).
- No migran: porcentajes (Tasa E.A. del CDT) ni conteos (meses del sobre); siguen con `type="number"`.

### `components/ui/SegmentedControl.tsx`

Responsabilidad:

- Grupo de opciones excluyentes (Fase 29 §F4). Extraído del selector de período inline de Analítica y reutilizado por los chips de moneda del dashboard y de Analítica.

Props principales:

- `options: { value: string; label: string }[]`
- `value: string`
- `onChange: (value: string) => void`
- `ariaLabel?: string` — nombre accesible del grupo (`role="group"`).
- `className?: string`

Comportamiento:

- Cada opción es un `<button>` con `aria-pressed`, no un `radiogroup`.
- Es genérico: no sabe de meses ni de monedas. Devuelve `string`; si el caller maneja una unión literal, la conversión se apoya en que las opciones solo salen de su propia lista.

Reglas:

- El estado lo decide el caller (`useQueryParamState`, `useState`…); el control no guarda nada.
- Pasar siempre `ariaLabel`: los chips de moneda y los presets de período se ven idénticos y sin él un lector de pantalla no distingue qué son.
- Con una sola opción no tiene sentido renderizarlo (así lo hacen los chips de moneda del dashboard y de Analítica).

### `components/AnalyticsSummary.tsx`

Responsabilidad:

- Pintar la tarjeta de KPIs de Analítica (Ingresos / Gastos / Balance Neto).

Props principales:

- `totalIncome: number`
- `totalExpense: number`
- `net: number` — **Fase 30 F3 (H3)**: neto del período (ingresos − gastos), calculado por el backend. El frontend ya no resta; usa este valor directamente.
- `savingsRate: number | null` — Fase 49: tasa de ahorro del período, del backend. Sale como frase bajo "Balance Neto" (`savingsCaption` de `lib/savings.ts`, compartida con el dashboard); con `null` no aparece.
- `currency?: string` — Fase 29 §F7: moneda en la que vienen los montos. Si se omite, cae a la preferida global (`config.currency`); la página siempre pasa la moneda efectiva de la vista, para que una cuenta USD no se formatee como COP.

Comportamiento:

- Calcula `color` del balance neto en función de `net` (no de `totalIncome - totalExpense`).
- Usa `formatCurrency` con la moneda activa.

Reglas:

- No recalcular totales en el componente: el backend es la fuente de verdad.

### `components/CategoryDonutChart.tsx`

Responsabilidad:

- Pintar la distribución por categorías (dona de Recharts) con controles de tipo (gastos/ingresos), modo (bruto/neto), referencia (% de gastos vs % del ingreso total) y categorías ocultas.
- Mostrar la configuración activa en una línea bajo el título (`data-testid="donut-config"`).
- Con la prop `onCategorySelect(categoryId)` (Fase 42; antes `categoryHref` + `router.push`), tocar una porción o el chevron «Ver detalle de X» de la leyenda avisa a la página, que abre el panel de detalle. Sin la prop la dona no es clicable (el dashboard principal no la usa). Al pasar el mouse la porción crece con un tween (`HoverSector`) y las demás se atenúan.
- La referencia "Mi ingreso total" solo cambia el denominador del **porcentaje**; el anillo siempre se reparte por proporción entre las categorías visibles, así que los porcentajes pueden superar 100 % y el anillo se ve igual que con referencia a gastos. Es el comportamiento diseñado (Fase 19 §19.3; revisado en la Fase 43), no un bug.
- Ocultar una categoría desde la leyenda la quita de toda la página (Fase 61): `analytics/page.tsx` manda sus ids en
  `exclude_category_id` y el backend recalcula. `components/analytics/HiddenCategoriesNotice` dice cuáles no cuentan y las
  restaura. El estado es local a la página: se olvida al recargar, a propósito.
- `computeDonutSlices(data, opciones)` (exportada, pura) calcula las porciones con su % y el índice de color; la dona y el panel de detalle la comparten para mostrar el mismo % y color, incluso al abrir desde una URL. `getCategoryColor` también se exporta.
- `CashflowChart` (flujo de caja) acepta `onBucketSelect(dateLabel)` (Fase 42; antes `bucketHref`): clic en la columna de un día (o mes, en el período año) con datos en las series visibles avisa con el `date_label` (`YYYY-MM-DD` o `YYYY-MM`). Las columnas en 0 nunca disparan. Al pasar el mouse, las barras de la columna se ensanchan con un tween (`HoverBar`) y las demás se atenúan; una barra con valor 0 no se anima ni se dibuja, y el Tooltip no pinta sombra de fondo (`cursor={false}`).
- Ambos gráficos reciben **callbacks** y no conocen rutas ni paneles: la página (`analytics/page.tsx`) decide qué hacer con la selección (abre el panel de detalle). Sin la prop, el gráfico no es clicable. Hoy solo `analytics/page.tsx` usa ambos componentes.

Props principales:

- `data: CategoryDistributionItem[] | undefined`
- `categoryType`, `onCategoryTypeChange`
- `netMode`, `onNetModeChange`
- `hiddenCategories`, `onHiddenCategoriesChange`
- `referenceMode`, `onReferenceModeChange`
- `totalIncomeForPeriod: number` — **Fase 19 §19.3.4, actualizado Fase 30 F3**: ingreso total del período. Ahora viene de `cashflow-series.total_income` (calculado por el backend), no se suma en el cliente. Denominador cuando `referenceMode === 'income-total'`.
- `currency?: string` — Fase 29 §F7: moneda de los montos (tooltip y leyenda).

Comportamiento:

- Calcula porcentaje de cada categoría contra el denominador correcto (subtotal de gastos o `totalIncomeForPeriod`).
- `hiddenCategories` filtra visualmente; el porcentaje de items visibles NO se re-normaliza si se usa referencia al ingreso total.

Reglas:

- No sumar `totalIncomeForPeriod` en el cliente: viene del backend.

### `components/DetailPanel.tsx` (Fase 42)

Panel de detalle genérico: **drawer lateral en ≥768 px** y **bottom sheet debajo**. No sabe de Analítica: recibe `title`, `subtitle?`, `accent?` (color del punto), `stats?` (cifras), `children` (contenido con scroll), `footer?`, `onClose` y `fallbackFocusRef?`. Se pinta solo con `isOpen` verdadero.

- El layout cambia por CSS (`md:`); solo la modalidad lee el viewport (un único `matchMedia('(max-width: 767px)')` vía `useSyncExternalStore`).
- **Drawer (no modal):** sin velo ni trampa de Tab, `role="complementary"` con `aria-label`; la página sigue activa. Esc y ✕ cierran; el foco va al panel al abrir y vuelve al elemento que lo abrió (o a `fallbackFocusRef` si ya no existe). No hay `useDialogCounter`.
- **Sheet (modal):** velo (tocarlo cierra), `role="dialog"` + `aria-modal`, foco atrapado y restaurado con `useDialogFocus`, y `useDialogCounter` para esconder el banner de instalación.
- Sin arrastre para cerrar. Para enchufarlo en otra pantalla (p. ej. el dashboard) solo hace falta un contenido nuevo; no hay estado global.

### `components/analytics/AnalyticsDetailPanel.tsx` (Fase 42)

Contenido del panel de Analítica sobre `DetailPanel`, solo lectura. Categoría: _Total · Movimientos · Prom. mensual (6 m)_ y barra de presupuesto solo con período «mes» y «Todas las cuentas»; barra del flujo: _Gasto · Ingreso · Neto_ con `net` del backend. La lista (`DetailTransactionList`) muestra 20 + «Cargar más», con skeleton y `QueryErrorState`. El pie «Ver en Transacciones →» usa `transactionsHref` (`lib/analyticsDetail.ts`). El estado vive en `?detalle=` (ver `STATE_AND_FETCHING.md`).

### `components/PeriodNavigator.tsx`

Responsabilidad:

- Navegador `◀ label ▶` de períodos (Fase 29 §F4), compartido por el dashboard (mes) y Analítica (semana, mes o año según el preset).

Props principales:

- `label: string` — rótulo del período visible (p. ej. `"Agosto 2026"`).
- `onPrev`, `onNext: () => void`
- `prevDisabled`, `nextDisabled: boolean`
- `prevLabel?`, `nextLabel?` — `aria-label` de las flechas (default `"Mes anterior"` / `"Mes siguiente"`; Analítica pasa `"Período anterior"` / `"Período siguiente"`).
- `onReset?: () => void` — si se pasa, renderiza el botón de vuelta al período actual.
- `resetLabel?` — texto de ese botón (default `"Volver a este mes"`).

Comportamiento:

- No sabe de fechas: solo dispara handlers. Los límites los calcula el caller (el dashboard, con `first_transaction_month` del summary y el mes en curso; Analítica, con la posición del `ref` en la URL).
- Usa `Button` (`variant="ghost"`, `size="sm"`) y un ancho mínimo en el rótulo para que el control no cambie de ancho al navegar.

Reglas:

- Pasar `onReset` solo cuando el período visible no es el actual; en el período actual el botón no tiene sentido.
- Las fechas y rótulos se arman con los helpers de `lib/dateRanges.ts` (`formatMonthLabel`, `formatMonthName`, `formatMonthParam`, `formatPeriodLabel`, `shiftMonth`, `shiftPeriodRef`), no inline en la página.

### `components/ui/QueryErrorState.tsx` (Fase 33)

Estado de error de carga compartido: `EmptyState` con ícono de alerta, mensaje específico por
pantalla y botón "Reintentar" que recibe el `refetch` de la query que falló. Úsalo en vez de armar
un bloque inline; una pantalla con datos vacíos **no** debe mostrarse cuando la query falló
(`isError`), ni un `$ 0` como si fuera dato. Una query con `enabled` dependiente de otra (p. ej.
Analítica depende de las cuentas) tiene que mostrar el error de la que falla.

### `lib/hooks/useDialogFocus.ts` y `useDialogCounter.ts` (Fase 33)

- `useDialogFocus` es la lógica de foco de los diálogos (foco inicial configurable, trampa de Tab,
  Escape, restauración del foco al cerrar). La usan `ModalShell` y `ConfirmDialog`
  (`role="alertdialog"`, foco inicial en "Cancelar").
- `useDialogCounter` suma/resta un diálogo abierto en `useUiStore`; `InstallPrompt` no se renderiza
  mientras el contador sea mayor que cero. Todo diálogo nuevo debe usarlo.
- `useDialogBack` (QA-069) hace que el botón atrás cierre el diálogo de arriba. Lo usan `ModalShell` y
  `ConfirmDialog`. Cada diálogo abierto tiene una entrada extra en el historial, apilada al abrirlo: si lleva a otra
  página, navega con `replace` y **sin cerrarlo antes**.

## Componentes por dominio

### Dashboard

- Dos columnas (Fase 45): `ReviewStrip`, balance + `AvailableCard`, presupuestos | categorías y últimos movimientos. Las secciones usan `components/ui/SectionCard` (título + acción) y resumen sus listas con `components/ui/ShowMoreButton` ("Ver N más", despliega en el mismo sitio). `AvailableCard` (Fase 46) muestra "Libre este mes" en grande si `pending_recurring > 0` y "Disponible real" si no; todas las cifras vienen del resumen. Salvo `RecentTransactionsSection` y `ReviewStrip`, el dashboard filtra por la moneda principal mientras `show_other_currencies` esté apagado (se cambia solo en Ajustes).
- `components/charts/BudgetProgressBars.tsx`: presupuestos en barras, por `percentage` descendente, 4 visibles; mismos umbrales que `BudgetRing`, que queda para los detalles de cuenta y de categoría.
- Puede incluir bloques de métricas y transacciones recientes.
- Debe delegar el formulario de creación a `TransactionModal`.
- Navega por mes con `PeriodNavigator` (`?month=YYYY-MM`, Fase 29 §F5). Dos secciones viven en componente propio porque arrastran su propia query y sus estados de carga/error/vacío:
  - `components/charts/CategoryBreakdownSection.tsx` — "Gastos por Categoría" del mes visible: chips de moneda (`SegmentedControl`, solo con más de una moneda) sobre `CategoryBreakdownBars` (con `maxRows={5}` y `bare`). Props: `monthKey?` (segmento de mes de la query key, `undefined` en el mes en curso), `range` (rango ISO del mes; en el mes en curso termina al fin del día UTC de hoy), `currencyOptions`, `preferredCurrency`, `emptyMessage?`. La moneda elegida es estado local (`string | null`, donde `null` = "la preferida", así sigue a `preferredCurrency` si llega o cambia después del primer render); si no tiene gastos en el mes visible, se vuelve a la preferida en el render (sin `useEffect`).
  - `components/transactions/RecentTransactionsSection.tsx` — "Últimos movimientos" (5 del mes visible) vía `useTransactions` (key `transactions`, así que editar o borrar también la refresca). Props: `range`, `monthName` (en minúscula), `viewAllHref` (link a `/transactions` filtrado al mes, de `monthTransactionsHref`). Formatea cada monto en la moneda de la transacción, no en la preferida.
- El padre arma el rango y las opciones de moneda; las secciones solo los consumen.

### Analytics

- Usa Recharts directamente.
- La lógica de colores para categorías debe mantenerse local a la vista mientras no exista un componente compartido.
- Presets de período y chips de moneda con `SegmentedControl`; navegación del período con `PeriodNavigator` (salvo en `custom`, que no tiene período de calendario que navegar) — Fase 29 §F6.
- `AnalyticsSummary`, `CashflowChart` y `CategoryDonutChart` reciben `currency?` (Fase 29 §F7): la moneda en que se formatean sus montos. Si se omite, caen a la preferida global (`config.currency`); la página siempre pasa la moneda efectiva de la vista, para que una cuenta USD no se formatee como COP.
- **`CashflowChart` y la opción `integer` de `formatCurrency`** (Fase 31 F7, Q8, QA-007):
  `lib/formatters.ts` muestra decimales por default (COP con mínimo 0/máximo 2; el resto con
  2 siempre — antes todo se redondeaba a la unidad, incluido USD). `CashflowChart` es el único
  consumidor de `formatCurrency(amount, currency, locale, { integer: true })`: lo usa el
  `tickFormatter` del eje Y, el cálculo de `yAxisWidth` y el `formatter` de los `LabelList`
  sobre las barras, para que ejes y etiquetas sigan compactos y sin decimales. El tooltip del
  mismo gráfico (`formatAmount`, sin la opción) sí muestra decimales, como el resto de la app.

### Recurrentes (Fase 37)

Página `app/(dashboard)/recurring/page.tsx` y subcomponentes en `components/recurring/`:

- `PendingRecurringSection` — bloque "Por confirmar": Confirmar (con "Editar monto" opcional), Saltar (con confirmación accesible). Solo la ocurrencia `is_next` es accionable.
- `RecurringRuleCard` — tarjeta de regla: costo mensualizado, pausar/reanudar, editar, eliminar (confirmación vía `useConfirmStore`) y aviso de cuenta/categoría borrada.
- `RecurringFormModal` — crear/editar sobre `ModalShell`; al editar `frequency`, `start_date` y `type` son solo lectura. Acepta `suggestion` para prellenar el alta (D16).
- `RecurringCalendarSection` — 12 meses, totales por moneda, insignia "Anual", "Vencida" y `monthly_commitment`.
- `RecurringSuggestionsSection` — cargos anuales detectados; no se muestra si no hay.
- `components/ReviewStrip` — franja "Por revisar" del dashboard (Fase 45; reemplaza `PendingRecurringCard` y `DueCdtCard`): recurrentes por confirmar y CDT por vencer o vencidos; no ocupa lugar si no hay nada.
- `LinkPaymentModal` — "Ya lo pagué" / "Ya lo recibí" (Fase 52): elegir el movimiento que pagó la próxima ocurrencia. Se abre desde "Por confirmar" y desde la tarjeta si `can_link`.
- `RecurringMatchDialog` — montado en el layout: tras registrar un movimiento parecido, "¿Es el pago de «X»?". Al cerrarse sigue con `IncomeSplitDialog` si era un ingreso.
- `recurringPresentation.ts` — etiquetas de frecuencia y `formatMonthLabel`. `Chip` vive en `components/ui/`, y `formatDay` y `money` en `lib/formatters.ts`.

### CDT (Fase 38)

Página `app/(dashboard)/cdts/page.tsx` y subcomponentes en `components/cdts/`:

- `CdtCard` — tarjeta de CDT vigente (valor hoy, barra `elapsed_days / term_days`, rendimiento a hoy, valor al vencimiento, insignia de alerta; Redimir / Editar / Eliminar con confirmación vía `useConfirmStore`) o redimido (rendimiento realizado, fecha y "Deshacer redención"; sin Eliminar si tiene transferencias vinculadas, porque el servidor responde `409`). `/cdts` oculta los redimidos salvo con el interruptor "Mostrar redimidos (N)".
- `CdtFormModal` — crear/editar sobre `ModalShell`; selector opcional de cuenta de origen (misma moneda; sin cuenta no mueve saldos). Fechas como `YYYY-MM-DD`.
- `CdtRedeemModal` — fecha de redención, monto recibido opcional (vacío = lo calcula el backend) y cuenta de destino opcional (misma moneda).
- `CdtUndoModal` — "Deshacer redención" (Fase 54): cuánto sale, de qué cuenta y el saldo resultante, antes de confirmar.
- `NetWorthLine` — línea "Patrimonio total" de `/accounts` (`net_worth` del backend; en el dashboard hasta la Fase 45).
- `cdtPresentation.tsx` — `formatRate`, `daysToMaturityLabel` y `CdtAlertBadge`. Usa `components/ui/Chip`.

### Transferencias (Fase 39)

- `components/modals/TransferModal.tsx` — "Transferir" (crear) y editar transferencia cuenta↔cuenta. Monto de entrada o tasa según las monedas; toasts con tasa implícita y avisos. Se abre desde el FAB (`FabManager`) y desde el botón de `/transactions`; para editar se monta con `key` y la prop `transfer`.
- `components/transactions/TransactionActions.tsx` — Editar y Eliminar de una fila, en las tres listas. Con `cdt_id`, Eliminar queda `aria-disabled` y explica por qué (Fase 54); `EditTransactionModal` bloquea monto, cuenta, tipo y fecha.
- `TransactionList` renderiza filas `kind: 'transfer'` (icono de flechas, sin signo, `origen → destino`, ambos montos si cambia la moneda; las de CDT son solo lectura con nota). `TransactionFilters` (rediseño 2026-12-22) es una fila de pastillas `components/ui/FilterPill` (menú de opción única: Escape, clic afuera y Tab lo cierran; se ancla a la derecha si no cabe): período, cuenta y categoría, más el botón "Sin transferencias". Con "Personalizado" las dos fechas se editan dentro de la pastilla del período. "Limpiar" solo aparece con algún filtro activo. Fase 46: `FilterPill` acepta un arreglo en `value` (selección múltiple: el menú queda abierto y `onChange` recibe la opción tocada); la pastilla de categoría lo usa y hay una de tipo. Con tipo o categoría activos, "Sin transferencias" se oculta. `?category=` lleva ids separados por coma (`lib/categoryFilter.ts`).

### Cuentas y categorías

- Usan tarjetas con lista y acciones flotantes.
- `components/accounts/AccountAvailability` — desglose bajo un saldo (Fase 60): apartado en sobres, disponible real, recurrentes
  pendientes y libre este mes. Solo pinta cifras del backend y no se muestra si no hay nada comprometido. `linked` enlaza los conceptos;
  va apagado dentro de una tarjeta que ya es un enlace.
- Los modales de creación/edición todavía son específicos de cada pantalla, salvo que se extraigan en una iteración futura.

## Reglas de diseño para nuevos componentes

- Deben usar tokens semánticos del sistema visual.
- Deben recibir props claras y serializables.
- Deben evitar lógica de negocio pesada.
- Si necesitan datos del servidor, hacerlo mediante React Query y no con fetch suelto.

## Convenciones de composición

- Las páginas deben componer componentes pequeños en lugar de contener JSX repetido.
- Los componentes reutilizables deben tener responsabilidad única.
- Los componentes con side effects deben documentar sus invalidaciones de queries.

## Recomendación práctica

Si una UI aparece dos veces, primero pensar en un componente compartido. Si una regla de negocio aparece dos veces, primero pensar en una abstracción de contrato o una query compartida.
