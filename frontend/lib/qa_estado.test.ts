// QA (área 5): montos. Cada assert expresa lo que el usuario quiso escribir.
import { describe, expect, it } from 'vitest';
import { applyAmountInput, applyAmountPaste, interpretPasted } from './amountFormat';

/** Teclea carácter a carácter, como AmountInput. */
function teclear(texto: string, maxDecimals?: number) {
  let display = '';
  let clean = '';
  for (const c of texto) {
    const r = applyAmountInput(display, display + c, display.length + 1, { typed: c, maxDecimals });
    ({ display, clean } = r);
  }
  return clean;
}
const pegar = (t: string) => applyAmountPaste('', 0, 0, t).clean;

describe('pegar', () => {
  it.each([
    ['1.234,56', '1234.56'],
    ['1,234.56', '1234.56'],
    ['$ 1.500.000', '1500000'],
    ['$\u00a01.500.000', '1500000'],
    ['1\u202f500\u202f000', '1500000'],
    ['1.500', '1500'],
    ['1,5', '1.5'],
    ['12.50', '12.50'],
  ])('%j -> %s', (entrada, esperado) => expect(pegar(entrada)).toBe(esperado));

  it('monto al final de una frase: "$50.000,00." no se multiplica por 100', () => {
    console.log('interpretPasted:', interpretPasted('$50.000,00.'));
    expect(Number(pegar('$50.000,00.'))).toBe(50000);
  });
});

describe('teclear (D41-3: decisión documentada; muestra la consecuencia)', () => {
  it('"1.500" tecleado', () => expect(Number(teclear('1.500'))).toBe(1500));
  it('tasa "4.000" tecleada (6 decimales)', () => expect(Number(teclear('4.000', 6))).toBe(4000));
});
