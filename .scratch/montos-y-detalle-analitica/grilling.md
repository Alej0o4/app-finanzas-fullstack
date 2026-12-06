# Grilling — montos legibles y detalle de Analítica (2026-12-05)

> Resultado del `/grilling` (paso 2 de `docs/WORKFLOW.md`). **Es el insumo de `/to-spec`**: no hay
> spec ni código todavía. Las decisiones las tomó el dueño; los hechos del código los verificó el
> agente. `mockup.html` (misma carpeta) es el prototipo visual usado para decidir: abrirlo en un
> navegador, no es código de la app.

## Origen

Dos molestias del uso diario, reportadas por el dueño:

1. Los montos se escriben como número plano (`15000000`) y hay que contar ceros para saber si son
   quince o ciento cincuenta millones.
2. Desde Analítica, el clic en la dona o en las barras del flujo de caja manda a otra página
   (`categories/[id]` o `/transactions` con filtros) y el dueño se pierde: no puede volver rápido
   a donde estaba. Pidió evaluar una ventana emergente con la información filtrada.

Son **dos cambios independientes** → dos fases, dos specs, dos PRs (decisión D-E1).

## Hechos del código (verificados 2026-12-05)

- Los campos de monto son `<input type="number">` (`components/modals/TransactionModal.tsx:202`,
  `components/forms/TransactionCaptureForm.tsx:185`, y ~10 más: sobres, CDT, recurrentes,
  transferencias, presupuestos, cuentas, onboarding, Ajustes).
- `lib/validateAmount.ts` (`validateAmountText`) valida el **texto** con `^-?\d+(\.\d+)?$`: solo
  punto decimal y sin separadores de miles; máx. 2 decimales y 12 enteros (igual que
  `Numeric(14,2)`). Hay que adaptarlo (o normalizar antes) para el campo formateado.
- `lib/formatters.ts` ya muestra `es-CO` (`$ 1.234,50`), con COP sin decimales si el monto es entero.
- `analytics/page.tsx` decide el destino del clic: `categoryHref` (≈ línea 215: período `month` →
  `categoryDetailHref` → `categories/[id]`; otro período → `/transactions?start&end&preset=custom&category`)
  y `bucketHref` (≈ línea 191: `/transactions?start&end&preset=custom`, recortando meses a medias al
  rango personalizado). `CategoryDonutChart.tsx:324,399` y `CashflowChart.tsx:236` hacen `router.push`.
- `categories/[id]/page.tsx` (696 líneas) solo entiende meses. Se enlaza desde `/categories`,
  desde las tarjetas de presupuesto del dashboard (`app/(dashboard)/page.tsx:460`) y desde Analítica.
- `CategoryDonutChart` y `CashflowChart` también se usan en el dashboard principal.
- `components/transactions/TransactionList.tsx` ya soporta editar/borrar y paginación.
- `components/ui/ModalShell.tsx` es modal centrado; el foco/Escape viven en
  `lib/hooks/useDialogFocus` y `useDialogCounter` (reutilizables).
- Backend: `GET /dashboard/category-distribution` devuelve el total por categoría en **un rango**,
  con `currency`, `account_id`, `type`, `neto`. **No existe** ninguna serie por categoría mes a mes.
  `GET /dashboard/cashflow-series` no filtra por categoría. Las transacciones se listan con
  `GET /transactions` (filtros de categoría, rango y cuenta).

## Fase A — `AmountInput` (solo frontend)

- **D-A1 · Decimal al escribir:** se acepta **coma o punto** como decimal (el primero que se
  teclee; los demás se ignoran). Los miles los inserta el campo solos, con `.` (es-CO). Así `1.5`
  nunca se convierte en 15.
- **D-A2 · Decimales en COP:** siempre permitidos pero no forzados (máx. 2, como el backend).
- **D-A3 · Prefijo de moneda:** el código de la moneda de la cuenta (`COP`/`USD`) como prefijo
  dentro del campo cuando el formulario ya conoce la cuenta.
- **D-A4 · Sin línea de ayuda** tipo «quince millones» en esta versión (se puede agregar después).
- **D-A5 · Alcance:** un único componente `AmountInput` reemplaza **todos** los campos de monto
  (no formatear solo algunos).
- **D-A6 · Contrato con el resto del código:** el campo muestra texto formateado, pero entrega al
  formulario el valor limpio (`"15000000"` / `"1234.50"`), que es lo que ya esperan
  `validateAmountText` y `Number(...)` al enviar. Riesgo principal a cubrir con tests: ambigüedad
  `1.500` (¿1,5 o 1500?) y posición del cursor al formatear mientras se escribe.

## Fase B — panel de detalle de Analítica (frontend + un parámetro de backend)

- **D-B1 · Contenedor:** drawer lateral en escritorio y bottom sheet en móvil; un solo componente
  adaptativo, corte en **768 px** por CSS (no por JS).
- **D-B2 · Modalidad:** el drawer es **no modal** (sin velo, la dona sigue activa, Esc y ✕ cierran,
  el foco va al panel al abrir y vuelve a la rebanada/barra al cerrar). El sheet es **modal**
  (velo, foco atrapado, `useDialogFocus` + `useDialogCounter`). Motivo: hay que poder cambiar de
  categoría con el panel abierto (D-B7).
- **D-B3 · Disparadores:** clic en una rebanada de la dona **y** en una barra del flujo de caja.
  Barra en 0 sigue sin ser clicable (regla ya existente de `docs/UI_SYSTEM.md`): el panel nunca
  abre vacío.
- **D-B4 · Contenido:** encabezado (color/nombre, % del período), **tres cifras** y lista de
  movimientos. Dona/categoría: *Total · Movimientos · Promedio mensual* (+ barra de presupuesto si
  la categoría tiene uno). Barra de flujo: *Gasto · Ingreso · Neto*. **Sin mini-gráfico.**
- **D-B5 · Promedio mensual** (reemplaza al «promedio por movimiento» del mockup): promedio del
  gasto de esa categoría en los hasta **6 meses completos anteriores** al período visto (sin
  incluirlo), misma moneda y cuenta; meses sin gasto cuentan 0; con menos de 6 meses de historia se
  divide entre los meses transcurridos desde el primer movimiento (mínimo 1); sin historia previa
  muestra «—». Etiqueta: «Prom. mensual (6 m)». **Lo calcula el backend** (parámetro nuevo en
  `category-distribution` o endpoint pequeño — a decidir en la spec) porque el backend es la fuente
  de verdad de los cálculos financieros; no se divide en el frontend.
- **D-B6 · Solo lectura:** sin editar ni borrar desde el panel. Pie con «Ver en Transacciones →»
  (filtro de categoría/rango/cuenta ya puesto) para el caso de editar.
- **D-B7 · Cambiar de categoría con el panel abierto:** el contenido cambia sin cerrarse y **reemplaza**
  la entrada del historial (no apila), de modo que «atrás» siempre cierra el panel en un paso.
  Abrir desde cerrado sí agrega entrada.
- **D-B8 · Estado en la URL:** `?detalle=cat:<id>` / `?detalle=bucket:<YYYY-MM-DD|YYYY-MM>`,
  junto a los parámetros de período que ya existen (`?ref=`, etc.). «Atrás» y Esc cierran;
  recargar lo reabre.
- **D-B9 · Filtros que respeta:** exactamente lo que representa el gráfico: período (semana, mes,
  año, rango personalizado), moneda y cuenta de Analítica, transferencias fuera. El total del
  encabezado sale del mismo dato que la rebanada/barra (nunca difiere de lo que se ve). La lista
  usa el endpoint de transacciones con esos filtros, sin cambios de backend.
- **D-B10 · Paginación:** primeros 20 movimientos + «Cargar más».
- **D-B11 · `?detalle=` obsoleto** (categoría borrada, sin movimientos en ese período/filtro): se
  ignora en silencio y se limpia de la URL; no se abre un panel vacío.
- **D-B12 · Cambiar período, moneda o cuenta con el panel abierto:** el panel se **cierra**.
- **D-B13 · `categories/[id]` no cambia:** se queda como vista completa (con edición y presupuesto),
  accesible desde `/categories` y desde los presupuestos del dashboard. Analítica deja de enlazarla;
  `categoryHref`/`bucketHref` de Analítica se eliminan o se reducen al enlace del pie.
- **D-B14 · Alcance de pantallas:** solo Analítica en esta fase. El componente se diseña reutilizable
  (`DetailPanel` o similar) para enchufarlo luego al dashboard sin reescribirlo.
- **D-B15 · Sin arrastre** para cerrar el sheet en la primera versión (bastan ✕, tocar fuera, Esc y
  «atrás»).

## Entrega (D-E1)

Dos fases separadas, cada una con su spec y PR, **empezando por `AmountInput`** (más chico, toca más
pantallas; así el panel nuevo ya nace usando el campo formateado).

## Pendiente para `/to-spec` (no decidido)

- **Numeración de fase.** Las Fases 35–40 están hechas y `docs/specs/` llega a `fase_40_spec.md`,
  pero `docs/ROADMAP.md` ya reserva tentativamente **41 = «Págate primero»** y **42 = «Cierre de
  mes»**. Opciones: (a) estas dos pasan a ser 41 y 42 y las planeadas se corren a 43/44 (recomendado:
  son molestias de uso diario y más chicas), o (b) usar 43/44 sin tocar lo planeado. Decide el dueño
  al abrir `/to-spec`.
- **Forma del backend del promedio mensual** (parámetro nuevo en `category-distribution` vs.
  endpoint aparte) y su nombre en `BUSINESS_RULES.md`/`API_REFERENCE.md`. Es una decisión de diseño
  técnico, no de producto: el agente puede proponerla en la spec como decisión y el dueño la revisa
  (o dejarla como `[NEEDS CLARIFICATION]`).
- Si el primer cambio de `AmountInput` justifica o no migrar `validateAmountText` para recibir el
  valor formateado (alternativa: validar siempre el valor limpio).

## Cómo retomar

1. Abrir una conversación nueva en el repo y leer este archivo y `mockup.html`.
2. Correr `/to-spec` para la **Fase A (`AmountInput`)**; luego otra para la Fase B. Una spec por fase,
   con `## Orden de ejecución` etiquetado y `[NEEDS CLARIFICATION]` solo si algo queda abierto
   (`docs/agents/issue-tracker.md`).
3. `/analyze-spec NN` antes de implementar (`docs/WORKFLOW.md`, pasos 4–5).
4. Para Fase B: `docs/specs/fase_40_spec.md` y el commit `98b0801` (PR #31, drill-down de Analítica
   y hover animado) describen el comportamiento actual que se reemplaza.
