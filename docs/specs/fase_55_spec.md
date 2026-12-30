# Fase 55 — Decimales y miles al teclear

> **Estado:** aprobada por el dueño (2026-12-30, ticket `.scratch/qa-2026-12-29/issues/03-decimales.md`).
> **Rama:** `fase-55-decimales`. Solo frontend, sin migración. Reemplaza D41-3 de la Fase 41.

## Problema

El campo de monto muestra los miles con punto, pero un punto tecleado siempre es decimal. Teclear `4.000` como tasa guarda 4
pesos por dólar, y `1.500.000` como monto guarda 1,50. Además, pegar `$50.000,00.` (un monto que cierra una frase) guarda
5.000.000 (QA-059).

## Decisiones del dueño

- **D55-1 — Coma.** Es siempre decimal. Con coma, los dígitos que pasan del tope de decimales se siguen ignorando.
- **D55-2 — Punto.** Es decimal mientras tenga uno o dos dígitos detrás (`1.5` y `1.50` son 1,5). Al teclear el tercero pasa a
  miles y el campo lo muestra al instante: `1.500` → 1500, `1.500.000` → 1500000. Vale también para la tasa: `4.000` → 4000.
- **D55-3 — Cero.** `0.500` nunca son miles.
- **D55-4 — Pegar.** Se ignoran los separadores sueltos del principio y del final.

## Decisiones del agente

- **D55-5 — Qué separador se tecleó.** El campo muestra `1,5` en los dos casos, así que `applyAmountInput` recibe y devuelve una
  memoria del punto, que guarda `AmountInput`. Se pierde al pegar, al cambiar el valor desde afuera o al borrar el decimal.
- **D55-6 — Cuatro o más enteros sin separar.** En los montos, `1500.000` son miles: solo admiten dos decimales. En la tasa, que
  admite seis, `4000.125` es decimal. *(Recomendación del ticket.)*
- **D55-7 — Tasa con varios puntos.** Si un punto ya resultó ser de miles, el siguiente también lo es: `1.500.000` son 1500000
  aunque haya cuatro enteros delante. Sin esto, D55-6 lo leería como 1500. Se olvida cuando ya no queda
  ningún punto de miles a la vista: reescribir `4.000` como `4125.505` da 4125,505.
- **D55-8 — Borrar después de convertir.** Se queda en miles: `1.500` menos un dígito es `150`. *(Recomendación del ticket.)*
- **D55-9 — Solo cuenta un dígito tecleado en los decimales.** Y al final: corregir la parte entera o
  un decimal en medio no convierte nada (`12.50` corregido a `12.75` sigue siendo 12,75).
- **D55-10 — Tope de 12 enteros.** Si al convertir se pasara del tope, el tercer dígito se ignora: es mejor que perder cifras.
- **D55-11 — "Suelto" al principio.** Un punto o coma pegado a la primera cifra se conserva si es el único separador (`.50` y
  `$.50` son 0,50). Es suelto si va tras una letra o separado de la cifra: `Rs.500` y `COP. 500` son 500.

Se mantienen el cursor (D41-5), los topes y el resto de la regla de pegado (D41-4).

## Pruebas

- `lib/amountFormat.test.ts`: cada decisión, el cursor tras convertir y las regresiones de la Fase 41.
- `components/ui/AmountInput.test.tsx`: la memoria del punto en el componente real.
- `components/modals/TransferModal.test.tsx`: teclear la tasa `4.000` envía 4000.
- Navegador: monto y tasa en dev. La tecla decimal en un teléfono real queda para el dueño.

## Orden de ejecución

1. `[frontend]` `lib/amountFormat.ts` y sus tests (D55-1 a D55-11). Depende de: —
2. `[frontend]` `components/ui/AmountInput.tsx` y sus tests (D55-5). Depende de: 1
3. `[docs]` Nota en `fase_41_spec.md`, `COMPONENTS_GUIDE.md`, `hechos-por-fase.md`, changelog, TODO y ticket. Depende de: 2
4. `[verif]` Navegador, `/run-tests`, revisión y `/analyze-spec 55 cierre`. Depende de: 2, 3

## Fuera de alcance

Formatear con la convención de otras monedas, y los campos que no son dinero (tasa E.A. del CDT, meses del sobre).
