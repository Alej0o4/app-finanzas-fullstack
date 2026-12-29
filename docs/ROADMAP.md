# Roadmap — Oikos

> Qué sigue y por qué. Una fase terminada **sale de aquí**: su resumen queda en `docs/CHANGELOG.md` y su detalle en
> `docs/specs/fase_NN_spec.md`. Los bugs y la deuda que se piensa arreglar van en `docs/TODO.md`.
>
> Historial: `docs/archive/ROADMAP_fases_26-32.md` y `docs/archive/ROADMAP_hasta_fase_51.md`.

---

## Enfoque vigente

**Finanzas responsables (desde el 2026-10-17).** Oikos no solo registra gastos: ayuda a planear. La idea central es el
**dinero comprometido pero no gastado** (el *sobre*) y la cifra que sale de ella: **disponible real = saldo de las
cuentas − lo comprometido**. Convive con *¿cuánto tengo?* y *¿cuánto gasté este mes?*, no los reemplaza. Dirección y
justificación de cada feature: [`VISION_FINANZAS_RESPONSABLES.md`](VISION_FINANZAS_RESPONSABLES.md).

**Uso personal (desde el 2026-09-19).** La usa solo su dueño y no hay plan de publicarla. No se propone trabajo nuevo de
seguridad, autenticación o escala salvo que algo esté roto o el dueño lo pida.

**Lo que no cambia:** el listón de calidad (Alembic, tests, servicios, `DomainError`) y que el backend es la fuente de
verdad de todo cálculo financiero.

---

## Backlog priorizado

Criterio: ¿hace más fácil o más claro registrar, entender **y planear** mis finanzas? Cada fase pasa por
`docs/WORKFLOW.md`. La próxima fase nueva es la 52; la 48 está reservada para el cierre de mes.

| Prioridad | Feature | Nota |
|---|---|---|
| Media | **Avisos de recurrentes por confirmar y de CDT por vencer** | Hoy ambos se ven solo dentro de la app. Sale de `docs/TODO.md` (Fase 37 D2 y Fase 38 D3). Exige un job o escritura perezosa; el push y la bandeja ya existen. |
| Media | **Ciclo del sobre anual**: sugerirlo desde el calendario y renovarlo tras pagarlo | Al ver un cargo anual, proponer su sobre y la cuota mensual; una vez pagado (hoy queda `active` en 0 como "Pagado"), prepararlo para el año siguiente. Visión §2.4. |
| Media | **Cierre de mes con puntaje de cumplimiento** | **Fase 48** (era 42). Necesita jobs mensuales por zona del usuario. |
| Media | **Simulador "¿me lo puedo permitir?"**, **clasificación necesidad/deseo/ahorro**, **pronóstico de caja 30/60/90 días** | Backlog del enfoque de finanzas responsables; se evalúan tras sobres y recurrentes. |
| Media | **Filtro por categoría** (dashboard/Analítica) | Separado de la Fase 29 el 2026-09-26 — el dueño quiere revisarlo más a fondo antes de decidir alcance (¿una o varias categorías? ¿qué gráficos filtra? interacción con "ocultar categoría" de la dona). `GET /transactions/` ya soporta `category_id`; `category-distribution`/`cashflow-series` todavía no. |
| Media | **Reembolsos como gasto negativo en toda la app** | Sale de la Q15 del grilling de la Fase 31. Hoy un ingreso en una categoría de gasto (p. ej. los amigos devuelven su parte del restaurante) solo se netea en la dona de Analítica (`?neto=true`): la tarjeta del dashboard y los KPIs lo cuentan como ingreso, y los presupuestos y sus alertas cuentan el gasto completo. Tratarlo como gasto negativo toca 5–6 cálculos del backend y varios contratos — a definir en su propio `/grilling`. |
| Media | **Gráfico de ahorro por mes en Analítica** | Separado de la Fase 49 por decisión del dueño (2026-12-23): una barra por mes con lo ahorrado y su porcentaje. `cashflow-series` ya trae `net` por mes; faltaría la tasa por bucket. |
| Media | **Vistas de tendencia / comparación entre meses** | Encaja con el objetivo explícito de "que me facilite el análisis de mi dinero" — a definir alcance en una próxima sesión de spec. |
| Media | **Registro por nota de voz con IA** | Conveniencia de captura personal, no "efecto wow" de marketing. Depende de la captura por nombre (Fase 16, ya lista). |
| Baja | **Script `scripts/deploy.sh`** | `git pull` y `docker compose up --build -d` en un paso, con `pg_dump` previo si hay migración. |
| Baja | **Llevar el tipo desde Analítica a `/transactions`** | El filtro por tipo existe desde la Fase 46 (`?type=income\|expense`); falta que "Ver en Transacciones" del panel de Analítica lo ponga en el enlace. |
| Baja | **Filtro por moneda en `/transactions`** | Sale del `/code-review` del clic en Analítica (2026-11-28): con USD o una moneda distinta a la preferida y "Todas las cuentas", los totales del gráfico son de una sola moneda pero la lista de destino mezcla monedas. El filtro por tipo llegó sin este en la Fase 46. |
| Baja | **`◀ ▶` en los chips de `/transactions`** | Separado de la Fase 30 (Q3). Mismo patrón que Analítica (`?ref=`, título dinámico); falta decidir cómo convive con las fechas editadas a mano. |
| Baja | **Multi-moneda ampliado** (tasas de cambio) | El modelo ya soporta agrupación por moneda; la conversión no está y no se necesita todavía. |
| Baja | **CI y tests de componentes del frontend** | Estaban fuera de scope; el dueño los reabrió el 2026-12-28 para más adelante. Ver `docs/TODO.md`. |
| Baja | **Recuperar el reparto de un ingreso tras "Ahora no"** | Hoy hay que aportar sobre por sobre desde `/funds` (Fase 47). |
| Baja | **Proponer reparto con un ingreso recurrente del mes anterior** | El salario del 30 confirmado el 1 queda con fecha del mes pasado y no propone reparto (Fase 47). |
| Baja | **Editar la frecuencia y la fecha de inicio de una regla recurrente** | Hoy exige borrarla y crearla de nuevo (Fase 37 D6). |
| Baja | **Recordar las sugerencias de recurrentes descartadas** | No se guardan y vuelven a salir (Fase 37 D15). |
| Baja | **Plegar por mes el calendario de recurrentes en móvil** | Hoy son 12 tarjetas apiladas. |
| Baja | **Meta del fondo de emergencia según el gasto esencial** | Hoy usa el gasto promedio total (Fase 35 D3). Depende de la clasificación necesidad/deseo/ahorro. |
| Baja | **Aviso en Ajustes al cambiar la moneda principal** | El ingreso declarado se reinterpreta en la moneda nueva, sin decirlo. |
| Baja | **Mantenimiento técnico menor** | Cobertura baja de `email.py`, `user_deletion.py` y `weekly_summary.py`; warnings de pytest; `pnpm.onlyBuiltDependencies`, que pnpm ya ignora; y decidir si se quita el modo SQLite de los tests. |

---

## Fuera de scope (no hacer)

- **Seed automático al arrancar Docker** *(2026-12-29)* — el seed ya terminó una vez en la base real; se corre a mano y solo en dev.
- **Reemplazar Lucide por otra librería de íconos** *(2026-12-29)* — mucho cambio para un beneficio estético.
- **Interés neto (retención, GMF) y renovación de un CDT**, y **sincronización offline** *(2026-12-28)* — descartadas por el dueño al limpiar `docs/TODO.md`.
- ~~**Tracking de inversiones con vinculación de brokers**~~ — Es un producto distinto. Diluye la propuesta de valor. Como mucho, un campo manual de "patrimonio neto" en el futuro. *(2026-10-17: la única excepción planeada es el **CDT** manual de la Fase 38; las posiciones en fondos de inversión quedan fuera por ahora.)*
- ~~**Tarjetas de crédito avanzadas** (puntos, millas, intereses de mora, cuotas)~~ — Cada banco calcula distinto y las reglas cambian constantemente. Pesadilla operativa sin equipo dedicado.
- ~~**Temas visuales dinámicos**~~ — El modo claro/oscuro actual es suficiente. Ya implementado.
- ~~**Multi-idioma / i18n**~~ — Lanzamiento en español. Ya no aplica: sin plan de usuarios fuera de LATAM ni de usuarios externos en absoluto.
- ~~**Apple Sign-In**~~ — Evaluado en Fase 20 y descartado: Developer Program pago (99 USD/año) y complejidad desproporcionada para un proyecto web-only.
- ~~**Rol admin en la API**~~ — Evaluado en Fase 21 y descartado: el proyecto no tiene ningún concepto de roles hoy (authz es siempre "¿sos el dueño del recurso?") y agregarlo solo para operaciones de mantenimiento es desproporcionado. Se usa un script de management en su lugar.
- ~~**Rate limiting distribuido**~~ *(2026-09-19, antes "diferido")* — `slowapi` en memoria alcanza mientras el backend siga en un worker único, y con el pivote a uso personal no hay razón para escalar a múltiples réplicas. Diseño (Redis + `storage_uri`) queda documentado en `docs/specs/fase_07_spec.md` §2.6.1 por si algún día cambia el contexto, pero no es trabajo planeado.
- ~~**TTL obligatorio y scopes en API keys**~~ *(2026-09-19, antes "pendiente de decisión de producto")* — eran decisiones de "producto" pensadas para múltiples usuarios con distintos niveles de confianza. Con un solo dueño de todas las keys, el riesgo que mitigarían no aplica.
- ~~**App nativa iOS/Android**~~ *(2026-09-19, movida desde el backlog)* — la única justificación real (widgets, push nativas, Face ID) era secundaria incluso bajo el enfoque de producto; sin necesidad de distribución a otros usuarios, no justifica el esfuerzo frente a la PWA ya existente (Fase 13).
- ~~**Endurecimiento de seguridad adicional más allá de la Fase 26**~~ *(2026-09-19)* — el baseline actual (cookies httpOnly + CSRF, verificación de email, rate limiting básico, fix del account-takeover de Google OAuth) se considera suficiente para un solo usuario de confianza. No se audita ni se invierte tiempo de desarrollo en esto salvo que algo esté roto de verdad.
