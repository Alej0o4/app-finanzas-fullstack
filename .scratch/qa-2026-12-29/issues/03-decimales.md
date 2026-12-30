# 03 — Decimales y miles (Fase 55)

Status: resolved
Flujo: completo, con spec corta (`docs/specs/fase_55_spec.md`): reemplaza D41-3 de la Fase 41. Solo frontend.
Hallazgos: decisión 1, QA-059.

## Ya decidido con el dueño (2026-12-30)

- La coma es siempre decimal.
- El punto tecleado es decimal mientras tenga uno o dos dígitos detrás: `1.5` y `1.50` son 1,5.
- Al teclear el tercer dígito tras el punto, pasa a miles: `1.500` → 1500, `4.000` → 4000, `1.500.000` → 1500000. El campo
  muestra el cambio al instante.
- `0.500` nunca se lee como miles.
- La regla vale también para la tasa de una transferencia. `TransferModal` solo la ofrece en pares con COP ("COP por 1
  USD"), así que no hace falta una excepción para USD/EUR.
- QA-059: al pegar, se ignoran los separadores sueltos del principio y del final (`$50.000,00.` → 50000).

## Por resolver en la spec

- **Recordar qué separador se tecleó.** El campo muestra `1,5` tanto para `1.5` como para `1,5`, y la función solo recibe el
  texto anterior y el nuevo. Con coma, el tercer decimal se sigue ignorando; con punto, convierte a miles.
- **Punto tras cuatro o más enteros sin separar (`1500.000`).** Recomendación: miles en los montos, que solo admiten dos
  decimales. En la tasa, que admite seis (`maxDecimals={6}`), decimal: `4000.125` es una tasa válida.
- **Borrar un dígito después de convertir a miles.** Recomendación: se queda en miles.
- Cursor y tope de 12 enteros: se mantienen D41-5 y D41-3.

## Dónde

`frontend/lib/amountFormat.ts` (`applyAmountInput`, `interpretPasted`), `frontend/components/ui/AmountInput.tsx` y
`frontend/lib/amountFormat.test.ts`, que hoy afirma la regla vieja. La regla de pegado (D41-4) no cambia salvo QA-059.

## Tests

`frontend/lib/qa_estado.test.ts` completo y, en `frontend/components/qa_fase4.test.tsx`, "teclear la tasa `4.000`…". El
informe marca los de `1.500` y `4.000` como decisión documentada; con esta fase deben pasar.

## Docs

Nota en `docs/specs/fase_41_spec.md` de que D41-3 quedó reemplazada, y los docs del frontend que describan el campo.
