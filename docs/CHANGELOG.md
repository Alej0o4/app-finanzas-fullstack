# Changelog — Oikos

> Historial de fases completadas, más reciente primero (formato inspirado en
> [Keep a Changelog](https://keepachangelog.com)). Cada entrada es un resumen — el detalle
> técnico completo, las decisiones numeradas y las verificaciones de cada fase viven en
> `docs/specs/fase_NN_spec.md`.
>
> Para la visión de producto, lo que sigue abierto y el backlog, ver `docs/ROADMAP.md`.

---

## Fase 61: Analítica responde a las categorías ocultas (2026-12-30)

Backend, sin migración, y frontend. Spec `docs/specs/fase_61_spec.md`.

- **Ocultar una categoría en la dona** la quita de ingresos, gastos, balance, tasa de ahorro y flujo de caja, con sus reembolsos.
- **Un aviso** dice qué categorías no se están contando y permite mostrarlas todas. Al recargar vuelven a contar.
- **Elegir "Bruto"** ya no restaura lo oculto.

---

## Fase 60: sobres y comprometido por cuenta (2026-12-30)

Backend, sin migración, y frontend. Spec `docs/specs/fase_60_spec.md`.

- **Cuentas:** cada tarjeta, el balance total y el detalle muestran cuánto está apartado en sobres, cuánto falta por pagar este mes y
  cuánto queda libre, con las reglas del dashboard. Sin nada comprometido se ven como antes. "Saldo disponible" pasa a "Saldo en cuenta".
- **Historial del detalle:** 5 movimientos a la vista, y "Ver más" despliega hasta 20.
- **Presupuestos del detalle:** cada anillo lleva al detalle de su categoría, como en el dashboard.

---

## Fix: ajustes menores de la evaluación de QA (2026-12-30)

Sin migración. Cambia la imagen de Postgres a 16.16 (**conviene un `pg_dump` previo**). QA-057, QA-066, QA-067 y QA-068 de la [evaluación de QA](QA_2026-12-29.md).

- **Un gasto de hoy anotado ayer** cuenta desde las 00:00 en el total del mes, los presupuestos y el resumen de cuenta. Antes esperaban al mediodía.
- **Fondo de emergencia:** su cuenta ya no se puede pasar a tarjeta de crédito, ni desarchivarlo si ya lo es.
- **Tocar una notificación** abre su destino, también con la app abierta. El resumen semanal ya no abre Presupuestos. Si hay un formulario abierto, no se mueve, para no perder lo escrito.
- **Zonas con datos horarios recientes** (La Habana): el flujo de caja ya no pone un gasto en el día anterior. Bogotá no estaba afectada.

---

## Fase 59: recurrentes, reanudar y sugerencias (2026-12-30)

Backend, con migración `b6d1f8a3c294` (**`pg_dump` previo**), y frontend. Spec `docs/specs/fase_59_spec.md`. QA-065 y decisiones 3 y 12 de la [evaluación de QA](QA_2026-12-29.md).

- **Reanudar una regla** con ocurrencias vencidas dice cuántas se descartan y pide confirmación. Sin vencidas, se reanuda directo.
- **Una sugerencia aceptada** ya no vuelve al renombrar la regla, ni cuando la descripción del cargo pasa de 100 caracteres.

---

## Fix: pantallas y caché (2026-12-30)

Solo frontend. QA-058, QA-061, QA-062, QA-063, QA-064, QA-069 y QA-070 de la [evaluación de QA](QA_2026-12-29.md).

- **Botón atrás:** con un formulario o una confirmación abiertos, los cierra en vez de cambiar la página de fondo.
- **Cambiar de mes o de moneda** en el dashboard ya no muestra por un momento las cifras anteriores: se ve el hueco de carga.
- **Detalle de cuenta:** la lista incluye las transferencias y "Ver todos los movimientos (N)" coincide con la página que abre.
- **Transferencias de un CDT:** el extremo sin cuenta es el CDT, no "Cuenta eliminada".
- **Renombrar** una cuenta o categoría, o **borrar un sobre**, se ve de inmediato en las demás pantallas.
- **Nombres muy largos** ya no se salen de las tarjetas de cuentas y presupuestos, de los movimientos ni de los detalles.

---

## Fase 58: reintentos y ediciones simultáneas (2026-12-30)

Backend, con migración `a9c4e2f7b513` (**`pg_dump` previo**), y frontend. Spec `docs/specs/fase_58_spec.md`. QA-051, QA-052, QA-060 y decisiones 2, 9 y 10 de la [evaluación de QA](QA_2026-12-29.md).

- **Reintentar un guardado** ya no duplica el movimiento ni la transferencia. En "Gasto rápido", cambiar el monto y reintentar ya no da error.
- **Editar una transacción** la relee al abrirla: ya no se pisa un cambio hecho en otro dispositivo.
- **Al volver a la pestaña** se refrescan los datos vencidos. Si ese refresco falla, la pantalla y el formulario abierto se conservan.
- **Moneda:** la API rechaza un movimiento en una moneda que no es la de la cuenta. Antes la ignoraba.
- **Cuentas:** registrar un gasto mientras se borra la cuenta o se cambia su moneda ya no deja datos incoherentes.

---

## Fase 57: presupuestos y avisos (2026-12-30)

Backend, con migración `f3b8d5a1c627` (**`pg_dump` previo**), y un texto del formulario. Spec `docs/specs/fase_57_spec.md`. QA-047, QA-053, QA-054, QA-055, QA-056 y decisiones 6 y 11 de la [evaluación de QA](QA_2026-12-29.md).

- **Cambiar el límite de un recurrente** lo cambia también en los meses siguientes ya abiertos, salvo los ajustados a mano. Abrir un mes cerrado ya no crea presupuestos.
- **Cambiar su categoría, moneda o mes** ya no hace reaparecer el original.
- **Avisos:** vaciar la bandeja no los repite, y cambiar el límite permite que vuelvan a salir. Un gasto con fecha futura avisa cuando llega su día.
- **Texto:** el aviso nombra el mes si no es el actual, y con 99,6 % ya no dice 100 %. El resumen semanal menciona los gastos en otras monedas.

---

## Fase 56: cuotas y estado "pagado" de los sobres (2026-12-30)

Backend y frontend, sin migración. Spec `docs/specs/fase_56_spec.md`. QA-048 y decisiones 4, 5, 7 y 8 de la [evaluación de QA](QA_2026-12-29.md).

- **Cuota del mes:** pagar un gasto con el sobre, corregirlo o borrarlo ya no cuenta como retiro ni aporte. Retirar ahorro de meses anteriores tampoco la infla.
- **Fondo de emergencia:** el promedio de gasto excluye solo lo que cubrió el sobre, no el gasto entero. La meta puede subir.
- **"Pagado"** exige haber gastado al menos el 80 % de la meta. Tras un anticipo pequeño, el sobre sigue pendiente y el reparto de ingresos lo vuelve a proponer.
- **Sobre archivado:** al rebajar o borrar un gasto suyo se corrige lo que figura como pagado con él. El dinero queda libre en la cuenta.
- **Ningún saldo de cuenta cambia.**

---

## Fase 55: decimales y miles al teclear (2026-12-30)

Solo frontend. Spec `docs/specs/fase_55_spec.md`. Reemplaza D41-3 de la Fase 41 y corrige QA-059.

- **El punto pasa a miles con el tercer dígito:** teclear `1.500` son mil quinientos y `4.000` como tasa, cuatro mil. Antes guardaba 1,50 y 4. El campo muestra el cambio al instante.
- **`1.5` y `1.50`** siguen siendo 1,5, y la coma es siempre decimal.
- **Pegar `$50.000,00.`** guarda 50.000 y no 5.000.000: se ignoran los separadores sueltos de los extremos.
- **Corregir un decimal en medio** (`12.50` a `12.75`) no lo convierte en miles. Corregido en el PR de la Fase 56.

---

## Fix: backups y restauración (2026-12-30)

Corregido después, en los PR de las fases 55 y 56: cancelar `restore.sh` justo al empezar podía restaurar igual. Ahora lo detiene, dice cómo quedó la base (o que no pudo comprobarlo) y repara también una base sin el esquema `public`.

Solo scripts. QA-043 y QA-050 de la [evaluación de QA](QA_2026-12-29.md). Uso en [BACKUPS.md](BACKUPS.md).

- **`restore.sh` restaura de verdad.** Antes cargaba el backup encima de la base sin vaciarla: fallaba con más de 100 errores, dejaba los datos viejos y anunciaba que había terminado. Ahora valida el archivo, pide confirmación, guarda el estado actual, para el backend y restaura todo o nada.
- **Un volcado fallido** ya no deja un archivo que cuente como backup reciente: se reintenta en la próxima corrida.
- **La subida a la nube** recupera lo que quedó pendiente, aunque no toque un volcado nuevo.
- **Rotación:** si el volcado nuevo pesa menos de la mitad que el mayor guardado, no se borra ninguno viejo.
- **`backup.sh`** saca un backup al momento con la misma lógica del automático. Sirve antes de desplegar una migración.
- **Prueba:** `scripts/backup/test_backups.sh` repite todos los casos en un entorno desechable.

---

## Fix: formularios que registraban mal el dinero (2026-12-30)

Solo frontend. QA-044, QA-045, QA-046 y QA-049 de la [evaluación de QA](QA_2026-12-29.md).

- **Nueva transacción** se abre siempre vacía y con la fecha de hoy. Antes conservaba el movimiento anterior, porque el modal quedaba montado al cerrarlo.
- **Transferir:** al cambiar la moneda del origen o del destino se borran el monto que entra y la tasa. Antes, al editar, acreditaba la cifra en pesos como si fueran dólares.
- **Redimir un CDT** propone la cuenta de la que salió y avisa si eliges "Ninguna": ese dinero deja de contar en el patrimonio.
- **Detalle de cuenta:** el saldo se actualiza al crear, editar o borrar una transferencia.

---

## Fase 54: CDT y su ingreso "Rendimientos" (2026-12-29)

Backend y frontend, con migración (`e2a7c4b8d916`: una columna opcional en `cdts`). Spec `docs/specs/fase_54_spec.md`.

- **El rendimiento de un CDT** queda enlazado a él: no se borra ni cambia de monto, cuenta, tipo o fecha. La descripción y la categoría sí se editan.
- **Deshacer redención:** el CDT vuelve a estar vigente y el dinero sale de la cuenta. Antes muestra cuánto sale y en cuánto queda.
- **CDT ya redimidos:** se enlazan solos si hay un único ingreso que coincide.
- **Formulario de CDT:** avisa si la tasa tiene más de 4 decimales o el plazo pasa de 10 años.
- **Detalles:** el foco ya no se pierde al borrar un CDT y los tres botones de la tarjeta caben en una línea.
- **Limpieza:** transferencias de CDT y fechas de los payloads se arman en un solo sitio.

---

## Fase 53: sobres y presupuestos (2026-12-29)

Backend y frontend, con migración (`d1f5b9c3e847`: una columna opcional en `fund_entries`). Spec `docs/specs/fase_53_spec.md`.

- **Los presupuestos y sus avisos** ya no cuentan lo que pagaron los sobres, tampoco en meses pasados. Se muestra aparte: "+ $ 80.000 con sobres".
- **El total de la categoría, Analítica y el resumen semanal** siguen con el gasto completo.
- **Aportar o retirar** dos veces por una respuesta perdida ya no duplica el movimiento.

---

## Fase 52: recurrentes pagados a mano (2026-12-29)

Backend y frontend, con migración (`c4d8e1f7a263`: dos columnas opcionales en `transactions`). Spec `docs/specs/fase_52_spec.md`.

- **"Libre este mes"** ya no resta dos veces un recurrente que registraste a mano, si le dices a la app que es el mismo.
- **Al registrar** un movimiento parecido a un recurrente pendiente, pregunta si es ese pago. Nunca lo enlaza sola.
- **En Recurrentes**, "Ya lo pagué" o "Ya lo recibí" permite elegir el movimiento, también antes del vencimiento si vence este mes.
- **Sin mover dinero:** no cambian los saldos, el monto de la regla ni el sobre. Si la regla usa un sobre y el gasto no, lo avisa.

---

## CI y tests de componentes (2026-12-29)

- **CI:** GitHub Actions corre lint, formato, tests y build del backend y del frontend en cada PR y en `main`. No bloquea el merge.
- **Tests del frontend:** React Testing Library para componentes, empezando por `EditTransactionModal`, y tests de `lib/dates.ts` y `lib/dateRanges.ts`.

---

## Fix: movimientos al día y un solo modal de edición (2026-12-29)

Solo frontend.

- **Transacciones** mostraba datos viejos tras editar o borrar con más de una página cargada: las páginas se acumulaban en estado local y solo se volvía a pedir la última. Ahora hay una query por página y se refrescan todas.
- **Cuentas y categorías** editan con el mismo modal que Transacciones: errores por campo, "Mostrar todas las categorías" y "Pagar con sobre". Antes, cambiar ahí la cuenta de un gasto con sobre fallaba.
- **Desvincular un sobre:** cambiar la cuenta de un gasto pagado con sobre, o pasarlo a ingreso, explica las consecuencias en el formulario y pide confirmación al guardar. Volver a la cuenta original restaura el sobre.
- **Diálogos:** Escape y Tab solo actúan sobre el diálogo de arriba cuando hay uno encima de otro.
- **Código:** `invalidateAfterTransactionChange` reemplaza las listas repetidas de claves a invalidar.

---

## Fase 51: login con Google y correos deshabilitados (2026-12-28)

Backend y frontend, sin migración. Spec `docs/specs/fase_51_spec.md`.

- **Correos:** `EMAIL_FLOWS_ENABLED`, apagada por defecto, controla la verificación de email y "¿Olvidaste tu contraseña?". Apagada, se entra sin verificar, no se manda ningún correo y el login no muestra el enlace.
- **Contraseña olvidada:** el enlace para cambiarla se genera desde el servidor con un comando (`docs/agents/entorno-y-tests.md`).
- **Google:** se apaga dejando vacías sus dos variables; sin ellas ya no se descarga tampoco el SDK de Google.

---

## Fase 50: rendimiento (2026-12-27)

Backend y frontend, sin migración ni dependencias nuevas. Spec `docs/specs/fase_50_spec.md`; cifras antes/después en `docs/PERFORMANCE.md`.

- **Carga:** el dashboard aparece en 1,8 s con caché (antes 2,4) y en 3,8 s sin ella (antes 5,4) con red lenta. Abrirlo tras más de 15 min ya no pasa por un 401: la sesión se renueva antes, con una cookie nueva que solo lleva la hora de vencimiento.
- **Sin saltos:** las tarjetas, `/capture`, `/recurring` y el menú reservan su sitio mientras cargan.
- **Registrar un gasto** confirma en cuanto el servidor responde, y el aviso push de presupuesto ya no retrasa la respuesta.
- **Listas:** "Cargar más" en Transacciones solo pinta las filas nuevas.
- **Desarrollo:** la suite del backend baja de 8,3 a 2,1 min y la imagen del frontend de 66 a 42 s.

---

## Fase 49: tasa de ahorro en Analítica (2026-12-23)

Backend y frontend, sin migración; `GET /dashboard/cashflow-series` gana `savings_rate`. Spec `docs/specs/fase_49_spec.md`.

- **Balance Neto:** debajo dice "Ahorraste el 23 % de tus ingresos" para la semana, el mes, el año o el rango elegido, con la cuenta y la moneda de los filtros. Misma definición que el dashboard.

---

## Fix: el balance del mes suma todas las cuentas (2026-12-23)

Backend, sin migración ni cambio de forma en la API. El balance, los ingresos, los gastos, lo planeado y la tasa de ahorro del dashboard sumaban solo las cuentas destacadas; ahora suman todas, como el resto de la página (reemplaza la decisión Q16 de la Fase 29). Los meses pasados cambian si tuvieron movimientos en cuentas sin destacar. La estrella solo ordena la lista de `/accounts`.

---

## Fase 47: págate primero (2026-12-23)

Backend y frontend, con migración (`b7e2f4a9c318`, una columna aditiva). Spec `docs/specs/fase_47_spec.md`; las decisiones de producto las tomó el dueño y aprobó el resto con el plan.

- **Reparte este ingreso:** al guardar un ingreso, o confirmar uno recurrente, un diálogo propone cuánto apartar en los sobres de esa cuenta. Montos editables y "Ahora no".
- **Prioridad:** fondo de emergencia, sobres con fecha (la más cercana primero) y sobres sin fecha.
- **Aporte mensual:** campo opcional en los sobres sin fecha objetivo, para que también tengan cuota.
- **Tasa de ahorro:** "Ahorraste el 23 % de tus ingresos" bajo el balance del mes.

---

## Fase 46: libre este mes, filtros de transacciones y moneda del dashboard (2026-12-23)

Backend y frontend, con migración (`a9d4c7e2b516`, dos columnas aditivas). Spec `docs/specs/fase_46_spec.md`; decisiones revisadas y aprobadas por el dueño.

- **Libre este mes:** la tarjeta del dashboard descuenta del disponible real los gastos recurrentes que faltan hasta fin de mes. Sin pendientes queda como antes.
- **Recurrente pagado con un sobre:** campo opcional en la regla. Resta solo lo que le falte al sobre y, al confirmar, enlaza el gasto.
- **Transacciones:** varias categorías a la vez y una pastilla de tipo (ingresos o gastos). Una lista vacía con filtros ya no dice que no hay movimientos.
- **Moneda:** el dashboard muestra solo la principal; "Mostrar otras monedas en el dashboard" en Ajustes las devuelve. "Últimos movimientos" y "Por revisar" conservan todas.
- **Renumeración:** "págate primero" pasa a la Fase 47 y el cierre de mes a la 48.

---

## Fase 45: dashboard más limpio (2026-12-22)

Frontend y dos campos aditivos en la API, sin migración. Spec `docs/specs/fase_45_spec.md`; D45-1, D45-2, D45-4 y D45-5 las decidió el dueño sobre tres maquetas y el resto las propuso el agente (a revisar por el dueño).

- **Disposición:** dos columnas. Franja "Por revisar" (`ReviewStrip`, reemplaza dos tarjetas de aviso), balance + disponible real, presupuestos | categorías y últimos movimientos.
- **Resúmenes:** presupuestos en barras, los 4 más cerca del límite primero; 5 categorías; "Ver N más" despliega el resto en el mismo sitio.
- **Backend:** `budgets-progress` trae `remaining` ("quedan $ X" o "$ X por encima") y `category-distribution`, `rest_total` (suma de "otras categorías").
- **Patrimonio total:** pasa del dashboard a `/accounts`.
- **Renumeración:** "págate primero" pasa a la Fase 46 y el cierre de mes a la 47.

---

## Fase 44: el resumen semanal llega aunque el equipo esté apagado el lunes (2026-12-22)

Backend y frontend, con migración (`f3b6d9a2c581`) y sin cambios de contratos de API. Spec `docs/specs/fase_44_spec.md`; D44-1 la decidió el dueño y D44-2 a D44-9 las propuso el agente (a revisar por el dueño).

- **Causa (deducida del código, no verificada en producción):** el cron vivía en memoria y solo disparaba el lunes a las 07:00; con el portátil apagado o suspendido a esa hora, el aviso se perdía sin reintento.
- **Backend:** el job corre al arrancar y cada hora, y manda el resumen de la semana cerrada a quien le falte, desde el lunes 07:00 en la zona del usuario. `users.last_weekly_summary_period` evita repetirlo aunque se borre el aviso; la migración la rellena con lo ya recibido.
- **Frontend:** `PushSubscriptionSync` vuelve a registrar la suscripción push en cada carga; antes, una suscripción caducada no se renovaba nunca y el botón "Activar" no volvía a aparecer.
- **Renumeración:** "págate primero" pasa a la Fase 45 y el cierre de mes a la 46.
- **Pendiente:** confirmar en producción que llega el aviso y el push (lista en "Verificación en producción" de la spec).

---

## Fase 43: ajustes de uso diario — dona, flujo de caja y presupuestos (2026-12-17)

Solo frontend, sin migración ni cambios de API. Spec `docs/specs/fase_43_spec.md`; decisiones D43-1 a D43-12 del `/grilling` del dueño.

- **Preferencias de los gráficos:** `lib/chartPrefs.ts` (puro, con tests de vitest) guarda en `localStorage` `type`, `neto`, `reference` y `series`; la URL explícita gana, lo guardado rellena lo que falte al montar Analítica (una sola vez, no si la URL trae `detalle`) y cada cambio desde la UI actualiza la preferencia. Sin almacenamiento o con datos corruptos Analítica se comporta como antes.
- **Presupuestos:** el selector del modal omite categorías ocultas (conserva la actual al editar) y la tarjeta entera lleva a `/categories/[id]` con el mes visible y la moneda del presupuesto; editar/borrar siguen aparte y siempre visibles en dispositivos sin hover (`@media (hover: none)`).
- **Dona con referencia "ingreso total" y > 100 %:** revisada, **no es un bug** y no se cambia (el anillo se reparte por proporción; la referencia solo cambia el porcentaje).
- **Renumeración:** "págate primero" pasa a la Fase 44 y el cierre de mes a la 45.
- **Revisión de código:** solo observaciones menores; se corrigió la visibilidad de editar/borrar en tablets sin hover y se documentó que un link no puede expresar "el valor por defecto" (la preferencia guardada lo rellena).
- **Pendiente:** recorrido manual en el stack dev aislado (lista en "Testing Decisions" de la spec).

---

## Fase 42: panel de detalle de Analítica (2026-12-05)

Frontend y un endpoint nuevo de backend, sin migración ni cambio de modelos. Spec `docs/specs/fase_42_spec.md`; decisiones D-B1 a D-B15 del `/grilling` del dueño y D42-1 a D42-6 propuestas por el agente (a revisar por el dueño). Tocar una rebanada de la dona o una barra del flujo de caja abre un panel de detalle sobre la misma pantalla (drawer ≥768 px, bottom sheet en móvil) en vez de navegar a otra página: encabezado, tres cifras y los movimientos con los mismos filtros del gráfico. El estado vive en `?detalle=cat:<id>|bucket:<día|mes>`.

- **Backend:** `GET /dashboard/category-monthly-average` (promedio de hasta 6 meses completos anteriores, redondeado a 2 decimales half-up, `Decimal`, calculado en el backend) y el campo aditivo `net` en cada bucket de `cashflow-series`.
- **Frontend:** `DetailPanel` genérico (reutilizable para el dashboard), `AnalyticsDetailPanel`, callbacks `onCategorySelect`/`onBucketSelect` en los gráficos en lugar de `categoryHref`/`bucketHref`. `categories/[id]` no cambia.
- **Desviaciones registradas:** historial con `history.pushState` nativo y un marcador por montaje para decidir entre `back()` y `replace`; el drawer empuja el contenido (`md:pr-[25rem]`); cambiar `type` o `neto` también cierra el panel; la barra de presupuesto se oculta con filtro de cuenta.
- **Revisión de código:** el `/code-review` encontró un cierre con `back()` que podía sacar al usuario de Analítica tras una recarga (corregido).
- **Pendiente:** recorrido manual en navegador (layout, foco, Esc, «atrás» tras varios cambios de categoría, recarga con `?detalle=`, móvil).

---

## Fase 41: `AmountInput`, montos legibles al escribir (2026-12-05)

Solo frontend, sin backend ni contratos. Spec `docs/specs/fase_41_spec.md`; decisiones D-A1 a D-A6 del `/grilling` del
dueño y D41-8 (vitest) / numeración 41-42 confirmadas por él. Los 19 campos de dinero (transacciones, sobres, CDT,
recurrentes, transferencias —incluida la tasa de cambio—, presupuestos, cuentas, ingreso mensual) usan un único
`components/ui/AmountInput.tsx`: miles es-CO mientras se escribe (`15.000.000`), coma o punto como decimal, prefijo de
moneda y valor limpio hacia el formulario (`validateAmountText` no cambió). La lógica es pura (`lib/amountFormat.ts`).
- **Vitest** entra solo para funciones puras de `lib/` (`pnpm test`, 22 tests); no hay tests de componentes.
- **Desviaciones registradas:** se quitó el `max` HTML de «Retirar» de un sobre (la validación ya comparaba contra el
  saldo); `AmountInput` ganó `maxDecimals` (la tasa de transferencia usa 6); la numeración corrió «Págate primero»
  a la 43 y el «Cierre de mes» a la 44 (la 42 es el panel de detalle de Analítica).
- El `/code-review` encontró y se corrigió el pegado/tecleo sobre una selección.
- **Pendiente:** recorrido manual en navegador (cursor, teclado móvil, foco al error, prefijo) — paso 9 de la spec.

---

## Dona de Analítica: clic al detalle y configuración visible (2026-11-28)

Fase corta, **solo frontend**: sin spec, sin `/grilling`, sin backend, esquema ni contrato de API. La decisión de
alcance (fase corta, no completa) y la de navegación las tomó el dueño en la conversación del 2026-11-28. Rama
`worktree-dona-clic-detalle`, PR #31 (`9e0a716`…`095ba07`, documentación de cierre y correcciones del `/code-review`).

**Dona (`CategoryDonutChart`)**
- Prop nueva `categoryHref?(categoryId)`. Tocar una porción navega; el chevron `›` de cada fila de la leyenda hace lo
  mismo, y el resto de la fila **sigue ocultando/mostrando** la categoría (comportamiento previo intacto).
- Destino según el período (lo arma `analytics/page.tsx`): en **mes** → `/categories/[id]?month=&currency=`
  (`categoryDetailHref`; el detalle solo entiende meses); en semana, año o personalizado → `/transactions` con el mismo
  rango, la categoría y la cuenta, para que el período visto coincida con el de la dona.
- Una línea bajo el título muestra la configuración activa ("Gastos · Bruto · % del subtotal", `data-testid="donut-config"`)
  sin abrir el popover de controles.
- Al pasar el mouse la porción crece 8 px con un tween de 160 ms (`HoverSector`, `shape` de Recharts) y las demás se
  atenúan a 0.45. Se quitó el anillo de foco que Recharts dibujaba al hacer clic.

**Flujo de caja (`CashflowChart`)**
- Prop nueva `bucketHref?(dateLabel)`. Clic en cualquier parte de la columna de un día → `/transactions` con
  `start=end=ese día` y la cuenta elegida; en el período año cada columna es un mes y lleva al mes completo.
- Mismo hover animado (`HoverBar`, ensancha 3 px por lado, tween 160 ms, las demás columnas a 0.45).
- Una barra con valor 0 **no crece ni se dibuja** (si no, aparecía una barra que en el detalle no tenía movimientos).
- Se quitó la sombra gris de fondo del Tooltip (`cursor={false}`): la animación basta.

**Limitaciones conocidas**
- `/transactions` no tiene filtro por tipo, así que el clic en un día muestra ingresos **y** gastos de ese día
  (anotado en `docs/ROADMAP.md`).
- Con `currency` distinta a la preferida y "Todas las cuentas", `/transactions` no filtra por moneda (no tiene ese
  parámetro); los totales de la dona/flujo son de una sola moneda, la lista puede mezclar (anotado en
  `docs/ROADMAP.md`).
- En período mes, si se hace clic en la dona antes de que la moneda efectiva esté resuelta, el destino cae a
  `/transactions` en vez del detalle de la categoría.
- El chevron de la leyenda es lo único enfocable con Tab; ocultar/mostrar una categoría sigue siendo solo con mouse
  (el `onClick` de la fila ya era así antes de este cambio).

**Correcciones tras `/code-review` (2026-11-28)**
- En un rango personalizado de más de 60 días las columnas son meses; `bucketHref` abría el mes calendario completo
  aunque el rango cubriera solo una parte (p. ej. 20-ene…15-abr, columna de enero → abría 1…31-ene). Ahora recorta
  `start`/`end` al rango visto, así la lista coincide con el total de la columna.
- Un clic en una columna sin datos en las series visibles ya no navega (antes abría una lista vacía).
- La regla de foco pasó de `[&_*]:outline-none` (todos los descendientes) a solo `.recharts-surface` y
  `.recharts-wrapper`, para no quitar el indicador de foco de otros controles.
- El tween está duplicado en `HoverSector` y `HoverBar` (anotado en `docs/TODO.md`).

**Verificación:** `tsc --noEmit`, ESLint y Prettier limpios; probado a mano en Chromium contra el stack de dev (seed
`test@test.com`): hover, clic en porción/chevron/columna en mes, semana y año, barras en 0 y radio animado medido
cuadro a cuadro. **Sin probar:** rango personalizado, modo Neto, selector USD, filtro de cuenta en los enlaces, series
"solo ingresos"/"solo gastos". No hay tests automatizados del frontend para estos componentes.

## PWA abre en el dashboard (2026-11-15)

Ajuste sin fase ni spec. `frontend/public/manifest.json`: `start_url` pasó de `/capture` a `/`. Abrir la PWA
instalada con sesión activa caía siempre en la pantalla de captura rápida (no en el wizard de onboarding, que solo
vive en `/capture?onboarding=1`) aunque el usuario ya tuviera historial. `/capture` se mantiene (destino post-login
sin historial, enlace desde el dashboard). Nota de actualización en `docs/specs/fase_13_spec.md` §13.1. Una PWA ya
instalada puede tardar en recoger el manifest nuevo; si no, desinstalar y reinstalar.

---

## Fase 40 — Dashboard navegable y detalle de categoría con presupuesto (2026-10-24)

Spec: `docs/specs/fase_40_spec.md` (D1–D19; Q1–Q16 del `/grilling` y D13–D19 confirmadas por el dueño). Las tarjetas
de "Ejecución de Presupuestos" y las filas de "Gastos por Categoría" del dashboard son enlaces a
`/categories/[id]?month=YYYY-MM&currency=XXX`. El detalle pasa a ser una vista por mes y moneda: bloque de presupuesto
(`BudgetRing`, "Excedido por X"), "Total del mes" (de `category-distribution`), lista paginada con "Cargar más", chip
de moneda y enlace "Ver en Movimientos". Backend aditivo, sin migración: `category_id` en `BudgetProgress` y filtros
`currency`/`type` en `GET /transactions/`. El selector de mes y el validador de `?month=` se extrajeron a
`useMonthParam`/`MonthNavigator`. Numeración: "págate primero" pasa a la 41 y el cierre de mes a la 42.
**Desviación:** "Restante"/"Excedido por X" se muestran como la resta de dos cifras del backend (`amount_limit −
spent`) en el cliente, solo para mostrar; la condición de exceso sí viene de `percentage`.

---

## Fase 39 — Transferencias entre cuentas y CDT vinculado (2026-10-24)

Spec: `docs/specs/fase_39_spec.md` (decisiones D1–D17 **tomadas por el dueño en un `/grilling`**; desviaciones de
la implementación en la sección final de la spec). Cierra **QA-030** y la deuda "redención con retorno a una cuenta"
de la Fase 38. Tabla `transfers` (origen, destino, montos, tasa): mover dinero propio **no es flujo** (no es gasto
ni ingreso, no entra a KPI, dona ni presupuestos). `ledger.py` y `reconciliar_cuenta` ahora incluyen las
transferencias en el saldo. `GET /movements` mezcla transacciones y transferencias (UNION) en una sola lista
paginada. Si las monedas difieren, el servidor deriva la tasa a partir de los dos montos (6 decimales, string).
**CDT vinculado (opcional):** `Cdt.source_account_id`/`destination_account_id`; crear con cuenta de origen genera la
transferencia de constitución, redimir con cuenta de destino genera la de redención y un ingreso "Rendimientos"
(categoría base nueva) por la diferencia; borrar un CDT vinculado revierte. Un CDT sin cuenta sigue siendo el
módulo aislado de la Fase 38. Guardas: no se puede borrar/archivar/cambiar de moneda una cuenta con transferencias;
`warnings` `BELOW_COMMITTED` si una cuenta de origen queda por debajo de lo comprometido en sobres (no bloquea).
Script de datos `scripts/fase39_corregir_bancolombia.py` (idempotente, una transacción): suma 25.620.000 COP al saldo
inicial de Bancolombia y crea las dos constituciones de los CDT reales (22.000.000 el 2026-09-22 y 10.000.000 el
2026-10-17). Migración `c2f8a5d1e764` (tabla `transfers`, columnas de vínculo en `cdts`, categoría Rendimientos).
Frontend: modal Transferir, lista mixta de movimientos con filtro, selectores de cuenta en `/cdts`.
**Despliegue:** `pg_dump` previo; la migración corre sola en el `CMD` de Docker; reconstruir la imagen; correr el
script **a mano** solo después de verificar los 25.620.000 contra el extracto del banco; reclasificar los dólares
desde la UI. **Desviaciones** (detalle en la spec): `/transfers` no acepta `cdt_id` (las de CDT nacen solo desde
`/cdts`, `PUT`/`DELETE` → `409`); dos índices únicos parciales; `BELOW_COMMITTED` solo en POST/PUT; ingreso
Rendimientos creado directo en el servicio CDT. QA en navegador T10 (8/8) y `/code-review` con hallazgos corregidos.

---

## Fase 38 — CDT (2026-10-18)

Spec: `docs/specs/fase_38_spec.md` (decisiones D1–D16 **tomadas por el agente, sin `/grilling`, pendientes de
revisión del dueño**). Módulo propio y aislado: tabla `cdts` (capital, tasa E.A., apertura, vencimiento, estado)
con interés causado calculado por el backend (E.A. compuesto, base 365, `Decimal`, bruto), valor al vencimiento,
días restantes y alerta `due_soon` (≤ 15 días) / `matured`. **No toca** `Account.balance`, `Transaction` ni
`ledger.py`: redimir solo cambia de estado y guarda fecha y monto final (el retorno a una cuenta espera a las
transferencias, QA-030). Suma al **patrimonio total** (`cdt_total` y `net_worth` en `GET /dashboard/summary`) y
**no** al disponible real ni al fondo de emergencia. Aviso de vencimiento solo en la UI (sin job ni push).
Migración `b4e7a2d9c613` (tabla nueva). Frontend: página `/cdts`, línea "Patrimonio total" y tarjeta "CDT por
vencer" en el dashboard. 875 tests en Postgres 16 (incl. concurrencia de `redeem`), `/code-review` high (hallazgos
reales corregidos), verificado en navegador (390 px/escritorio). **Despliegue:** `pg_dump` previo; la migración
corre sola en el `CMD` de Docker; reconstruir la imagen (solo código).

---

## Fase 37 — Recurrentes y calendario de cargos anuales (2026-10-18)

Spec: `docs/specs/fase_37_spec.md` (decisiones D1–D20 **tomadas por el agente, sin `/grilling`, pendientes de
revisión del dueño**). Una **regla recurrente** (`recurring_rules`: semanal/mensual/anual, cuenta, categoría,
monto) **propone** una transacción cada vez que vence una ocurrencia y el dueño la **confirma** (monto editable)
o la **salta**; nada se registra solo. Las pendientes se calculan al consultar a partir de `next_date` (sin job
nuevo, nada se pierde si el servidor estuvo apagado). `GET /recurring/calendar` proyecta 12 meses con totales por
moneda y costo mensualizado (`monthly_commitment`, informativo); `GET /recurring/suggestions` detecta cargos
anuales en el historial. Confirmar crea una transacción normal (`ledger.registrar_impacto` + alertas de
presupuesto); no cambia ninguna cifra existente ni `Transaction`. Migración `a9c3d6e1f845` (tabla nueva).
Frontend: página `/recurring` (Por confirmar, Reglas, Calendario, Sugerencias) y tarjeta en el dashboard.
783 tests en Postgres 16 (incl. concurrencia de `confirm`), `/code-review` high (hallazgos reales
corregidos), verificado en navegador (390 px/escritorio). **Despliegue:** `pg_dump` previo; la migración corre
sola en el `CMD` de Docker; reconstruir la imagen (solo código).

---

## Fase 36 — Gasto contra sobre (2026-10-17)

Spec: `docs/specs/fase_36_spec.md` (decisiones D1–D17 del `/grilling` del dueño). Un **gasto** se paga con un
sobre mandando `fund_id` en `POST`/`PUT /transactions`: el servidor aplica `min(gasto, saldo)` al sobre
(`withdrawal` enlazado por `fund_entries.transaction_id`; reajustes y devoluciones son `adjustment`), el gasto
**sigue siendo gasto real** en flujo, presupuestos y Analítica, y se muestra aparte como **planeado**
(`planned_expense` en `GET /dashboard/summary` y `/cashflow-series`). Editar reajusta, borrar devuelve (una sola
vez), cambiar de sobre devuelve y aplica en la misma transacción SQL; un sobre en 0 queda `active` como
"Pagado"; borrar un sobre con gastos enlazados se permite (avisa N y total); el fondo de emergencia excluye lo
pagado con sobre. Migración `e8a1c4d7b290` (solo un índice). Orden de locks transacción → sobre → cuentas.
Frontend: selector "Pagar con sobre" (crear, editar y captura rápida), aviso de lo aplicado, insignia
"Planeado", "Gastos de este sobre" y "de los cuales planeado" en dashboard/Analítica. Tests de API y de
concurrencia (D17 a–d) en Postgres 16; verificado en navegador (390 px/escritorio). **Despliegue:** `pg_dump`
previo; la migración corre sola en el `CMD` de Docker.

---

## Fase 35 (ajustes post-uso) — borrar sobres, cuota cumplida, gasto anual con fecha (2026-10-17)

Spec: `docs/specs/fase_35_spec.md`, "Ajustes post-uso" (A1–A4). **A1:** `DELETE /funds/{id}` (`204`) borra el
sobre y su libro en cualquier estado/saldo (`FOR UPDATE`, sin migración); el saldo vuelve al disponible;
"Eliminar" con confirmación en tarjeta y detalle. **A2:** `next_month_contribution` y el mensaje "Cuota de
{mes} cumplida ✓ — el mes que viene te sugerimos ~{monto}". **A3:** "Disponible real" desglosa saldo y
apartado por cada moneda. **A4:** `annual_expense` exige `target_date` (`422`; sin CHECK ni migración). 602
tests en Postgres 16, verificado en navegador (390 px/escritorio, oscuro/claro) y `/code-review` high
(hallazgos reales corregidos, el resto descartado por escrito en la spec).

---

## Fase 35 — Sobres virtuales + disponible real (2026-10-17)

Spec: `docs/specs/fase_35_spec.md`. Primera fase del enfoque "finanzas responsables"
(`docs/VISION_FINANZAS_RESPONSABLES.md`): la tercera capa, **compromiso**, junto a stock y flujo.

**Backend:** tablas nuevas `funds` y `fund_entries` (libro append-only; migración aditiva
`d5f2a8c1e703` con CHECK de meta XOR, signo y kind). `app/services/funds.py` calcula todo en el
servidor: aporte requerido (`restante / meses`, hacia arriba al centavo), ritmo lineal
(`completed`/`on_track`/`behind`), meta del fondo de emergencia en meses de gasto promedio (3 meses
completos), runway y "sobre sin respaldo". Router `/api/v1/funds` (crear, editar, aportar, retirar,
archivar) con row-lock en aportar/retirar. `GET /dashboard/summary` suma `accounts_total`,
`committed` y `free_to_spend` (disponible real, por moneda, puede ser negativo sin bloquear nada).
No toca `Transaction`, `Account.balance` ni `ledger.py`; aportar no crea transacción. 575 tests en
Postgres 16 (incluida concurrencia real: 8 retiros paralelos). Verificada en navegador (escritorio y
390 px, oscuro/claro) y con dos pasadas de `/code-review`, cuyos hallazgos reales se corrigieron
(guards de moneda/archivado, lock de cuenta, key de caché del detalle); ver los desvíos en la spec.

**Frontend:** `/funds` (lista) y `/funds/[id]` (detalle y movimientos), modales de
crear/editar/aportar (monto sugerido pre-llenado)/retirar, archivar con confirmación, ítem "Sobres" en
el Sidebar y tarjeta secundaria "Disponible real" en el dashboard (el flujo sigue siendo la cifra
principal).

**Decisiones del agente a revisar por el dueño** (la fase se hizo sin sesión de `/grilling`; ver la
spec, "Decisiones tomadas por el agente"): D1 el disponible usa todas las cuentas, no solo las
destacadas; D4 archivar exige saldo 0 y no se puede borrar una cuenta con sobres activos; D8
`status` es solo `active`/`archived` (el "cumplido" es derivado); D7 sin idempotencia por header.
**Operativa (dueño), antes de desplegar:** `pg_dump`; la migración corre sola en el `CMD` de Docker.

---

## Fase 34 — Zona horaria por usuario (2026-10-04)

Spec: `docs/specs/fase_34_spec.md`. Cierra QA-032 y la deuda de mes/semana en UTC de las Fases 29–31.

**Backend:** `User.timezone` (migración `a34c0de1b7f2`, default `America/Bogota`), validada en
`core/timezones.py`, detectada en el registro (email y Google) y editable en `PATCH
/users/me/preferences`. `core/periods.py` pasó a ser el módulo único de límites con zona (aware en
UTC, superior exclusivo): dashboard, cuentas, presupuestos, alertas, Analítica, `/transactions` y
resumen semanal lo usan (se eliminó `SUMMARY_TIMEZONE`). `start_date`/`end_date` aceptan solo-día o
datetime; `date` solo-día de hoy conserva la hora real y el de otro día queda a las 12:00 locales.
Migración de datos `c7d3e9a4b1f6`: fechas históricas `00:00Z` → `17:00Z`, con `downgrade` simétrico y
`scripts/fase34_reporte_x1.py` para el reporte antes/después. `tzdata` en `requirements.txt` (alias
IANA de Chrome; hallado en la verificación, commit `bcf48c5`). 484 tests en Postgres 16.

**Frontend:** `useTimezone`, `lib/dates.ts` con `Intl` y rangos de días `YYYY-MM-DD` (nunca instantes
UTC); modales, registro, Ajustes (selector de zona que invalida todo lo que depende de fechas) y
formateo en la zona del usuario. Verificado con Playwright en dev (Tokyo y Bogotá).

**Operativa (dueño), antes de desplegar:** `pg_dump`; correr `scripts/fase34_reporte_x1.py
--confirmo-copia` sobre una copia real y revisar el reporte (algunas filas cruzan de mes);
reconstruir la imagen de producción (`tzdata`); probar a mano el borde de las 19:00 Bogotá y las
notificaciones en otra zona. **Desvíos de la spec:** `resolver_rango` recibe `str`; el `400` de
inicio>fin solo existe en `/transactions`; los commits del frontend no son estrictamente atómicos.

---

## Fase 33 — Corrección de la tercera pasada de QA (2026-10-04)

Fix de QA-034 a QA-042. Spec: `docs/specs/fase_33_spec.md`. Sin migración ni cambio de contrato de API.

**Backend:** el resumen semanal del lunes ahora es de la semana que cerró (`ahora − 7 días`, QA-037),
con límites aware en `America/Bogota` (QA-038; una referencia naive lanza `ValueError`) y texto en
"la semana pasada". Tests del job de punta a punta (`freeze_time`), bordes de domingo e idempotencia.
428 tests en verde, ruff limpio.

**Frontend:** `QueryErrorState` con "Reintentar" en todas las pantallas que fallaban en silencio
(QA-040); contador de diálogos que oculta el banner de instalación (QA-034); hoja fija de
notificaciones en móvil (QA-036); confirm de borrado accesible con hook de foco compartido
(QA-039); validación y preselección de cuenta en `TransactionModal` (QA-035); tuteo, fechas con
solo la primera letra en mayúscula y email sin `capitalize` (QA-041/042). eslint, prettier y tsc
limpios; verificado con Playwright contra el stack dev (1280×800 y 390 px).

**Operativa (dueño):** antes del próximo lunes 07:00 Bogotá, tras desplegar, correr en prod
`SELECT id, user_id, period_key, created_at, left(body, 60) AS body FROM notifications WHERE type = 'weekly_summary' ORDER BY created_at;`
y luego `DELETE FROM notifications WHERE type = 'weekly_summary';` (los avisos viejos describen la
semana equivocada y el de `2026-W40` bloquearía el primer resumen correcto). Probado en dev (T5).

---

## Flujo corto — Apagar la recurrencia de un presupuesto (2026-10-03)

Desmarcar "Repetir cada mes" ahora significa "de aquí en adelante no repitas". La serie es
categoría + moneda; la plantilla es la fila activa más reciente de un período anterior y solo se
clona si es recurrente. `PUT /budgets/{id}` (True → False) deja en no recurrentes las filas
posteriores de la serie, sin tocar montos ni lápidas. Copy nuevo en el modal. Spec:
`docs/specs/corto_recurrencia_presupuestos_spec.md`. Sin migración ni cambio de contrato.

---

## Flujo corto — Segunda pasada de QA (2026-10-03)

Fix de los 9 ítems de la segunda pasada de QA (QA-023 a QA-031), todos corregibles sin decisión de producto. Un solo flujo corto (fix → test → `/run-tests` → revisión → PR), 406 tests en verde, lint limpio.

**Backend (9 ítems):**
- **QA-023:** Validación `Query(ge/le)` en `GET /budgets/` (`month` 1–12, `year` 2020–2100); guarda en `ensure_recurring_budgets_for_period`; `BudgetResponse` desacoplado de `BudgetBase` (sin `ge/le` en `month`/`year`, sin patrón de moneda) para evitar 500 eterno por filas heredadas; SQL de limpieza de basura provisto.
- **QA-024:** Lápida del soft-delete — `select()` Core en `budget_recurrence.py` para que la fila borrada bloquee su período; borrar = saltea ese mes, la recurrencia sigue. Copy del confirm actualizado.
- **QA-025:** Paginación `Query(ge/le)` en `transactions` (`le=1000`), `accounts` (`le=200`), `notifications` (`le=1000`). Patrón `^[A-Z]{3}$` en schemas de request (`AccountBase`, `TransactionBase`, `BudgetBase`, `PreferencesUpdate`); response models redeclarados sin patrón (tolerancia a filas heredadas). Minúsculas → 422 (no se normalizan).
- **QA-026:** `PUT /transactions` usa `model_fields_set`: ausente conserva, `null` explícito limpia (aplicado a `description` y `payment_method`; `date` queda `is not None`).
- **QA-027:** `PUT /categories` bloquea cambio de `type` si hay transacciones/presupuestos → `ConflictError` 409.
- **QA-028:** Validador `strip` + no-vacío en `CategoryBase.name` y `AccountBase.name` (compartido en `schemas/common.py`). Unicidad por usuario y `type` entre activas, comparando normalizado (NFKD→ascii→strip→lower). Pre-chequeo en API, sin restricción en DB.
- **QA-031:** Eliminada query redundante de `cuenta_vieja` en `PUT /transactions`; se pasa `transaccion_db.account_id` (mismo efecto).

**Frontend (2 ítems):**
- **QA-023:** Estado de error visible en `/budgets` (mensaje + "Reintentar") en vez de `EmptyState` engañoso. Mismo criterio que `TransactionList` (Fase 31 F6).
- **QA-024:** Copy del confirm de borrado: "Si es recurrente, se borra el de este mes. Si venía de meses anteriores, el siguiente se vuelve a generar desde ahí."

**Tests añadidos:** `test_budgets.py` (7 nuevos), `test_budget_recurrence.py` (3 nuevos), `test_transactions.py` (5 nuevos), `test_accounts.py` (4 nuevos), `test_categories.py` (clase nueva con 7 tests), `test_notifications.py` (1 nuevo), `test_preferences.py` (1 nuevo).

---

## Fase 32 — Suite de tests sobre Postgres por defecto (2026-10-02)

Fase de infraestructura de test (`docs/specs/fase_32_spec.md`, decisiones del `/grilling` Q1–Q10): la suite del backend pasa a correr contra el motor de producción. `cd backend && pytest` levanta y destruye un `postgres:16-alpine` desechable por sesión con `testcontainers` — **requiere Docker**; sin él la suite **aborta con exit code 2** y un mensaje con las tres salidas, nunca cae a SQLite en silencio ni se saltea entera. Sin cambios de contrato de API.

**Tests:** SQLite sobrevive como opt-in explícito (`TEST_DATABASE_URL=sqlite://`, sin Docker) y una `TEST_DATABASE_URL` definida tiene precedencia sobre testcontainers; la guarda de QA-001 sigue abortando si el nombre de la base no contiene `test`. El marker `postgres` pasó a ser de aislamiento: `concurrencia` (10 tests que necesitan sesiones reales por request, autoskip en el opt-in SQLite con ese motivo), con fixtures `pg_*` → `real_*` y `tests/test_concurrency_pg.py` → `tests/test_concurrency.py`. `TestUpdatedAt` —el único test que fallaba en Postgres, inventariado en la Fase 31— pasó al seam de sesión real y ahora pasa; `test_seed.py` quedó aislado en un esquema propio. Nuevo `tests/test_migrations.py`: `alembic check` contra una base propia migrada a `head`, en los dos motores, así que editar `models.py` sin migración falla en la suite y no en el `CMD` de Docker. Suite: **351 pasan / 0 skip** en el default de Postgres, **341 pasan / 10 skip** en el opt-in de SQLite. El motor nuevo no destapó bugs nuevos (Q5).

**Desviaciones registradas:** la User Story 11 (saber con qué motor corrió la suite) enunció el qué pero no dejó decisión implementable — salió como hook `pytest_report_header` en `conftest.py`, aislado en su propio commit para poder revertirlo. El motivo que la spec daba para el `AUTOCOMMIT` de `admin_engine` era incorrecto (`ALTER DATABASE … SET timezone` sí funciona dentro de una transacción; verificado contra `postgres:16-alpine`): se dejó igual porque simplifica los call sites, y el docstring dice lo que realmente aporta, que es `NullPool`. La guardia de drift no pudo reusar `admin_engine` (fixture de función contra un test de sesión, `ScopeMismatch`) y tiene su propio `_motor_de_administracion()`, con una nota de que dos motores de administración son la señal de que toca unificarlos.

---

## Fase 31 — Corrección de los hallazgos de la QA 2026-09-26 (2026-09-27)

Fase de bugs (`docs/specs/fase_31_spec.md`, decisiones del `/grilling` Q1–Q16): resuelve 17 de los 22 ítems de la QA (QA-001, 003–013, 015, 019–022); QA-014/016/017/018 quedan para flujo corto.

**Backend (B1–B10):** `PUT`/`DELETE /transactions/{id}` con `SELECT … FOR UPDATE` + borrado condicional (segundo `DELETE` → `404` sin mover el saldo) y `aplicar_edicion` en orden de `account_id`; `max_digits=14` en los 4 campos de dinero y desborde de saldo → `422`; `total` del listado sin borradas; meses semiabiertos (`rango_mes_utc`, `<` primer día del mes siguiente); `Idempotency-Key` en carrera con otro payload → `409`; sesión Postgres fijada en UTC; `monthly_flow_balance` siempre ingreso real − gasto real (nunca `null`; `monthly_flow_basis` obsoleto, siempre `"actual"`); el `401` de `/auth/refresh` borra las cookies de sesión.

**Frontend (F1–F10):** `getApiError` aplana cualquier `detail`; validación de montos con error de campo en todos los formularios (`lib/validateAmount.ts`); categoría visible = enviada en los dos modales (`lib/categoryVisibility.ts`, toggle "ver todas" en edición); el interceptor no redirige desde pantallas de auth; criterio único de onboarding tras el login (`lib/postLoginDestination.ts`); `/transactions` con error + "Reintentar", filtros siempre visibles y rango invertido sin consulta; decimales según moneda (COP sin centavos salvo que los haya); tarjeta "Balance de <mes>" con "esperado" como referencia; `BudgetRing` con porcentaje real y segunda vuelta (`--color-danger-strong`); detalle de cuenta/categoría con últimos 20 + "Ver todos".

**Infra/tests:** `docker-compose.dev.yml` aislado (`oikos-dev`, `:3001`/`:8001`, sin backup, email por consola); `gen:types` contra `:8001`; `TEST_DATABASE_URL` + marker `postgres` (tests de concurrencia reales en `tests/test_concurrency_pg.py`). Suite: 341 pasan en SQLite; en Postgres 349 pasan y 1 falla, previa a la fase (inventariada para la Fase 32). Revisado por `/code-review`, `security-reviewer` (B10/F4 sin hallazgos) y una segunda pasada del `qa-engineer` con Playwright (desktop y 390×844, todo PASS).

**Desviaciones registradas:** los casos Postgres de T3 viven en `test_money_limits.py` (como dice el orden de ejecución). `lib/validateAmount.ts` rechaza ceros finales de más (`12.340`), más estricto que Pydantic. `TransactionList` ganó `isError`/`onRetry`. Correcciones posteriores a la review: "Cargar más" tras un error reintenta la misma página, COP con centavos se ve con dos decimales y `/transactions` no duplica filas si una página llega dos veces. Los modales de edición propios de los detalles de cuenta/categoría no se tocaron (fuera de la spec, anotados en `docs/TODO.md`).

---

## Fase 30 — Semana calendario en Transacciones, KPIs de Analítica desde backend, y deuda chica post-Fase 29 (2026-09-26)

Sintetiza el `/grilling` del 2026-09-26 (`docs/specs/fase_30_spec.md`):

**Backend (B1/B2):**
- `GET /dashboard/cashflow-series` cambia su contrato: ahora devuelve `CashflowSeries` (`{ buckets, total_income, total_expense, net }`) en vez de `CashflowData[]`. Los totales se calculan en Python sobre las filas ya agrupadas (misma suma, sin segunda query), así el frontend no suma en cliente (Q6).
- `GET /accounts/{id}/monthly-summary` usa `core.periods.limites_mes_utc` (techo = "ahora" en mes en curso), igual que `dashboard/summary`. Una transacción con fecha futura del mismo mes ya no cuenta; la de hoy sí.

**Frontend (F1–F6):**
- F1: `lib/dateRanges.ts` expone `currentCalendarPeriodRange(period, now)` — bordes del período en curso (semana/mes/año) en UTC, fin = hoy.
- F2: `/transactions` reemplaza "Últimos 7 días" por "Esta semana" (lunes→hoy, UTC). 4 chips en una fila mobile; `?preset=7d` cae a "Todo el histórico".
- F3: Analítica consume `total_income`/`total_expense`/`net` del backend; elimina suma en cliente; `AnalyticsSummary` recibe `net` por prop; `CategoryDonutChart` usa `total_income` del backend como denominador del modo `income-total`.
- F4: Cambio de moneda preferida invalida las 3 raíces del dashboard (`summary`, `categoryBreakdown`, `budgets.progress`) por prefijo (todos los meses). Analítica NO se invalida (H2).
- F5: Login (password + Google) redirige a `/` (dashboard) para usuarios con historial; nuevos siguen a `/capture`.
- F6: Saludo dinámico sin hydration mismatch: SSR "Hola"; tras montaje `useSyncExternalStore` + `new Date().getHours()` → "Buenos días" (5–11), "Buenas tardes" (12–18), "Buenas noches" (19–4).

**Tests (T1–T5):**
- T1: Tests de `cashflow-series` adaptados a nueva forma + validación totales/buckets/currency/account_id/rango vacío.
- T2: Tests de `monthly-summary` con transacción futura (no cuenta) + regresión de hoy.
- T3: Invariante `category-distribution` vs `cashflow-series.total_income` actualizado.
- T4: Playwright desktop y 390×844: chips, KPIs/dona, saludo, moneda, login.
- T5: Suite completa `pytest` + `ruff` + `pnpm lint/format`.

313 tests backend en verde, `ruff`/`eslint`/`prettier` limpios y `tsc --noEmit` sin errores. Sin
migraciones (no toca `models.py`).

**Desvíos y correcciones del cierre (`/analyze-spec 30 cierre`):**
- `types/generated/api.ts` se había editado a mano; se regeneró con `openapi-typescript` desde el
  schema de la app (sin servidor en `:8000`). Arrastra además el drift previo de fases
  anteriores (Google login, `resend-verification`, refresh por cookie, `year`/`month` de la
  Fase 29), que el archivo no reflejaba.
- `useIsMounted` del saludo quedó como un `useSyncExternalStore` con suscripción vacía. Sí hay
  un re-render al hidratar (el snapshot de servidor difiere del de cliente); la spec decía lo
  contrario y se corrigió.
- Se recuperó la sección de `SegmentedControl` en `frontend/docs/COMPONENTS_GUIDE.md`, que se
  había reemplazado por error al documentar `AnalyticsSummary`/`CategoryDonutChart`.

Spec: `docs/specs/fase_30_spec.md`.

---

## Fase 29 — Navegación por mes en el dashboard y selector de moneda (2026-09-26)

El dashboard deja de mostrar solo el mes en curso: `◀ Agosto 2026 ▶` en el encabezado, estado en
`?month=YYYY-MM` (URL limpia en el mes actual), `◀` topado en el mes de la primera transacción.
Todo el dashboard sigue al mes elegido: tarjeta de flujo, presupuestos (sin generar recurrentes
retroactivos), "Gastos por categoría" y las últimas 5 transacciones del mes, con "Ver todas" hacia
`/transactions` filtrado. En meses cerrados el balance es **ingresos reales − gastos reales**,
calculado en el backend. Analítica gana `◀ ▶` sobre semana calendario lunes–domingo, mes y año
(`?ref=YYYY-MM-DD`). Chips de moneda (`SegmentedControl`) en "Gastos por categoría" y en Analítica
con "Todas las cuentas" reemplazan el aviso de "cuentas en otra moneda no incluidas".

Backend: helper de período UTC `app/core/periods.py` (`resolver_mes`/`limites_mes_utc`, primer
uso de `ValidationError` de dominio); `GET /dashboard/summary` y `/budgets-progress` aceptan
`?year=&month=` opcionales (422 si viene uno solo, mes fuera de rango o futuro) y el summary suma
`monthly_flow_basis` (`declared`/`actual`), `first_transaction_month` y `expense_currencies`.
Sin parámetros responden igual que antes. El motor de alertas deja de clonar presupuestos
recurrentes en meses cerrados (B5). Se corrigieron tres bugs de presentación: montos USD
formateados como COP en "Transacciones recientes" y en los tres componentes de Analítica, y las
transacciones del día 1 fuera de las barras por armar el inicio de mes en hora local.

**Desviaciones de la spec:** la prop `currency` de `AnalyticsSummary`/`CashflowChart`/
`CategoryDonutChart` quedó opcional con fallback a `config.currency` (Analítica siempre la pasa).
`page.tsx` extrajo `CategoryBreakdownSection` y `RecentTransactionsSection` (mitigación del riesgo
R2, tamaño de página). El `/code-review` encontró y se corrigieron antes de mergear: el rango del
mes actual cortaba a las 00:00 UTC de hoy (lo capturado sin fecha no aparecía en barras/lista), `▶`
al mes actual escribía `?month=`/`?ref=` explícito, `?account=all` en la URL, `now` congelado en
Analítica, el placeholder de `keepPreviousData` rotulando datos del mes anterior y la moneda de
los chips que no seguía a la preferida.

307 tests backend en verde, ruff/eslint/prettier/tsc limpios, verificación con Playwright en
desktop y 390×844 (navegación, límites, chips, invalidación al capturar desde un mes pasado).

Spec: `docs/specs/fase_29_spec.md`.

---

## Fase 28 — `DomainError` extendida a los 10 routers restantes (2026-09-19)

Cierra la deuda de arquitectura que Fase 25 §25.3 dejó abierta a propósito: `app/core/exceptions.py`
deja de ser un piloto de 4 call sites en `transactions.py` y pasa a cubrir los 65 `raise
HTTPException` que quedaban repartidos en los 10 routers restantes (14 en `transactions.py`,
12 en `auth.py`, 8 en `accounts.py`, 8 en `categories.py`, 7 en `budgets.py`, 3 en `users.py`,
3 en `dashboard.py`, 2 cada uno en `api_keys.py`/`push.py`/`notifications.py`). Traducción
mecánica 1:1 — mismo `status_code`, mismo `detail` (string o dict, verbatim, incluido el caso
`EMAIL_NOT_VERIFIED` de `auth.py`) — sin cambio de contrato de API.

`DomainError.detail` se amplía de `str | None` a `Any` (necesario por el caso dict de arriba).
Taxonomía genérica por status code: `BadRequestError`/`UnauthorizedError`/`ForbiddenError`/
`NotFoundError`/`ConflictError`/`ValidationError` (400–422). **Dos clases no estaban en el spec
original y se agregaron durante la implementación** al encontrar sitios reales que no encajaban
en 400–422: `InternalServerError` (500, 6 sitios — errores internos ya capturados por `except`
genérico en `transactions.py`/`dashboard.py`/`users.py`, no reglas de negocio) y
`ServiceUnavailableError` (503, 2 sitios — Google/VAPID sin configurar en `auth.py`/`push.py`).
`AccountNotFoundError`/`CategoryNotFoundError` (Fase 25) quedaron sin tocar.

251 tests backend en verde (verificados incrementalmente, router por router, no solo al final),
`ruff check`/`ruff format` limpios, cero `raise HTTPException` vivo en `app/api/` (verificado con
grep — los 4 matches restantes son comentarios `# 🔁 antes:` que documentan la migración anterior).

Spec: `docs/specs/fase_28_spec.md`.

---

## Fase 27 — Modularidad frontend: `transactions/page.tsx` descompuesto (2026-09-19)

Refactor puro de modularidad, sin cambio de comportamiento: `frontend/app/(dashboard)/
transactions/page.tsx` pasa de 646 a 313 líneas, extrayendo `components/transactions/
TransactionFilters.tsx` (chips de preset + inputs de fecha + selects de cuenta/categoría),
`components/transactions/TransactionList.tsx` (filas + paginación + empty state) y
`components/modals/EditTransactionModal.tsx` (modal de edición completo, seguía el patrón de
`TransactionModal.tsx`). La página queda como orquestador: estado de filtros sincronizado con la
URL, paginación, y las dos mutaciones con sus listas de invalidación exactas.

Detalle notable: `EditTransactionModal` usa `key={editSessionKey}` (incrementado en cada
`openEditModal`) para forzar un remount limpio del formulario en cada apertura — sin esto,
reabrir la misma transacción tras cancelar una edición en curso podía dejar resurgir datos
editados sin guardar, un caso borde que sí existía (implícitamente) en el código original.

`pnpm lint`/`pnpm build` limpios, las 18 rutas generan.

Spec: `docs/specs/fase_27_spec.md`.

---

## Fase 26 — JWT de `localStorage` a cookies `httpOnly` (2026-09-19)

Retomó el diseño que Fase 25 §25.5 dejó deliberadamente sin ejecutar (decisiones J1–J8):
`login`/`login_google`/`refresh` ahora setean tres cookies de sesión (`access_token` HttpOnly
15 min, `refresh_token` HttpOnly con Path acotado a `/api/v1/auth`, `csrf_token` NO HttpOnly)
además del body `TokenResponse` de siempre (compatibilidad con clientes no-browser sin
cambios); `get_current_user` gana un fallback de cookie detrás del header `Authorization`
(camino primario, sin cambios para API keys `oikos_pat_...`); CSRF vía double-submit cookie
(`app/core/csrf.py`, header `X-CSRF-Token` en toda mutación con cookie de sesión presente).
`frontend/lib/api.ts` deja de leer/escribir `localStorage` y pasa a `withCredentials: true`
(y 7 archivos más que también leían/escribían tokens — login, register, GoogleAuthButton,
Sidebar, settings, useRequireAuth, useUserPreferences, ThemeToggle).

**Decisión de despliegue tomada el mismo día:** producción se consolida en el dominio HTTPS
del Tailscale Funnel como único origen soportado para login por cookie (`COOKIE_SECURE=true`
por default) — el acceso por IP directa de Tailscale queda deprecado para sesión de navegador,
no para API keys (Decisiones B10/F6).

**Dos correcciones hechas en la revisión final, antes de mergear** (no estaban en el spec
original): el Path del cookie `refresh_token` era demasiado angosto
(`/api/v1/auth/refresh`) y nunca llegaba a `POST /auth/logout` — el logout por navegador no
revocaba nada server-side, corregido ampliando el Path a `/api/v1/auth`; y el interceptor de
refresh de `lib/api.ts` entraba en deadlock si el propio refresh devolvía 401 (sesión
realmente expirada) — la versión anterior usaba `axios` crudo para evitar justo esta
recursión, y el cambio a la instancia `api` (necesario para que viajen las cookies) la
reintrodujo sin darse cuenta; corregido con un guard explícito por URL. 251 tests backend
pasando, `tsc`/`eslint`/`prettier` limpios en frontend.

Spec: `docs/specs/fase_26_spec.md`.

---

## Fase 25 — Arquitectura: capa de servicios, tipos compartidos y deuda de tests (2026-09-18)

Pagó deuda de arquitectura señalada por la auditoría del 2026-09-15 (`CODE_REVIEW.md`):
`app/services/ledger.py` (primer módulo real de `app/services/`, extrae el delta contable
copy-pasteado en `crear_transaccion`/`eliminar_transaccion`/`actualizar_transaccion`);
`schemas.py` partido de 462 líneas/48 clases a 12 módulos por dominio bajo `app/schemas/`
(shim de re-exports, cero cambios en imports de routers); capa de excepciones de dominio
(`app/core/exceptions.py`) como piloto acotado en `transactions.py` (4 call sites, no reescritura
de los ~59 `raise HTTPException` restantes); hooks `useAccounts`/`useCategories`/`useTransactions`
en el frontend reemplazando 19 `useQuery` inline. 233 tests backend pasando.

**JWT en `localStorage` → cookies `httpOnly` quedó deliberadamente fuera** — diseño completo
(spec §25.5, decisiones J1–J8) pero diferido a un spec propio por su blast radius sobre todo el
tráfico autenticado y la ausencia total de protección CSRF hoy. Ver `docs/ROADMAP.md`.

Spec: `docs/specs/fase_25_spec.md`.

---

## Fase 24 — UX: fallos silenciosos del flujo principal (2026-09-18)

Cerró el patrón de "falla silenciosa" que la auditoría del 2026-09-15 encontró en el dashboard y
la captura: las 4 queries del dashboard exponen `isError`/`refetch` con botón "Reintentar" por
sección; el formulario inline de ingreso mensual ganó `noValidate` + error de campo + foco al
fallar; `PUT /api/v1/accounts/{id}` ahora sí aplica cambios de `currency` (antes se ignoraban en
silencio), bloqueando con `400` si la cuenta tiene transacciones activas; `category-distribution`
expone `category_icon` (antes solo `BudgetProgress` lo hacía). De paso corrigió un bug ya en
producción: cualquier `PUT` de cuenta que omitiera `highlighted` lo reseteaba a `false`. 228 tests
backend pasando.

Spec: `docs/specs/fase_24_spec.md`.

---

## Fase 23 — Cierre de vulnerabilidad crítica: account takeover vía Google OAuth (2026-09-18) 🔴

Cerró un account-takeover confirmado en la auditoría del 2026-09-15: `login_google` auto-linkeaba
una cuenta existente por email sin invalidar su `password_hash`, así que un atacante podía
pre-registrar el email de una víctima con su propia contraseña y, cuando la víctima hacía login
real con Google, esa contraseña plantada quedaba válida contra `/auth/login`. Fix: al auto-linkear,
`login_google()` anula el `password_hash` existente — pero solo si la cuenta **no estaba
verificada** en el momento del link; una cuenta ya verificada conserva su contraseña sin cambios.
También se agregó logging (no bloqueo) de reasignación cross-usuario en `POST /push/subscribe`.

Bloqueaba las Fases 24 y 25 hasta su cierre. Spec: `docs/specs/fase_23_spec.md`.

---

## Fase 22 — Onboarding moneda-primero, salario editable, claridad de cuentas Google (2026-09-13)

El onboarding pregunta la moneda (COP/USD/EUR, lista acotada en revisión pre-merge por límites del
selector de cuentas existente) **antes** del paso de ingreso mensual, con cascada a la cuenta por
defecto; el salario mensual pasó a editable desde `/settings` (antes solo se fijaba una vez en el
onboarding); `UserResponse` expone `has_password` para distinguir cuentas Google-only en la UI de
borrado de cuenta; "olvidé mi contraseña" en cuentas Google-only se deja funcionar como ya
funcionaba, solo con copy aclaratorio. La selección de categorías dentro del wizard se evaluó y se
descartó — reafirma la Decisión 18.2.1. 218 tests backend pasando.

Spec: `docs/specs/fase_22_spec.md`.

---

## Fase 21 — Configuración de cuenta: moneda principal y baja de cuenta (2026-09-13)

Selector de `preferred_currency` expuesto en `/settings` (el backend ya lo soportaba desde Fase 8).
Baja de cuenta de usuario self-service: `DELETE /api/v1/users/me` con reingreso de contraseña +
rate limit, más un script de management (`delete_user_by_email()`) para limpiar usuarios de prueba
sin exponer un rol admin — el proyecto no tiene concepto de roles y agregarlo solo para esto se
consideró desproporcionado. Cascada de borrado cubre 12 tablas. 200 tests backend pasando.

Spec: `docs/specs/fase_21_spec.md`.

---

## Fase 20 — Correos transaccionales con marca + login social (2026-09-13)

`render_email_html()` en `app/core/email.py` — plantilla con marca Oikos (header, botón, link de
respaldo en texto plano), compartida por verificación y reset de contraseña; antes eran un `<p>`
con un link pelado, indistinguible de phishing. Placeholders genéricos en formularios de auth
(reemplazan el nombre real del dueño del proyecto). Login con Google (`POST /api/v1/auth/google`,
Google Identity Services sin redirect/client-secret, `google-auth` lib) — auto-linkea una cuenta
con contraseña existente por email; `User.password_hash` pasa a `nullable=True` + columna
`google_id` (migración `5b79ad1d27e4`). El auto-link sin invalidar contraseña fue el vector cerrado
después en Fase 23. Apple sign-in evaluado y descartado (Developer Program pago, complejidad
desproporcionada para un proyecto web-only).

**Nota operativa que sigue vigente:** el botón de Google solo aparece con `GOOGLE_CLIENT_ID` /
`NEXT_PUBLIC_GOOGLE_CLIENT_ID` configurados por entorno — el plumbing de Docker se corrigió el
mismo día, pero las credenciales reales de Google Cloud Console para el despliegue siguen sin
generarse (ver `CLAUDE.md`).

Spec: `docs/specs/fase_20_spec.md`.

---

## Parada — Correcciones de UX post-Fase 19 (2026-09-12)

Cuatro fricciones de uso real desde celular sobre lo entregado en Fases 17–19: categorías ocultas
sin señal visual en `/categories` (ahora se filtran del grid con animación y se agrupan bajo
"Mostrar ocultas"); `/analytics` sin selector de cuenta (agregado, persistido en URL, con aviso
explícito de qué cuentas en otra moneda quedan excluidas de "Todas las cuentas"); FABs fijos
tapando contenido en móvil (se reserva el espacio en el layout en vez de mover los botones); inputs
de fecha desbordando su tarjeta en Safari/iOS (`appearance: none` + `box-sizing: border-box`).
190 tests backend pasando.

---

## Fase 19 — Fricción post-onboarding y analítica de ingreso (2026-09-12)

El login solo redirige a `/capture` para usuarios sin historial real (`has_transaction_history` en
`GET /users/me`, query `LIMIT 2`); antes redirigía siempre, generando la fricción que la Decisión
10.1.4 de Fase 10 ya anticipaba como riesgo. La card "Balance del mes" se fusionó con
Ingresos/Gastos en una sola `SummaryCard` con `secondaryStats` (antes eran 3 tarjetas con las
mismas 3 cifras). Nueva métrica "% del ingreso por categoría" en Analítica, complementaria a la
dona de gastos. 177 tests backend pasando.

Spec: `docs/specs/fase_19_spec.md`.

---

## Fase 18 — Categorías personalizables (2026-09-12)

Amplió el pool de categorías default (Mercado, Pareja, Regalos, Restaurantes, Gastos hormiga,
Uber, Carro, Transporte público) sin reemplazar las genéricas ya existentes. Selección de
categorías durante el registro con un set base pre-marcado. Concepto nuevo "ocultas para mí"
(`HiddenCategory`, por usuario, no afecta el catálogo compartido). Activó el editor de categorías
personalizadas ya presente en el backend desde antes de Fase 11 pero apagado en frontend
(`CUSTOM_CATEGORY_EDITING_ENABLED`).

---

## Fase 17 — Análisis por cuenta y presupuestos multi-moneda (2026-09-12)

`accounts/[id]` ganó los mismos componentes de gráficos del dashboard general
(`CategoryDonutChart`, `CategoryBreakdownBars`, `BudgetRing`), filtrados a esa cuenta — el
dashboard principal se mantiene agregando todas las cuentas, sin selector. Formulario de
presupuestos gana selector de moneda (antes `Budget.currency` nunca se exponía y todo presupuesto
se creaba en COP por default).

---

## Fase 16 — Automatizaciones y preparación móvil (post-MVP) (2026-09-06)

API keys personales revocables (`oikos_pat_...`) — habilitan Atajos de iOS sin el flujo OAuth2
password. Endpoint de captura rápida por nombre de categoría (`category: "Alimentación"` en vez de
`category_id`). Codegen de tipos TypeScript desde el schema OpenAPI. Reconciliación de saldos:
separación de `opening_balance` (inmutable) y `current_balance` (derivado), con operación de
recálculo. 154 tests backend pasando.

Spec: `docs/specs/fase_16_spec.md`.

---

## Parada — Correcciones de UX post-pivote (2026-09-06)

Cinco fricciones de uso real tras el pivote a producto público: método de pago derivado
automáticamente del tipo de cuenta en vez de un selector manual independiente; bug de filtros en
Transacciones que vaciaba la lista al aplicar cualquier preset de fecha (`useQueryParamsBatch`
nuevo, un solo `router.replace` por lote); selector de período único en Analítica (reemplaza dos
selectores independientes sin señal visual de su alcance distinto) más un bug de zona horaria en
los límites de mes/año; íconos de sidebar colapsada más grandes; botones "agregar" deduplicados
con el FAB global.

---

## Fase 15 — Onboarding de 3 minutos (2026-09-06)

Registro sin fricción (solo email) → pregunta de ingreso mensual → primer gasto guiado → "aha
moment" mostrando el impacto en el dashboard. Fase 100% frontend: encadena endpoints ya
existentes, ningún archivo de `backend/` tocado. Correcciones el mismo día tras probar el flujo
real en navegador: fechas naive interpretadas como UTC (bug preexistente desde Fase 11/12, visible
siempre en onboarding), el ingreso declarado ahora siembra una transacción de ingreso real (antes
solo alimentaba el cálculo, dejando "Ingresos del Mes" en $0), cuenta por defecto renombrada de
"Efectivo" a "Cuenta principal", desborde de íconos en el footer del sidebar con nombres largos.
122 tests backend pasando.

Spec: `docs/specs/fase_15_spec.md`.

---

## Fase 14 — Resumen semanal automático (2026-09-06)

`BackgroundScheduler` in-process (APScheduler) con `CronTrigger` lunes 07:00 `America/Bogota`.
Cálculo del resumen (total gastado, categoría principal, delta vs. semana anterior), enviado
siempre incluso con $0. Preferencia de usuario opt-out (`User.weekly_summary_enabled`) y primera
página de Ajustes (`/settings`) del frontend.

Spec: `docs/specs/fase_14_spec.md`.

---

## Fase 13 — Presupuestos con alertas + infraestructura de notificaciones (2026-09-06)

PWA instalable (manifest + `sw.js` manual, sin `next-pwa`) como prerrequisito de push. Push web
completo (VAPID, tabla `push_subscriptions`, `pywebpush`, limpieza de suscripciones muertas).
Motor de evaluación de presupuestos con umbrales 80%/100%, idempotente por `(budget_id, type)`.
`BudgetRing` realineado a esos mismos cortes. Bandeja de avisos in-app como fallback (campana con
badge, poll 60s) — más borrado de notificaciones (`DELETE /notifications/{id}` y `/read`),
encontrado como gap real en pruebas manuales el mismo día.

Spec: `docs/specs/fase_13_spec.md`.

---

## Fase 12 — Pulido visual y omisiones estratégicas (2026-09-05)

URL-sync de filtros (Transacciones/Analítica) vía `useQueryParamState`; jerarquía visual entre
tarjetas (prop `elevated`); sombras tintadas con el color de fondo/acento; loading unificado con
`Skeleton` en 7 archivos; favicon de marca + limpieza de assets de scaffold; página 404 propia;
skip-link; validación de formularios por campo con foco en el primer error (patrón reusado en
todas las fases siguientes); `tabular-nums` en cifras; enlaces legales en el shell autenticado.
91 tests backend pasando.

Spec: `docs/specs/fase_12_spec.md`.

---

## Fase 11 — Dashboard de flujo mensual (2026-08-23)

El "aha moment" central del pivote. Corrigió los 3 bugs multi-moneda restantes (presupuestos,
cashflow, distribución por categoría sumaban montos de distintas monedas sin filtrar). Reordenó la
jerarquía del dashboard: balance del mes (ingreso − gasto) pasa a titular, `Balance Total` de
cuentas se demueve a vista secundaria. Desglose por categoría en barras horizontales. Ocultó solo
los controles de creación/edición de categorías personalizadas (no la ruta completa). 91 tests
backend pasando.

Spec: `docs/specs/fase_11_spec.md`.

---

## Fase 10 — Captura en 3 toques (2026-08-23)

`/capture` como ruta principal post-login. Formulario rediseñado a 3 interacciones: monto (teclado
numérico) → categoría (íconos grandes) → guardar, con fecha/cuenta precargadas. Tag de método de
pago. Idempotencia real en `POST /transactions` (`Idempotency-Key`, tabla `idempotency_keys`,
`UNIQUE(user_id, key)`). Corrigió el fallo silencioso del submit (antes: `return` sin ningún aviso
si faltaba un campo). 75 tests backend pasando.

Spec: `docs/specs/fase_10_spec.md`.

---

## Fase 9 — Accesibilidad y componentes base de UI (2026-08-23)

`focus-visible` en vez de `focus`; `<label>` asociado a su control (`htmlFor`/`id`); `aria-label`
en ~21 botones icon-only; cierre por Escape + `overscroll-behavior: contain` en modales;
animaciones de entrada reparadas (keyframes propios, no `tailwindcss-animate`); `transition-all`
reemplazado por propiedades explícitas; `prefers-reduced-motion`; `autocomplete` en formularios de
auth; `aria-live="polite"` en mensajes de error/éxito; estado `active:` en botones y tarjetas.

Spec: `docs/specs/fase_09_spec.md`.

---

## Fase 8 — Modelo de datos del nuevo MVP (2026-08-23)

`User.monthly_income`; `Transaction.payment_method` (cash/card/transfer); presupuestos recurrentes
(generación perezosa por período — sin esto, el presupuesto de enero desaparecía en febrero);
categorías default ampliadas a 11; cuenta por defecto auto-creada al registrarse (antes el botón
de captura hacía `return` en silencio con 0 cuentas); `updated_at` + borrado lógico en todas las
entidades.

Spec: `docs/specs/fase_08_spec.md`.

---

## Fase 7 — Cimientos multi-usuario (2026-08-22, con un ítem diferido a propósito)

La fase bisagra del pivote a multi-usuario. Adoptó Alembic (retira `create_all()` y los
`_ensure_*_column()` ad-hoc); índices en `transactions`; constraint de unicidad en `budgets`;
recuperación de contraseña (token de un solo uso) y verificación de email; política de
contraseñas; rate limiting en registro/recuperación; JWT bajado a 15 min de TTL; script de backup
con rotación; secretos fuera de `docker-compose.yml` (sin default silencioso); logging
estructurado; API versionada bajo `/api/v1/`; primeros tests automatizados del módulo contable y
de autenticación.

Estas tres decisiones estaban marcadas "fuera de scope" bajo el supuesto de un solo usuario y se
revirtieron el mismo día del pivote: **Alembic**, **testing automatizado** y **versionado de
API** — las tres pasaron a ejecutarse en esta fase.

**Rate limiting distribuido quedó diferido a propósito** (no implementado): `slowapi` en memoria
no funciona con múltiples workers, pero el backend sigue corriendo en un solo worker sin réplicas
— el problema que resuelve no existe todavía. Diseño listo (Redis + `storage_uri`) para cuando el
despliegue pase a `--workers > 1`.

Spec: `docs/specs/fase_07_spec.md`.

---

## Historial previo (pre-Fase 7)

| Fecha | Item |
|-------|------|
| 2026-07-06 | **Fase 0** — Security wins: SECRET_KEY regenerada, EmailStr, email normalization, `model_dump()`, CORS en env var |
| 2026-07-06 | **Fase 1** — Factoría de formateo + AppConfigProvider: columnas `preferred_currency`/`locale`, endpoint preferences, formatters.ts, `useUserPreferences`, migración `formatCurrency`/`formatDate` |
| 2026-07-06 | **Fase 2** — Tokenización tema CSS: paleta light/dark con custom properties, ThemeToggle, hardcoded colors eliminados de gráficos |
| 2026-07-08 | **Fase 3** — Columna `currency` en DB: modelos Account/Transaction/Budget, schemas, types, UI selector + display multi-moneda |
| 2026-07-08 | Seed data: `backend/app/core/seed.py` con usuario test, 3 cuentas, 45 transacciones, 6 presupuestos |
| 2026-07-08 | Post-auditoría: migración `.dict()` → `model_dump()`, eliminación de hex hardcodeados, corrección de categories |
| 2026-07-09 | Feature Multi-Tema: `preferred_theme` en backend, ThemeToggle sincronizado, transiciones CSS, WCAG AA verificado |
| 2026-07-10 | Feature FAB + Transacción Rápida: `FloatingActionButton`, `FabManager`, `QuickTransactionModal`, integrado en dashboard layout |
| 2026-07-10 | **Fase 1** — Fixes inmediatos: CSS bug dashboard, `finanzas.db` excluido de git, rate limiting verificado y documentado |
| 2026-07-10 | **Fase 3** — Documentación actualizada: keys de preferencias corregidas, errores API, ARCHITECTURE con RefreshToken y migraciones |
| 2026-07-11 | **Fase 4A** — Tailscale: CORS regex, uvicorn `0.0.0.0`, WSL2 tailscale IP, login verificado |
| 2026-07-11 | **Fase 4B** — Docker: Dockerfiles, `docker-compose.yml` (postgres + backend + frontend), `.dockerignore`, seed en PostgreSQL |
| 2026-07-14 | **Fase 6 Quick Wins** — Fix multi-moneda en `/summary`, sanitización de errores, headers de seguridad, README raíz, edición de transacciones, cuentas destacadas, iconos de categorías, ruff + prettier |
| 2026-07-14 | **Fase 6 Responsive** — Dashboard, listados, formularios, modales y sidebar adaptados a móvil; estandarización de botones |

---

## Deuda de accesibilidad heredada, resuelta

- **Modal de edición manual de `transactions/page.tsx` sin `focus-visible`/`htmlFor`/`id`** (gap de
  Fase 9, quedó fuera de alcance a propósito porque el ROADMAP nombraba literalmente solo
  `Button`/`Input`/`Select`) — resuelto en Fase 12 §12.8.3 al migrar el modal a los componentes
  compartidos `Input`/`Select`.
