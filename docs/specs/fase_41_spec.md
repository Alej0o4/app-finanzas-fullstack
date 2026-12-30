# Fase 41 — `AmountInput`: montos legibles al escribir

**Estado:** especificada el 2026-12-05 a partir del `/grilling` de
`.scratch/montos-y-detalle-analitica/grilling.md` (decisiones D-A1 a D-A6 y D-E1, tomadas por el
dueño). Marcadores `[NEEDS CLARIFICATION]` abiertos: ninguno (D41-8 resuelto el 2026-12-05).
Es la primera de dos fases independientes; la segunda es la Fase 42 (panel de detalle de Analítica).

**Numeración:** esta fase toma el 41 y la siguiente el 42. «Págate primero» (era 41) y «Cierre de mes
con puntaje» (era 42) se corren a **43** y **44**. Es la opción (a) del grilling, la recomendada: son
molestias de uso diario y más chicas que lo planeado. *Confirmada por el dueño el 2026-12-05* — si prefiere (b) (usar 43/44 y no tocar lo planeado), basta renombrar esta spec y la de la
Fase 42 y omitir el paso de docs de corrida de numeración.

## Problem Statement

Los montos se escriben como número plano: `15000000`. Para saber si es quince millones o ciento
cincuenta millones hay que contar ceros, en cada formulario donde hay dinero (transacciones, sobres,
CDT, recurrentes, transferencias, presupuestos, cuentas, onboarding, Ajustes). Un cero de más o de
menos se descubre recién después de guardar.

## Solution

Todo campo de dinero muestra el monto con separadores de miles mientras se escribe
(`15.000.000`, `1.234,50`, formato es-CO), como ya lo muestra el resto de la app. Si el formulario ya
conoce la cuenta, el campo lleva el código de la moneda (`COP`/`USD`) como prefijo. Lo que se guarda y
se envía no cambia: el formulario sigue recibiendo el valor limpio (`"15000000"`, `"1234.50"`).

## User Stories

1. Como dueño, quiero ver `15.000.000` mientras tecleo `15000000`, para saber de un vistazo que son
   quince millones.
2. Como dueño, quiero que los puntos de miles aparezcan solos, para no tener que teclearlos.
3. Como dueño, quiero poder escribir la coma como decimal (`1234,5`), porque así escribo en es-CO.
4. Como dueño, quiero poder escribir el punto como decimal (`1234.5`), porque así lo trae el teclado
   numérico o un copiar/pegar, y que `1.5` nunca se convierta en 15.
5. Como dueño, quiero que, si tecleo dos separadores decimales, el segundo se ignore, para no crear
   un monto inválido sin darme cuenta.
6. Como dueño, quiero poder usar decimales también en COP, sin que me los fuercen, para registrar
   centavos cuando existan.
7. Como dueño, quiero que el campo no me deje pasar de 2 decimales ni de 12 dígitos enteros, para que
   coincida con lo que acepta el servidor (`Numeric(14,2)`).
8. Como dueño, quiero ver `COP` o `USD` dentro del campo cuando ya elegí la cuenta, para no dudar en
   qué moneda estoy escribiendo.
9. Como dueño, quiero que el prefijo cambie al cambiar de cuenta, para que siempre coincida con la
   cuenta elegida.
10. Como dueño, quiero que el cursor no salte al final mientras escribo en medio del número, para
    poder corregir un dígito sin reescribir todo.
11. Como dueño, quiero poder borrar con retroceso a través de un separador de miles sin quedarme
    atascado, para poder corregir con naturalidad.
12. Como dueño, quiero que pegar `15000000`, `15.000.000` o `1,234.50` produzca un monto razonable,
    para poder copiar de un extracto.
13. Como dueño, quiero que en el móvil se abra el teclado numérico con decimales, para teclear rápido.
14. Como dueño, quiero que los mensajes de error existentes (monto vacío, no válido, mayor a cero,
    más de 2 decimales) sigan apareciendo igual, para no reaprender el formulario.
15. Como dueño, quiero que el foco automático al campo con error siga funcionando, para corregir
    sin buscar.
16. Como dueño, quiero que editar una transacción existente muestre su monto ya formateado, para
    verlo igual que cuando lo escribí.
17. Como dueño, quiero que dejar el saldo inicial de una cuenta en blanco siga valiendo 0, para no
    cambiar ese flujo.
18. Como dueño, quiero el mismo comportamiento en todos los formularios con dinero, para no tener que
    recordar dónde sí y dónde no.
19. Como dueño, quiero que la tasa de cambio de una transferencia (`4.123,50`) también se vea
    legible, porque tiene el mismo problema de ceros.
20. Como dueño, quiero que un lector de pantalla anuncie el campo con su etiqueta y su error, como
    hoy, para no perder accesibilidad.

## Implementation Decisions

- **D41-1 · Un único componente `AmountInput` reemplaza todos los campos de monto** (D-A5). Es un
  campo de texto controlado que envuelve al `Input` de `components/ui` (hereda label, error, estilos
  y `ref` para el foco automático). Sin versiones parciales: no se formatean "solo algunos" formularios.
- **D41-2 · Contrato de valor limpio** (D-A6). El componente muestra texto formateado pero su `value`
  y su `onChange` entregan el **valor limpio** como string: dígitos, sin separadores de miles, `.` como
  único decimal (`"15000000"`, `"1234.50"`, `""`). Así el estado de cada formulario, `Number(...)` al
  enviar y `validateAmountText` quedan **sin cambios**. `validateAmountText` **no se migra** para
  recibir texto formateado: se valida siempre el valor limpio (resuelve el pendiente 3 del grilling).
  Un valor limpio que no es válido (p. ej. `""`) no rompe el campo.
- **D41-3 · Entrada de decimales** (D-A1, D-A2). *Reemplazada por la Fase 55 (`fase_55_spec.md`): el punto
  tecleado pasa a miles con el tercer dígito.* Se acepta coma o punto como decimal: el **primero**
  que se teclee o pegue en una posición fuera del grupo de miles; los demás separadores se ignoran.
  Los miles los inserta el campo solo, con `.` (es-CO). Máximo 2 decimales y 12 enteros mientras se
  escribe (tope en el campo, igual que el servidor y `validateAmountText`). Decimales siempre
  permitidos, también en COP, y nunca forzados (no se completa `,00`). Un `1.5` tecleado es 1,5.
- **D41-4 · Ambigüedad `1.500` al pegar.** Al **teclear**, un `.` o `,` es siempre decimal (D41-3), así
  que no hay ambigüedad. Al **pegar**, se interpreta con la heurística: si el texto tiene ambos
  separadores, el último es el decimal; si tiene uno solo repetido, es de miles; si tiene uno solo
  seguido de exactamente 3 dígitos (`1.500`, `1,500`) se trata como **miles**; en cualquier otro caso
  es decimal. Se documenta en el componente y se cubre con tests (riesgo principal de D-A6).
- **D41-5 · Cursor.** Al reformatear mientras se escribe, el cursor se conserva respecto de los
  dígitos a su derecha (no salta al final); el retroceso sobre un separador de miles borra el dígito
  anterior. La lógica de mapeo cursor ↔ texto vive en funciones puras para poder probarla.
- **D41-6 · Prefijo de moneda** (D-A3). Prop opcional `currency` (`COP`/`USD`/`EUR`): si el
  formulario conoce la cuenta, se muestra el código como prefijo dentro del campo; si no, sin prefijo.
  No hay línea de ayuda tipo «quince millones» (D-A4).
- **D41-7 · Semántica del campo.** `type="text"` con `inputMode="decimal"` (teclado numérico en
  móvil), `autoComplete="off"`, placeholder y `aria-*` como hoy. Se eliminan `min`/`step`/`max` de
  los `type="number"` (la validación la hace `validateAmountText`). No se aceptan signos (hoy ningún
  campo permite negativos: todos validan > 0 o ≥ 0).
- **D41-8 · Herramienta de tests del frontend** (resuelta con el dueño, 2026-12-05). Se agrega
  **`vitest`** como devDependency, solo para funciones puras de `lib/` (entorno `node`, sin tests de
  componentes) y un script `test` en `frontend/package.json`.
- **D41-9 · Módulo de lógica pura.** El formateo/parseo vive en un módulo de `lib/` (p. ej.
  `lib/amountFormat.ts`) separado del componente: `formatAmountText` (limpio → visible),
  `parseAmountInput` (visible o pegado → limpio, con tope de dígitos) y el mapeo del cursor. El
  componente es una capa fina sobre eso. Es **la** costura de prueba de la fase (una sola).
- **D41-10 · Campos que migran** (19 de los 21 `type="number"` de monto): valor de transacción
  (modal de nueva, captura rápida, modal de edición y el «Valor» inline de `accounts/[id]` y `categories/[id]`), meta del sobre, aportar/retirar de sobre, capital
  y monto de redención del CDT, monto de regla recurrente y "monto real" de una pendiente, monto que
  sale y monto que entra de una transferencia, **tasa de cambio** de la transferencia (misma
  naturaleza: un número con miles y decimales), límite de presupuesto (página de presupuestos), saldo
  inicial de cuenta (alta), ingreso mensual (dashboard, onboarding,
  Ajustes). **No migran**: la «Tasa E.A. (%)» del CDT (porcentaje, 0–100, hasta 4 decimales) y «Meses
  de gasto a cubrir» del sobre (entero 1–60): no son dinero y su `type="number"` es adecuado.
- **D41-11 · Sin cambios de backend ni de contratos.** No cambian schemas, endpoints, `models.py` ni
  `API_REFERENCE.md`/`API_CONTRACT.md`. El backend sigue siendo la fuente de verdad de los cálculos:
  `AmountInput` solo da formato de entrada, no calcula nada financiero.
- **D41-12 · Documentación del componente.** Se agrega `AmountInput` a
  `frontend/docs/COMPONENTS_GUIDE.md` y la regla «todo campo de dinero usa `AmountInput`» a
  `frontend/docs/UI_SYSTEM.md`.

## Testing Decisions

- **Qué es un buen test aquí:** probar comportamiento externo (texto visible ↔ valor limpio, posición
  del cursor), no la estructura interna del componente. Una sola costura: las funciones puras de
  `lib/amountFormat.ts` (D41-9).
- **Casos obligatorios** (D-A6, riesgo principal): tecleo de `1,5` / `1.5` / `1.500` (decimal, no miles);
  pegado de `1.500`, `1,500`, `1.500,25`, `1,500.25`, `15000000`; segundo separador decimal ignorado;
  tope de 2 decimales y 12 enteros; vacío y solo `,`; agrupación de miles al insertar y al borrar en
  medio; el valor limpio resultante pasa `validateAmountText` con los mismos mensajes de hoy.
- **Prior art:** no hay tests de frontend previos. Sí hay un precedente de pruebas de lógica pura en
  backend (`app/core/periods.py` con `ahora` inyectado, ver Fase 34). Se sigue el mismo espíritu:
  funciones puras, sin DOM. La suite de backend (`pytest`) no se ve afectada.
- **Verificación manual** (paso 9): recorrer los 19 campos migrados (tecleo, pegado, edición de un monto
  existente, cambio de cuenta y de prefijo, foco automático al error, saldo inicial en blanco,
  teclado móvil) en el servidor de dev, no en producción.
- Gates: `pnpm lint`, `pnpm format:check` y `pnpm build` (no hay typecheck dedicado).

## Out of Scope

- Línea de ayuda en palabras («quince millones») — D-A4, posible mejora futura.
- Formatear montos en otras monedas con convenciones propias (USD con `,` de miles): el campo usa
  siempre es-CO; no depende de la moneda de la cuenta.
- Montos negativos, signos o expresiones (`15M`, `15k`).
- El porcentaje (tasa E.A.) y los meses del sobre.
- El panel de detalle de Analítica: es la **Fase 42**, que ya nace usando este campo.
- Cambios de backend, schemas o contratos de API.

## Further Notes

- La Fase 42 (panel de detalle) depende de que esta quede mergeada solo en la medida en que su
  eventual campo de monto (ninguno previsto) use el componente; son PRs independientes (D-E1).
- Riesgo operativo bajo: es solo frontend y no toca datos; revertir es revertir el PR.

## Decisiones resueltas con el usuario (2026-12-05)

Las tomadas en el `/grilling` del 2026-12-05: D-A1 → D41-3; D-A2 → D41-3; D-A3 → D41-6; D-A4 → D41-6;
D-A5 → D41-1/D41-10; D-A6 → D41-2; D-E1 → numeración 41/42 y orden «primero `AmountInput`».
Confirmadas el 2026-12-05: vitest (D41-8) y numeración 41/42. Resueltas por el agente al redactar (a confirmar con el dueño en `/analyze-spec`): validación siempre
sobre el valor limpio sin migrar `validateAmountText` (D41-2), heurística de pegado (D41-4), la tasa de
cambio de transferencia sí migra y la tasa E.A./meses no (D41-10), numeración (arriba).

## Orden de ejecución

1. [verif] Resolver D41-8 (runner de tests). Si (a): `pnpm add -D vitest` + script `test` en
   `frontend/package.json`. Depende de: —
2. [frontend] `lib/amountFormat.ts` + sus tests unitarios (funciones puras: formateo, parseo, pegado,
   cursor, tope) — D41-2, D41-3, D41-4, D41-5, D41-9. Depende de: 1
3. [frontend] `components/ui/AmountInput.tsx` (envuelve `Input`, valor limpio, cursor, prefijo
   `currency`, `inputMode`) — D41-1, D41-2, D41-6, D41-7. Depende de: 2
4. [frontend] [P] Migrar formularios de transacciones: `TransactionModal`, `TransactionCaptureForm`,
   `EditTransactionModal` — D41-10. Depende de: 3
5. [frontend] [P] Migrar sobres, CDT y recurrentes: `FundFormModal` (meta), `FundMovementModal`,
   `CdtFormModal` (capital), `CdtRedeemModal`, `RecurringFormModal`, `PendingRecurringSection` —
   D41-10. Depende de: 3
6. [frontend] [P] Migrar transferencias, presupuestos y cuentas: `TransferModal` (montos y tasa),
   `budgets/page.tsx`, `categories/[id]/page.tsx` («Valor» de transacción), `accounts/page.tsx` (saldo inicial),
   `accounts/[id]/page.tsx` («Valor» de transacción) —
   D41-10. Depende de: 3
7. [frontend] [P] Migrar ingreso mensual: `(dashboard)/page.tsx`, `OnboardingIncomeStep`,
   `settings/page.tsx` — D41-10. Depende de: 3
8. [docs] `frontend/docs/COMPONENTS_GUIDE.md` y `UI_SYSTEM.md`; corrida de numeración en
   `docs/ROADMAP.md` y `docs/VISION_FINANZAS_RESPONSABLES.md` (Págate primero → 43, Cierre de mes → 44) —
   D41-12, numeración. Depende de: 3
9. [verif] `/run-tests` (+ `pnpm build`) y recorrido manual de los 19 campos en el stack de dev — todas
   las decisiones. Depende de: 4, 5, 6, 7, 8

## Desviaciones registradas al cerrar (2026-12-05)

- **Quitado `max={balance}`** del campo «Retirar» de `FundMovementModal` (D41-7: sin `max`). El tope sigue en
  `handleSubmit`, que ya comparaba `Number(amount) > balance` con su mensaje.
- **Tasa de cambio de transferencia**: antes `step="any"`; ahora `AmountInput` tiene la prop `maxDecimals` (por defecto 2) y
  la tasa usa 6, igual que su validación y el backend (`decimal_places=6`). Sin prefijo de moneda (la etiqueta ya la dice).
- **Etiqueta y prefijo repiten la moneda** («Monto (COP)» y el prefijo `COP`): no se tocaron los textos de las etiquetas.
- **Pegado y tecleo sobre una selección** (hallazgo del `/code-review`): el pegado ya no se detecta por la diferencia de
  longitud; `AmountInput` tiene `onPaste` y `applyAmountPaste` usa la selección real, y un `.` tecleado sobre una selección
  cuenta como decimal.
- **Lockfile**: `pnpm-lock.yaml` se regeneró desde el de `main` con pnpm 10 y `minimumReleaseAge` para que agregar vitest
  no reescriba el formato ni resuelva `tinyexec@1.5.0` (publicada el mismo día).
