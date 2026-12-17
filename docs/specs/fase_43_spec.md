# Fase 43 — Ajustes de uso diario: dona, flujo de caja y presupuestos

**Estado**: implementada 2026-12-17 (rama `worktree-ajustes-uso-dona-presupuestos`); pendiente el recorrido manual en el stack dev aislado. Spec redactada tras `/grilling` (Q1–Q7), sin `[NEEDS CLARIFICATION]` abiertos.
**Numeración**: Fase 43. "Págate primero" pasa a la 44 y el cierre de mes a la 45 (mismo movimiento
que hicieron las Fases 41/42); las menciones en `ROADMAP.md`, `AGENTS.md` y
`VISION_FINANZAS_RESPONSABLES.md` se renumeran **al cerrar la fase**, no antes.
**Alcance**: solo frontend. Sin migración, sin cambios de modelos, endpoints ni contratos de API.

## Problem Statement

Cuatro molestias halladas por el dueño al usar la app:

1. En Analítica, la dona y el flujo de caja vuelven a su configuración por defecto en cada visita
   (tipo, bruto/neto, referencia, serie), porque esa configuración vive solo en la URL. Reconfigurarla
   cada vez cansa.
2. Al crear un presupuesto, el selector ofrece categorías de gasto que el dueño ocultó. El modal de
   transacciones ya no lo hace.
3. En `/budgets`, tocar una tarjeta de presupuesto no lleva a ningún lado, aunque el dashboard sí
   lleva de una tarjeta al detalle de la categoría.
4. Duda sobre si la dona con referencia "Mi ingreso total" funciona bien cuando los porcentajes pasan
   de 100 % (vio > 500 % en la semana del 14 al 20 de diciembre y el anillo se veía igual que con
   referencia a gastos).

## Solution

1. Los cuatro ajustes de los gráficos se recuerdan en el dispositivo y se aplican al entrar a
   Analítica si el link no trae un valor explícito.
2. El selector de categoría del modal de presupuestos muestra solo categorías de gasto no ocultas
   (conservando la actual al editar).
3. Cada tarjeta de presupuesto lleva al detalle de su categoría, en el mes y la moneda del
   presupuesto.
4. **No se cambia nada.** Se verificó que la dona se comporta como se diseñó en la Fase 19 §19.3; el
   resultado se documenta en esta spec (ver "Hallazgo del punto 4").

### Hallazgo del punto 4 (no es un bug)

`CategoryDonutChart` reparte el anillo por **proporción entre las categorías visibles**
(`dataKey="value"`); la referencia solo cambia el denominador del **porcentaje** que se muestra
(leyenda y tooltip). Con referencia "Mi ingreso total" y gastos > ingreso, los porcentajes suman más
de 100 % (correcto: gastaste más de lo que ingresaste) y el anillo sigue completo y con las mismas
proporciones que con referencia a gastos. Una dona no puede representar > 100 %. Decisión del dueño
(Q6, 2026-12-17): **dejarla tal cual**; sin aviso, sin porción "Sin gastar", sin otro tipo de gráfico.

## User Stories

1. Como dueño, quiero que la dona recuerde si miro gastos o ingresos, para no cambiarlo en cada visita.
2. Como dueño, quiero que la dona recuerde el modo bruto/neto, para no tener que reactivar "Neto" cada vez.
3. Como dueño, quiero que la dona recuerde la referencia (mis gastos / mi ingreso total), para ver siempre el porcentaje que me interesa.
4. Como dueño, quiero que el flujo de caja recuerde la serie (ambos / ingresos / gastos), para no reelegirla.
5. Como dueño, quiero que un link con parámetros explícitos (por ejemplo `?reference=income-total`) mande sobre lo guardado, para que un link compartido o un marcador se vea exactamente como se guardó.
6. Como dueño, quiero que si el link no trae un ajuste se aplique el guardado, para que "entrar a Analítica" ya muestre mi configuración habitual.
7. Como dueño, quiero que elegir de nuevo el valor por defecto también se recuerde, para que volver a "Gastos" o "Bruto" no se pierda al recargar.
8. Como dueño, quiero que el período, la cuenta, la moneda y las categorías ocultas desde la leyenda **no** se recuerden, para que cada visita arranque en el período actual y con todas las categorías visibles.
9. Como dueño, quiero que la app no se rompa si el navegador bloquea el almacenamiento o el valor guardado está corrupto, para que Analítica siempre cargue.
10. Como dueño, quiero que un valor guardado inválido se ignore, para que una edición manual o una versión vieja no deje la vista rota.
11. Como dueño, quiero que la preferencia sea por dispositivo, para no depender de un cambio en servidor (computador y celular pueden diferir).
12. Como dueño, quiero que el selector de categoría al crear un presupuesto solo liste categorías de gasto que no oculté, para no ver opciones que ya descarté.
13. Como dueño, quiero que al editar un presupuesto de una categoría que luego oculté el selector siga mostrando esa categoría, para no cambiarla sin querer.
14. Como dueño, quiero que los presupuestos ya creados de categorías ocultas sigan en la lista de `/budgets`, para no perder de vista un límite activo.
15. Como dueño, quiero tocar una tarjeta de presupuesto y abrir el detalle de su categoría, para ver las transacciones y el progreso sin buscar la categoría a mano.
16. Como dueño, quiero que el detalle abra en el mes que estoy viendo y en la moneda del presupuesto, para que las cifras coincidan con la tarjeta.
17. Como dueño, quiero que editar y borrar sigan funcionando sin abrir el detalle, para no navegar al tocar esos botones.
18. Como dueño, quiero que las tarjetas de una categoría eliminada no sean enlace, para no llegar a un 404.
19. Como dueño en el celular, quiero ver siempre los botones de editar y borrar, para poder usarlos aunque no haya hover.
20. Como dueño que navega con teclado, quiero que la tarjeta sea alcanzable con Tab y muestre foco, para poder abrir el detalle sin mouse.
21. Como dueño, quiero que la dona con referencia al ingreso se siga viendo como hasta ahora, para no tener que reaprender el gráfico.

## Implementation Decisions

Convención de IDs: **D43-n**.

- **D43-1 (Q1)** — Las preferencias se guardan en `localStorage` del navegador, en una sola clave
  versionada (p. ej. `oikos:analytics-chart-prefs:v1`) con un objeto JSON. Sin campo en `User`, sin
  endpoint, sin migración. Si más adelante molesta repetir la configuración por dispositivo, se
  sube a servidor (fuera de esta fase).
- **D43-2 (Q2)** — Se recuerdan exactamente cuatro ajustes: `type` (gastos/ingresos), `neto`
  (bruto/neto), `reference` (gastos/ingreso total) y `series` (ambos/ingresos/gastos). **No** se
  recuerdan `period`, `ref`, `start`/`end`, `account`, `currency` ni las categorías ocultas desde la
  leyenda (`hiddenCategories` sigue en `useState`, Fase 12 Decisión 12.1.3).
- **D43-3 (Q3)** — Precedencia: la **URL explícita gana**; la preferencia guardada rellena solo los
  ajustes cuya clave **no está** en la URL. Se aplica **una vez al montar** Analítica, escribiendo
  los valores faltantes en un único `router.replace` (el mismo `useQueryParamsBatch` que ya usa la
  página, para evitar el problema de snapshots de `searchParams` ya documentado en el hook). Un
  valor guardado igual al valor por defecto no se escribe en la URL (regla existente de
  `useQueryParamState`). Se acepta un parpadeo: la primera petición puede salir con valores por
  defecto antes de que se aplique lo guardado. **Excepción:** si la URL trae `detalle`, **no se
  restaura nada**: un link con el panel abierto debe verse como se compartió (con una preferencia
  de "ingresos" la categoría de un link de gastos no aparecería y el panel no abriría, sin aviso).
  El efecto de restauración lleva un guard (`useRef`) para aplicarse **una sola vez**, también bajo
  React Strict Mode en desarrollo, donde los efectos corren dos veces.
- **D43-4 (Q3)** — La preferencia se **actualiza en cada cambio de ajuste desde la UI** (no en un
  efecto que observe la URL), de modo que elegir de nuevo el valor por defecto también queda
  guardado (historia 7) y que el efecto de restauración inicial no pueda pisar la preferencia con
  los valores por defecto del primer render. Los cuatro puntos de cambio: tipo y modo de la dona,
  referencia de la dona y serie del flujo.
- **D43-5 (lógica pura)** — Toda la decisión "qué escribir en la URL" vive en un módulo puro de
  `lib/` (sin React ni `window`): lectura segura y validada de lo guardado, mezcla
  `URL actual + preferencia → { clave: valor } a aplicar`, y mezcla `preferencia + cambio →
  preferencia nueva`. El acceso a `localStorage` se inyecta (o se aísla en dos funciones delgadas)
  y siempre va en `try/catch`: sin almacenamiento disponible o con JSON corrupto, devuelve "sin
  preferencia" y Analítica se comporta como hoy.
- **D43-6** — Los validadores de whitelist de `type`/`neto`/`reference`/`series` hoy viven dentro de
  la página de Analítica; se extraen al módulo de D43-5 (o se exportan desde donde ya vive su tipo)
  para que el valor guardado pase por **la misma whitelist** que la URL (historia 10). Sin cambio de
  comportamiento de la URL. Las listas permitidas se definen en `lib/` y los componentes
  (`CategoryDonutChart`, `CashflowChart`) reutilizan sus tipos desde ahí o los importan con
  `import type`; `lib/` no depende en runtime de `components/`. *Implementado con una desviación
  (registrada tras el cierre):* los tipos `CategoryType`, `ReferenceMode` y `AnalyticsSeries` se
  quedan en los componentes; en `lib/` solo viven las listas permitidas y `normalizeChartPref`, y
  los validadores de la página castean su resultado. El objetivo (sin dependencia `lib/` →
  `components/`) se cumple.
- **D43-7 (Q4)** — El selector de categoría del modal de presupuestos usa el helper compartido de
  visibilidad (`getVisibleCategories`) con tipo `expense`, `showAll` apagado y la categoría del
  presupuesto en edición como "actual". Efectos: al crear no aparecen ocultas; al editar se
  conserva la categoría actual aunque esté oculta; la lista de tarjetas **no** filtra por
  visibilidad (los presupuestos existentes se siguen mostrando).
- **D43-8 (Q5)** — La tarjeta de presupuesto entera es un enlace al detalle de la categoría con el
  helper existente de la Fase 40 (`categoryDetailHref`), usando la categoría del presupuesto, el
  **mes visible** en `/budgets` y la **moneda del presupuesto**. Se implementa como enlace
  extendido sobre el título (el enlace cubre la tarjeta; es focusable y recibe anillo de foco), con
  los botones de editar/borrar por encima (`z-index`) para que no activen la navegación.
- **D43-9 (Q5)** — Si la categoría del presupuesto ya no existe en la lista ("Categoría eliminada"),
  la tarjeta **no** es enlace.
- **D43-10 (Q5)** — Los botones de editar/borrar, hoy `opacity-0` hasta `hover`, quedan siempre
  visibles en dispositivos sin hover (`@media (hover: none)`) y también al recibir foco de teclado
  (`focus-within`). *Revisado tras el `/code-review`:* el `/analyze-spec` había propuesto seguir el
  patrón por ancho de pantalla de `categories/page.tsx` (`sm:opacity-0`), pero en tablets de 640 px
  o más sin hover (iPad) los botones quedaban ocultos y, con la tarjeta entera clicable, sin forma
  de editar o borrar; por eso aquí se usa `hover: none`. Sin cambio en escritorio con mouse.
- **D43-11 (Q6)** — **La dona no se modifica.** No se agrega aviso ni porción "Sin gastar", y no se
  cambia el tipo de gráfico. El comportamiento queda documentado en esta spec y con una línea en la
  sección de `CategoryDonutChart` de `frontend/docs/COMPONENTS_GUIDE.md`: la referencia "Mi ingreso
  total" solo cambia el denominador del porcentaje, el anillo siempre se reparte por proporción
  entre las categorías visibles y los porcentajes pueden superar 100 %.
- **D43-12 (Q7)** — Fase 43, solo frontend. Documentación de cierre: `docs/CHANGELOG.md`,
  `docs/ROADMAP.md` (tachar el pendiente abierto y renumerar págate primero → 44 y cierre de mes →
  45), `AGENTS.md` (la sección de "Las Fases 35 a 42…" y la mención de "Fase 43/44") y
  `docs/VISION_FINANZAS_RESPONSABLES.md` (menciones de 43/44) y
  `frontend/docs/STATE_AND_FETCHING.md` (nota: la URL sigue siendo la fuente de verdad de la vista;
  la preferencia en `localStorage` solo rellena los ajustes de los gráficos que falten al entrar,
  excepción acotada a la Fase 12 §12.1). Sin cambios en
  `backend/docs/API_REFERENCE.md` ni `frontend/docs/API_CONTRACT.md` (no cambia ningún contrato).

## Testing Decisions

- **Qué hace buena una prueba aquí**: verifica comportamiento externo de la función pura (entradas
  → salida), no que se llame a `localStorage` ni cómo se ordena internamente.
- **Seam único** (el más alto posible): el módulo puro de D43-5. Es el único código nuevo con lógica
  de decisión; la integración con la página (efecto de montaje, `router.replace`) es cableado y se
  verifica a mano. *(Confirmar con el dueño que este es el seam esperado.)*
- **Casos de la mezcla URL + preferencia**: URL vacía + preferencia completa → se aplican los cuatro
  no-default; URL con una clave presente → esa clave no se pisa y las demás sí; preferencia igual al
  default → no se escribe nada; sin preferencia → no se escribe nada; URL con `detalle` → no se escribe nada aunque haya preferencia; valores guardados fuera de
  whitelist → se descartan por clave sin afectar a las válidas; JSON corrupto / tipo inesperado →
  "sin preferencia"; almacenamiento que lanza → "sin preferencia" y la escritura no propaga el error.
- **Casos de actualización**: cambiar un ajuste conserva los otros tres; elegir el valor por defecto
  se guarda (no se borra la clave); preferencia previa corrupta + cambio → se reescribe limpia.
- **Prior art**: `frontend/lib/amountFormat.test.ts` y `frontend/lib/analyticsDetail.test.ts`
  (vitest, entorno `node`, solo funciones puras de `lib/`; sin React Testing Library, fuera de scope
  por `ROADMAP.md`). Comando: `cd frontend && pnpm test`.
- **Backend**: sin cambios, no se agregan tests; se corre la suite igualmente en `/run-tests` para
  confirmar que nada se movió.
- **Verificación manual** (`[verif]`, en el stack **dev** aislado `-p oikos-dev`, nunca producción):
  cambiar los cuatro ajustes → recargar y volver a entrar sin parámetros; abrir un link con un
  parámetro explícito; bloquear el almacenamiento (ventana privada estricta) y confirmar que Analítica
  carga; presupuesto nuevo sin categorías ocultas, y editar uno de categoría oculta; tocar tarjeta
  → detalle correcto en mes/moneda; tocar editar y borrar sin navegar; en móvil (390 px) botones
  visibles; categoría eliminada sin enlace.

## Out of Scope

- Cualquier cambio visual o de comportamiento de la dona con referencia a ingresos (Q6): sin aviso,
  sin porción "Sin gastar", sin otro gráfico.
- Guardar preferencias en el servidor (`User`) o sincronizarlas entre dispositivos.
- Recordar período, cuenta, moneda, rango personalizado o categorías ocultas desde la leyenda.
- Poder expresar "el valor por defecto" en un link: el default nunca se escribe en la URL
  (`useQueryParamState`), así que un link sin `reference`/`type`/`neto`/`series` toma la preferencia
  guardada del dispositivo (limitación conocida de D43-3, hallada en el `/code-review`).
- Aplicar la preferencia **antes** del primer render para eliminar el parpadeo inicial.
- Preferencias de otros gráficos (dashboard, detalle de cuenta/categoría).
- Ocultar/mostrar categorías (Fase 18) o la lógica de visibilidad en otras pantallas.
- Tests de componentes de React.

## Further Notes

- El flujo es el **completo** de `docs/WORKFLOW.md` (toca varias pantallas y el punto 4 exigió una
  decisión de producto). Siguiente: `/analyze-spec 43` antes de implementar.
- Hecho del código a vigilar al implementar: `useQueryParamState` nunca escribe el valor por
  defecto, así que "sin parámetro" no distingue "no elegí nada" de "elegí el default"; por eso D43-4
  actualiza la preferencia en el cambio y no al observar la URL.
- Hecho del código: la página de Analítica ya cambia `type`/`neto` con `setAccountParams` (batch) y
  `reference`/`series` con `useQueryParamState`; la restauración debe usar el batch, no dos setters
  seguidos (se pisarían).

## Orden de ejecución

1. [frontend] Módulo puro de preferencias en `lib/` (lectura segura y validada, mezcla URL +
   preferencia, actualización) con los validadores extraídos — D43-1, D43-2, D43-3, D43-4, D43-5,
   D43-6.
   Depende de: —
2. [frontend] [P] Tests vitest del módulo de 1 — D43-5, D43-6 (casos de "Testing Decisions").
   Depende de: 1
3. [frontend] Cableado en la página de Analítica: efecto de restauración al montar (batch) y guardado
   en los cuatro puntos de cambio — D43-3, D43-4.
   Depende de: 1
4. [frontend] Modal de presupuestos con `getVisibleCategories` — D43-7.
   Depende de: —  (toca `budgets/page.tsx`, igual que 5; puede correr en paralelo con 1–3, que tocan
   otros archivos)
5. [frontend] Tarjeta de presupuesto: enlace extendido, categoría eliminada sin enlace y botones
   visibles en táctil/foco — D43-8, D43-9, D43-10.
   Depende de: 4
6. [verif] `/run-tests` (pytest, ruff, eslint, prettier, `pnpm test`) y prueba manual en dev aislado
   (lista de "Testing Decisions"); `/code-review`.
   Depende de: 2, 3, 5
7. [docs] Línea de la dona en `COMPONENTS_GUIDE.md` (D43-11), nota de la excepción en
   `STATE_AND_FETCHING.md`, `CHANGELOG.md`, `ROADMAP.md` (cerrar el pendiente y renumerar 43/44 →
   44/45), `AGENTS.md`, `VISION_FINANZAS_RESPONSABLES.md`, `/analyze-spec` de cierre — D43-11,
   D43-12.
   Depende de: 6

## Decisiones resueltas con el usuario (2026-12-17)

| ID | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Dónde se guarda? | `localStorage`, por dispositivo (D43-1). |
| Q2 | ¿Qué se recuerda? | Solo `type`, `neto`, `reference` y `series` (D43-2). |
| Q3 | Precedencia URL/preferencia | URL explícita gana; lo guardado rellena lo faltante al montar; se actualiza en cada cambio; se acepta el parpadeo (D43-3, D43-4). |
| Q4 | Presupuestos: ¿qué es "activas"? | Mismo filtro que transacciones; categoría actual conservada al editar; presupuestos existentes visibles (D43-7). |
| Q5 | Tarjeta de presupuesto | Tarjeta entera clicable; categoría eliminada sin enlace; botones visibles en táctil (D43-8 a D43-10). |
| Q6 | Dona con referencia al ingreso y > 100 % | **No cambiar**: funciona como se diseñó; solo documentar (D43-11). |
| Q7 | Numeración y alcance | Fase 43, solo frontend, vitest de funciones puras; renumerar 44/45 al cerrar (D43-12). |

## Ajustes del `/analyze-spec` (2026-12-17)

Sin hallazgos CRÍTICO/ALTO. Incorporados antes de implementar: no restaurar si la URL trae `detalle`
y guard de una sola ejecución (D43-3); tipos sin dependencia `lib/` → `components/` (D43-6); botones
táctiles con el patrón existente por ancho de pantalla (D43-10); línea concreta en
`COMPONENTS_GUIDE.md` (D43-11); nota de la excepción en `STATE_AND_FETCHING.md` (D43-12); caso de
prueba de `detalle`; y se quitó el `[P]` ambiguo del paso 4.

## Cierre (2026-12-17)

`/analyze-spec 43 cierre`: sin CRÍTICO/ALTO; registrada la desviación de D43-6 y actualizado el
estado. `/code-review`: solo observaciones menores. Aceptadas sin cambio (ya decididas): parpadeo
inicial (Q3), restauración en cada montaje (D43-3) y la combinación `neto=true` + `type=income`
(sin efecto visible; ya era posible por URL). Corregido: D43-10 pasó a `@media (hover: none)` para
tablets sin hover. Documentada: la limitación de no poder expresar el default en un link.
