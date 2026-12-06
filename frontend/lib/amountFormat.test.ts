import { describe, expect, it } from 'vitest';

import {
  applyAmountInput,
  applyAmountPaste,
  cleanToDisplay,
  displayToClean,
  interpretPasted,
} from './amountFormat';
import { validateAmountText } from './validateAmount';

/** Simula teclear `char` al final del texto visible actual. */
function type(previous: string, char: string) {
  return applyAmountInput(previous, previous + char, previous.length + char.length);
}

/** Simula teclear una secuencia de caracteres, uno a uno, desde vacío. */
function typeAll(text: string) {
  let display = '';
  let clean = '';
  for (const char of text) {
    const result = type(display, char);
    display = result.display;
    clean = result.clean;
  }
  return { display, clean };
}

/** Simula pegar `pasted` en `previous` con el cursor en `at`. */
function paste(previous: string, pasted: string, at = previous.length) {
  const next = previous.slice(0, at) + pasted + previous.slice(at);
  return applyAmountInput(previous, next, at + pasted.length);
}

describe('cleanToDisplay / displayToClean', () => {
  it('formatea el valor limpio con miles y coma decimal', () => {
    expect(cleanToDisplay('15000000')).toBe('15.000.000');
    expect(cleanToDisplay('1234.50')).toBe('1.234,50');
    expect(cleanToDisplay('0.5')).toBe('0,5');
    expect(cleanToDisplay('')).toBe('');
  });

  it('vuelve al valor limpio sin dejar un decimal colgado', () => {
    expect(displayToClean('15.000.000')).toBe('15000000');
    expect(displayToClean('1.234,50')).toBe('1234.50');
    expect(displayToClean('12,')).toBe('12');
    expect(displayToClean(',')).toBe('');
    expect(displayToClean('')).toBe('');
  });
});

describe('tecleo: el separador es siempre decimal', () => {
  it('1,5 / 1.5 son uno coma cinco', () => {
    expect(typeAll('1,5')).toEqual({ display: '1,5', clean: '1.5' });
    expect(typeAll('1.5')).toEqual({ display: '1,5', clean: '1.5' });
  });

  it('1.500 tecleado es 1,500 -> 1,50 (tope de 2 decimales), no mil quinientos', () => {
    expect(typeAll('1.500')).toEqual({ display: '1,50', clean: '1.50' });
  });

  it('agrupa miles al teclear', () => {
    expect(typeAll('15000000')).toEqual({ display: '15.000.000', clean: '15000000' });
    expect(typeAll('1234,5')).toEqual({ display: '1.234,5', clean: '1234.5' });
  });

  it('el segundo separador decimal se ignora', () => {
    expect(typeAll('1,5,3')).toEqual({ display: '1,53', clean: '1.53' });
    expect(typeAll('1.5.3')).toEqual({ display: '1,53', clean: '1.53' });
    expect(typeAll('1,5.')).toEqual({ display: '1,5', clean: '1.5' });
  });

  it('limita a 2 decimales y 12 enteros', () => {
    expect(typeAll('1,2345').clean).toBe('1.23');
    expect(typeAll('1234567890123').clean).toBe('123456789012');
    expect(typeAll('123456789012').display).toBe('123.456.789.012');
  });

  it('vacío y solo coma', () => {
    expect(applyAmountInput('1', '', 0)).toMatchObject({ display: '', clean: '' });
    expect(typeAll(',')).toEqual({ display: '0,', clean: '' });
    expect(typeAll(',5')).toEqual({ display: '0,5', clean: '0.5' });
  });

  it('descarta letras y ceros a la izquierda', () => {
    expect(typeAll('12a')).toEqual({ display: '12', clean: '12' });
    expect(typeAll('007').display).toBe('7');
    expect(typeAll('0').display).toBe('0');
  });
});

describe('pegado (D41-4)', () => {
  it('interpretPasted', () => {
    expect(interpretPasted('1.500')).toBe('1500');
    expect(interpretPasted('1,500')).toBe('1500');
    expect(interpretPasted('1.500,25')).toBe('1500,25');
    expect(interpretPasted('1,500.25')).toBe('1500,25');
    expect(interpretPasted('15000000')).toBe('15000000');
    expect(interpretPasted('15.000.000')).toBe('15000000');
    expect(interpretPasted('1.5')).toBe('1,5');
    expect(interpretPasted('0.500')).toBe('0,500');
    expect(interpretPasted('$ 1.234,50 COP')).toBe('1234,50');
  });

  it('pegar en un campo vacío', () => {
    expect(paste('', '1.500').clean).toBe('1500');
    expect(paste('', '1,500').clean).toBe('1500');
    expect(paste('', '1.500,25')).toMatchObject({ display: '1.500,25', clean: '1500.25' });
    expect(paste('', '1,500.25').clean).toBe('1500.25');
    expect(paste('', '15000000')).toMatchObject({ display: '15.000.000', clean: '15000000' });
  });

  it('respeta los topes al pegar', () => {
    expect(paste('', '1234567890123456').clean).toBe('123456789012');
    expect(paste('', '1,23456').clean).toBe('1.23');
  });
});

describe('edición en medio y cursor', () => {
  it('insertar en medio reagrupa y deja el cursor tras el dígito', () => {
    // "1.234" con cursor tras el "1"; se teclea "9" -> "19.234"
    const result = applyAmountInput('1.234', '19.234', 2);
    expect(result.display).toBe('19.234');
    expect(result.clean).toBe('19234');
    expect(result.caret).toBe(2);
  });

  it('insertar un dígito que crea un nuevo grupo de miles mantiene el cursor', () => {
    // "999.999" -> teclear "1" al inicio -> "1.999.999"; cursor tras el "1"
    const result = applyAmountInput('999.999', '1999.999', 1);
    expect(result.display).toBe('1.999.999');
    expect(result.caret).toBe(1);
  });

  it('borrar un dígito en medio reagrupa', () => {
    // "1.234.567", borrar el "3" (cursor queda en 3 tras borrar) -> "1.24.567" -> "124.567"
    const result = applyAmountInput('1.234.567', '1.24.567', 3);
    expect(result.display).toBe('124.567');
    expect(result.clean).toBe('124567');
    expect(result.caret).toBe(2);
  });

  it('retroceso sobre el punto de miles borra el dígito anterior', () => {
    // "1.234", cursor tras el "." (pos 2); retroceso borra el "." -> "1234", caret 1
    const result = applyAmountInput('1.234', '1234', 1);
    expect(result.display).toBe('234');
    expect(result.clean).toBe('234');
    expect(result.caret).toBe(0);
  });

  it('retroceso sobre el punto con más dígitos a la izquierda', () => {
    // "12.345", retroceso tras el "." -> borra el "2": "1.345" -> "1.345"
    const result = applyAmountInput('12.345', '12345', 2);
    expect(result.display).toBe('1.345');
    expect(result.clean).toBe('1345');
    expect(result.caret).toBe(1);
  });

  it('teclear la coma en medio corta la parte entera como decimal', () => {
    // "1.234" con cursor tras el "1", se teclea "," -> "1,234" -> "1,23"
    const result = applyAmountInput('1.234', '1,.234', 2);
    expect(result.display).toBe('1,23');
    expect(result.clean).toBe('1.23');
  });

  it('el cursor en la coma recién tecleada queda después de ella', () => {
    const result = type('12', ',');
    expect(result.display).toBe('12,');
    expect(result.caret).toBe(3);
  });
});

describe('el valor limpio pasa validateAmountText', () => {
  it('valores normales son válidos', () => {
    for (const text of ['15000000', '1234.50', '0.5', '123456789012']) {
      expect(validateAmountText(text)).toBeNull();
    }
  });

  it('vacío conserva los mensajes de hoy', () => {
    expect(validateAmountText(typeAll(',').clean)).toBe('Ingresa un monto.');
    expect(validateAmountText('', { allowEmpty: true })).toBeNull();
  });

  it('cero conserva su mensaje', () => {
    expect(validateAmountText(typeAll('0').clean)).toBe('Ingresa un monto mayor a cero.');
    expect(validateAmountText(typeAll('0').clean, { allowZero: true })).toBeNull();
  });
});

describe('pegado y tecleo sobre una selección', () => {
  it('pegar 12345 sobre los 3 últimos dígitos de 1.000', () => {
    const result = applyAmountPaste('1.000', 2, 5, '12345');
    expect(result.display).toBe('112.345');
    expect(result.clean).toBe('112345');
  });

  it('teclear "." sobre ",50" seleccionado deja un decimal', () => {
    // `1,50` con ",50" seleccionado; el navegador deja "1." y el cursor en 2
    const result = applyAmountInput('1,50', '1.', 2, { typed: '.' });
    expect(result.display).toBe('1,');
    expect(result.clean).toBe('1');
    expect(result.caret).toBe(2);
  });

  it('Ctrl+A y pegar 1,234.56 o 1.500', () => {
    expect(applyAmountPaste('99.999', 0, 6, '1,234.56')).toMatchObject({
      display: '1.234,56',
      clean: '1234.56',
    });
    expect(applyAmountPaste('99.999,50', 0, 9, '1.500')).toMatchObject({
      display: '1.500',
      clean: '1500',
    });
  });

  it('un carácter tecleado sobre una selección larga no se trata como pegado', () => {
    // "15.000.000" con todo seleccionado, se teclea "7"
    expect(applyAmountInput('15.000.000', '7', 1, { typed: '7' }).display).toBe('7');
  });
});

describe('maxDecimals configurable', () => {
  it('tecleo con 6 decimales', () => {
    let display = '';
    for (const char of '4123,123456') {
      display = applyAmountInput(display, display + char, display.length + 1, {
        maxDecimals: 6,
        typed: char,
      }).display;
    }
    expect(display).toBe('4.123,123456');
  });

  it('un valor de 7 decimales se recorta a 6', () => {
    expect(applyAmountPaste('', 0, 0, '0,1234567', 6).clean).toBe('0.123456');
  });

  it('pegado con 6 decimales', () => {
    expect(applyAmountPaste('', 0, 0, '4.123,654321', 6).clean).toBe('4123.654321');
  });
});
