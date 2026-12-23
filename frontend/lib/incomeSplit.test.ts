import { describe, expect, it } from 'vitest';
import { splitTotals } from './incomeSplit';

describe('splitTotals', () => {
  it('suma sin error de punto flotante', () => {
    expect(splitTotals('0.30', ['0.10', '0.20'])).toEqual({ assigned: 0.3, left: 0 });
  });

  it('ignora los campos vacíos y acepta el ingreso como string o número', () => {
    expect(splitTotals('1000.00', ['', '250'])).toEqual({ assigned: 250, left: 750 });
    expect(splitTotals(1000, [])).toEqual({ assigned: 0, left: 1000 });
  });

  it('da un restante negativo si se pasa del ingreso', () => {
    expect(splitTotals('100.00', ['60', '40.01'])).toEqual({ assigned: 100.01, left: -0.01 });
  });
});
