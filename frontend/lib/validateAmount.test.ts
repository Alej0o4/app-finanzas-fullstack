import { describe, expect, it } from 'vitest';
import { validateAmountText } from './validateAmount';

describe('validateAmountText', () => {
  it.each(['1', '0.01', ' 25.50 ', '999999999999.99'])('acepta %j', (valor) => {
    expect(validateAmountText(valor)).toBeNull();
  });

  it('el vacío es error salvo que se permita', () => {
    expect(validateAmountText('   ')).toBe('Ingresa un monto.');
    expect(validateAmountText('', { allowEmpty: true })).toBeNull();
  });

  it.each(['abc', '1,5', '1.', '.5', '1e3', '+1'])('rechaza %j por no numérico', (valor) => {
    expect(validateAmountText(valor)).toBe('Ingresa un monto válido.');
  });

  it('cuenta los decimales que se escribieron, aunque sean ceros', () => {
    expect(validateAmountText('1.230')).toBe('El monto no puede tener más de 2 decimales.');
  });

  it('limita a 12 dígitos enteros', () => {
    expect(validateAmountText('1000000000000')).toBe(
      'El monto no puede tener más de 12 dígitos enteros.'
    );
  });

  it('exige mayor a cero por defecto', () => {
    expect(validateAmountText('0')).toBe('Ingresa un monto mayor a cero.');
    expect(validateAmountText('-5')).toBe('Ingresa un monto mayor a cero.');
  });

  it('con allowZero acepta 0 y rechaza negativos', () => {
    expect(validateAmountText('0', { allowZero: true })).toBeNull();
    expect(validateAmountText('-0.01', { allowZero: true })).toBe(
      'El monto no puede ser negativo.'
    );
  });
});
