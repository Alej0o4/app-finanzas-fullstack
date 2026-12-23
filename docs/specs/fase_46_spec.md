# Fase 46 — "Libre este mes", filtros de transacciones y moneda del dashboard

> **Estado:** aprobada por el dueño (2026-12-23), implementada (2026-12-23).
> **Rama:** `fase-46-disponible-filtros-moneda`. Con migración (dos columnas) y cambios en la API.
> **Origen:** tres molestias de uso diario que reportó el dueño, revisadas punto por punto el 2026-12-23.
> La cuarta (barra de 1.000 COP en el flujo de caja) va aparte, en `fix/barra-minima-flujo-caja`.

## Problem Statement

1. "Disponible real" (cuentas − sobres) no descuenta los recurrentes del mes que faltan por pagar: con 1.200.000
   disponibles y una suscripción de 200.000 pendiente, solo se pueden gastar 1.000.000 y nada lo dice.
2. En `/transactions` solo se puede filtrar por una categoría, y no por ingreso o gasto.
3. El dueño ya no usa dólares a diario, pero el dashboard sigue mostrando COP y USD.

## Solution

1. "Libre este mes" pasa a ser la cifra grande de la tarjeta cuando hay recurrentes pendientes. Una regla puede
   indicar con qué sobre se paga, para no restar dos veces lo ya apartado.
2. Selección múltiple de categorías y una pastilla nueva de tipo.
3. Un interruptor en Ajustes, apagado por defecto, decide si el dashboard muestra otras monedas.

## User Stories

1. Como dueño, quiero ver cuánto puedo gastar este mes una vez descontados los recurrentes que faltan.
2. Como dueño, quiero ver el desglose de esa cifra, para entender de dónde sale.
3. Como dueño, quiero que un recurrente vencido sin confirmar siga descontado hasta que lo confirme o lo salte.
4. Como dueño, quiero indicar que un recurrente se paga con un sobre, para que no se reste dos veces.
5. Como dueño, quiero que al confirmar ese recurrente el gasto quede enlazado solo al sobre.
6. Como dueño, quiero filtrar por varias categorías a la vez.
7. Como dueño, quiero ver solo mis ingresos o solo mis gastos, combinado con los demás filtros.
8. Como dueño, quiero encontrar un reembolso (ingreso en una categoría de gasto) filtrando por ambas cosas.
9. Como dueño, quiero que el dashboard muestre solo mi moneda principal.
10. Como dueño, quiero volver a ver todas las monedas desde Ajustes cuando las necesite.
11. Como dueño, quiero seguir viendo un cobro en otra moneda en los últimos movimientos y en "Por revisar".

## Implementation Decisions

### Libre este mes

- **D46-1 — Cálculo.** `free_this_month = free_to_spend − pending_recurring`, por moneda y en el backend.
  `free_to_spend`, `accounts_total` y `committed` no cambian. Como ellos, es una foto de hoy sobre todas las
  cuentas: no depende del mes consultado ni de las cuentas destacadas.
- **D46-2 — Qué cuenta como pendiente.** Las ocurrencias sin resolver de reglas de **gasto** activas, desde
  `next_date` hasta el último día del mes en curso (zona del usuario). Incluye las vencidas, también de meses
  anteriores, sin el tope de 12 por regla que tiene la lista de pendientes. No cuentan ingresos, reglas pausadas ni reglas con la cuenta o la categoría borradas.
- **D46-3 — Contrato.** `GET /dashboard/summary` suma `pending_recurring` y `free_this_month`, listas por moneda
  con las mismas monedas y el mismo orden que `free_to_spend`.
- **D46-4 — Tarjeta (dueño).** Con `pending_recurring > 0` en la moneda principal, la cifra grande es "Libre este
  mes". Debajo: saldo en cuentas, − apartado en sobres, = disponible real, − recurrentes pendientes (enlaza a
  `/recurring`). Sin pendientes, la tarjeta queda como hoy. Sin sobres pero con pendientes, muestra la cifra en
  vez de "Crea tu primer sobre". Otras monedas visibles siguen la misma regla.
- **D46-5 — Cifra negativa.** Si "Libre este mes" es negativo pero el disponible real no, el aviso dice que los
  recurrentes que faltan superan el disponible. Si el disponible real ya es negativo, queda el aviso actual.

### Recurrente pagado con un sobre

- **D46-6 — Enlace opcional (dueño).** `recurring_rules.fund_id`, nullable, FK a `funds`. Se acepta al crear y al
  editar; `null` lo quita. Solo en reglas de gasto (`422`), con un sobre propio (`404`), activo (`409`) y de la
  misma cuenta que la regla (`422`): lo mismo que exige pagar un gasto con sobre.
- **D46-7 — Resta solo lo que falta.** Para las ocurrencias pendientes enlazadas a un mismo sobre activo se resta
  `max(0, suma de ocurrencias − saldo del sobre)`. Se agrupa por sobre, así dos reglas no usan el mismo saldo.
- **D46-8 — Confirmar enlaza el gasto.** `confirm` crea el gasto y le aplica el sobre con el camino existente:
  `min(monto, saldo)`. Orden de locks: regla → sobre → cuenta en toda operación que toque reglas y sobres (crear,
  editar, confirmar y borrar el sobre). Es compatible con transacción → sobre → cuentas: la transacción es nueva. Si el sobre ya no está activo, el gasto se registra sin enlace: nunca bloquea el pago.
  La respuesta trae `fund_id` y `fund_applied_amount`, como al crear un gasto con sobre.
- **D46-9 — Cambios posteriores.** Mover la regla a otra cuenta exige quitar o cambiar el sobre en la misma edición
  (`422`). Un sobre con reglas enlazadas no cambia de cuenta (`409`). Borrar el sobre bloquea primero sus reglas y
  las deja con `fund_id = null`. Archivarlo conserva el enlace, pero no cubre nada mientras esté archivado. `delete_user_cascade` hoy borra
  los sobres antes que las reglas: con la FK nueva, el orden se invierte.
- **D46-10 — Formulario.** `RecurringFormModal` reutiliza `PayWithFundSelect`, solo para gastos. Cambiar de cuenta o
  de tipo limpia la selección.
- **D46-11 — Invalidaciones.** Crear, editar, borrar y saltar una regla invalidan también `dashboard.summary()`; hoy
  solo lo hace confirmar. Borrar un sobre invalida además `recurring.all()`.

### Filtros de transacciones

- **D46-12 — Varias categorías (dueño).** `GET /movements/` acepta `category_id` repetido
  (`?category_id=3&category_id=7`) y devuelve los movimientos de **cualquiera** de ellas. Un solo valor funciona como
  hoy. El frontend serializa la lista repitiendo el parámetro: por defecto axios manda `category_id[]`, que el
  backend ignoraría sin error. `GET /transactions/` no cambia.
- **D46-13 — URL.** `?category=3,7`. Los enlaces existentes con un id siguen sirviendo. Los valores que no son
  números se descartan; si no queda ninguno, es "todas".
- **D46-14 — Pastilla de selección múltiple (dueño).** El menú no se cierra al marcar. Texto: el nombre con una
  categoría, "N categorías" con más. "Todas las categorías" borra la selección.
- **D46-15 — Pastilla de tipo (dueño).** Todos, Ingresos o Gastos, en `?type=income|expense`. Usa el parámetro `type`
  que `/movements/` ya tiene. "Limpiar" también la reinicia.
- **D46-16 — Todas las categorías con cualquier tipo (dueño).** El menú no se recorta al elegir un tipo, para poder
  encontrar reembolsos.
- **D46-17 — Transferencias (dueño).** Con un tipo o una categoría activos, "Sin transferencias" se oculta: el
  backend ya las excluye. Su valor en la URL se conserva y vuelve a aplicar al quitar esos filtros.

### Moneda del dashboard

- **D46-18 — Dos ajustes (dueño).** `preferred_currency` sigue siendo siempre una moneda concreta. Se agrega
  `users.show_other_currencies` (booleano, no nulo, `false` por defecto), en `GET`/`PATCH /users/me/preferences`.
  Se descartó "indiferente" como moneda: el balance, el ingreso mensual y el resumen semanal necesitan una, y no
  hay tasas de cambio.
- **D46-19 — Solo en Ajustes (dueño).** El interruptor va junto a "Moneda principal". El dashboard no lleva ningún
  control ni aviso para cambiarlo.
- **D46-20 — Qué filtra.** Apagado, el dashboard muestra solo la moneda principal en la tarjeta de disponible,
  ingresos, gastos, presupuestos y gastos por categoría (sin selector de moneda). Si la principal no tiene
  cuentas, la tarjeta muestra 0 en ella, no otra moneda. Encendido, se ve como hoy.
- **D46-21 — Qué no filtra (dueño).** "Últimos movimientos" y "Por revisar" muestran todas las monedas. Cuentas,
  Analítica, Presupuestos y Transacciones no cambian.
- **D46-22 — Dónde se filtra.** En el frontend, sobre las listas por moneda que ya manda el backend: es presentación,
  no una suma, y otras páginas usan el mismo resumen completo.

### Migración

- **D46-23.** Una sola revisión con `recurring_rules.fund_id` y `users.show_other_currencies`, con `downgrade`. Es
  aditiva y no transforma datos. Antes de desplegar, `pg_dump`.

## Testing Decisions

Los tests ejercitan la API, como los existentes de recurrentes, sobres, movimientos y preferencias.

- **Pendientes (D46-1 a D46-3):** el ejemplo del dueño; último día del mes; vencida de un mes anterior; regla semanal
  con varias ocurrencias; excluidas las pausadas, las de ingreso y las del mes siguiente; dos monedas; una zona donde
  el día UTC y el local caen en meses distintos; `free_to_spend` intacto.
- **Sobre (D46-6 a D46-9):** cubierto por completo, en parte y con saldo 0; dos reglas con el mismo sobre; confirmar
  enlaza y deja "Libre este mes" igual; confirmar con otro monto; sobre archivado; validaciones; borrar el sobre;
  borrar el usuario con reglas enlazadas; concurrencia de confirmar contra un retiro y contra el borrado del sobre.
- **Filtros (D46-12):** una y varias categorías, categoría con tipo, total y paginación, exclusión de transferencias.
- **Preferencia (D46-18):** valor por defecto, encender y apagar, y que no altere `preferred_currency`.
- **Seed:** una regla pendiente enlazada a un sobre con saldo parcial, para revisar la tarjeta.
- **Migración:** `test_migrations.py` ya falla si el modelo y la cadena divergen.
- **Frontend:** vitest para la lectura y escritura de `?category=` (función pura en `lib/`). Lo demás, en el navegador
  con el seed a 1440 y 390 px: las variantes de la tarjeta, los filtros combinados y el interruptor en ambos estados.

## Out of Scope

- Ingresos recurrentes por llegar, y pronóstico de caja a 30/60/90 días.
- Detectar que un gasto registrado a mano corresponde a un recurrente: se resta dos veces hasta saltar la ocurrencia.
- Filtro por moneda en `/transactions`, y llevar el tipo en el enlace desde Analítica (siguen en el backlog).
- Tasas de cambio o conversión entre monedas.

## Orden de ejecución

1. [backend] Columnas en `models.py` y migración — D46-6, D46-18, D46-23.
   Depende de: —
2. [backend] Enlace regla–sobre: esquemas, validaciones, confirmar, cambios y borrado del sobre, borrado de usuario,
   con tests y seed — D46-6, D46-8, D46-9.
   Depende de: 1
3. [backend] `pending_recurring` y `free_this_month` en el resumen, con tests — D46-1, D46-2, D46-3, D46-7.
   Depende de: 2
4. [backend] [P] `category_id` múltiple en movimientos, con tests — D46-12.
   Depende de: —
5. [backend] [P] `show_other_currencies` en preferencias, con tests — D46-18.
   Depende de: 1
6. [docs] `API_REFERENCE.md`, `API_CONTRACT.md`, `types/api.ts` y tipos generados — D46-3, D46-6, D46-12, D46-18.
   Depende de: 2, 3, 4, 5
7. [frontend] [P] Filtros: `FilterPill`, `TransactionFilters` y la página — D46-12 a D46-17.
   Depende de: 6
8. [frontend] [P] Selector de sobre en la regla e invalidaciones — D46-10, D46-11.
   Depende de: 6
9. [frontend] [P] Tarjeta, interruptor en Ajustes y filtro del dashboard — D46-4, D46-5, D46-19 a D46-22.
   Depende de: 6
10. [verif] `/run-tests`, `pnpm build`, recorrido en el navegador y revisión de código.
    Depende de: 7, 8, 9
11. [docs] `BUSINESS_RULES.md`, `STATE_AND_FETCHING.md`, `COMPONENTS_GUIDE.md`, `hechos-por-fase.md`, `CHANGELOG.md`,
    `ROADMAP.md`, `TODO.md` y `VISION_FINANZAS_RESPONSABLES.md`: "Págate primero" pasa a la Fase 47 y el cierre de mes
    a la 48.
    Depende de: 10

## Decisiones resueltas con el usuario (2026-12-23)

| Pregunta | Decisión |
| --- | --- |
| ¿Qué cifra va en grande en la tarjeta? | "Libre este mes" (D46-4). |
| ¿Se incluye el sobre en la regla recurrente? | Sí, en esta fase (D46-6). |
| ¿Cómo quedan los filtros? | Varias categorías y tipo, con todas las categorías siempre visibles (D46-12 a D46-17). |
| ¿"Indiferente" como moneda o un interruptor aparte? | Interruptor aparte (D46-18), solo en Ajustes (D46-19). |
| ¿Qué secciones conservan todas las monedas? | "Últimos movimientos" y "Por revisar" (D46-21). |

Las demás decisiones las propuso el agente. El dueño las aprobó el 2026-12-23, junto con las correcciones de
`/analyze-spec` (locks, serialización de categorías, tope de 12, tipos, seed y moneda sin cuentas).

## Desviaciones y hallazgos de la implementación

- **Selección de categorías:** se escribe con `history.replaceState` y se lee de la URL real, no de `useSearchParams`. Con
  el menú abierto, dos toques seguidos perdían el primero (revisión de código).
- **Lista de `/transactions`:** se reinicia solo cuando un filtro cambia de verdad. Volver a elegir la opción activa la
  dejaba vacía; ya pasaba con cuenta y período (revisión de código).
- **Textos de vacío:** con filtros, "Ningún movimiento coincide con los filtros."; en el dashboard, "Sin presupuestos en COP
  en <mes>." si los hay solo en una moneda oculta. No estaban en la spec.
- **`test_recurring.py`:** el test "tener reglas no cambia ninguna cifra existente" exceptúa los dos campos nuevos (D46-3).
