import { describe, expect, it } from 'vitest';
import {
  CHART_PREFS_KEY,
  chartPrefsToApply,
  normalizeChartPref,
  readChartPrefs,
  sanitizeChartPrefs,
  updateChartPrefs,
} from './chartPrefs';

/** Almacenamiento en memoria con la forma mínima que usa el módulo. */
function memoryStorage(initial?: string) {
  let value: string | null = initial ?? null;
  return {
    getItem: (key: string) => (key === CHART_PREFS_KEY ? value : null),
    setItem: (key: string, next: string) => {
      if (key === CHART_PREFS_KEY) value = next;
    },
    raw: () => value,
  };
}

const throwingStorage = {
  getItem: () => {
    throw new Error('bloqueado');
  },
  setItem: () => {
    throw new Error('bloqueado');
  },
};

const url = (query: string) => new URLSearchParams(query);

describe('chartPrefsToApply', () => {
  const all = { type: 'income', neto: 'true', reference: 'income-total', series: 'expense' };

  it('URL vacía + preferencia completa → aplica los cuatro no-default', () => {
    expect(chartPrefsToApply(url(''), all)).toEqual(all);
  });

  it('una clave presente en la URL no se pisa; las demás sí', () => {
    expect(chartPrefsToApply(url('reference=expense-total'), all)).toEqual({
      type: 'income',
      neto: 'true',
      series: 'expense',
    });
  });

  it('una preferencia igual al default no se escribe', () => {
    expect(
      chartPrefsToApply(url(''), {
        type: 'expense',
        neto: 'false',
        reference: 'expense-total',
        series: 'both',
      })
    ).toEqual({});
  });

  it('sin preferencia no escribe nada', () => {
    expect(chartPrefsToApply(url(''), {})).toEqual({});
  });

  it('con `detalle` en la URL no restaura nada aunque haya preferencia', () => {
    expect(chartPrefsToApply(url('detalle=cat:5'), all)).toEqual({});
  });

  it('otros parámetros (período, cuenta) no impiden restaurar', () => {
    expect(
      chartPrefsToApply(url('period=week&account=3&currency=USD'), { type: 'income' })
    ).toEqual({ type: 'income' });
  });
});

describe('sanitizeChartPrefs', () => {
  it('descarta por clave lo que no está en la whitelist sin afectar lo válido', () => {
    expect(
      sanitizeChartPrefs({ type: 'basura', neto: 'true', reference: 42, series: 'income', x: 'y' })
    ).toEqual({ neto: 'true', series: 'income' });
  });

  it.each([null, undefined, 'texto', 7, [], [1, 2]])('%j → {}', (raw) => {
    expect(sanitizeChartPrefs(raw)).toEqual({});
  });
});

describe('readChartPrefs', () => {
  it('lee y valida lo guardado', () => {
    const storage = memoryStorage(JSON.stringify({ type: 'income', series: 'nope' }));
    expect(readChartPrefs(storage)).toEqual({ type: 'income' });
  });

  it('JSON corrupto → sin preferencia', () => {
    expect(readChartPrefs(memoryStorage('{no es json'))).toEqual({});
  });

  it('sin almacenamiento o almacenamiento que lanza → sin preferencia', () => {
    expect(readChartPrefs(null)).toEqual({});
    expect(readChartPrefs(throwingStorage)).toEqual({});
  });
});

describe('updateChartPrefs', () => {
  it('un cambio conserva los otros ajustes', () => {
    const storage = memoryStorage(JSON.stringify({ type: 'income', neto: 'true' }));
    const next = updateChartPrefs(storage, { reference: 'income-total' });
    expect(next).toEqual({ type: 'income', neto: 'true', reference: 'income-total' });
    expect(JSON.parse(storage.raw() as string)).toEqual(next);
  });

  it('elegir el valor por defecto también se guarda (no borra la clave)', () => {
    const storage = memoryStorage(JSON.stringify({ type: 'income' }));
    updateChartPrefs(storage, { type: 'expense' });
    expect(JSON.parse(storage.raw() as string)).toEqual({ type: 'expense' });
  });

  it('preferencia previa corrupta + cambio → se reescribe limpia', () => {
    const storage = memoryStorage('{no es json');
    expect(updateChartPrefs(storage, { series: 'income' })).toEqual({ series: 'income' });
    expect(JSON.parse(storage.raw() as string)).toEqual({ series: 'income' });
  });

  it('un valor inválido en el cambio se descarta', () => {
    const storage = memoryStorage();
    expect(updateChartPrefs(storage, { type: 'otro' })).toEqual({});
  });

  it('un almacenamiento que lanza no propaga el error', () => {
    expect(() => updateChartPrefs(throwingStorage, { type: 'income' })).not.toThrow();
    expect(() => updateChartPrefs(null, { type: 'income' })).not.toThrow();
  });
});

describe('normalizeChartPref', () => {
  it('devuelve el valor si es válido y el default si no', () => {
    expect(normalizeChartPref('reference', 'income-total')).toBe('income-total');
    expect(normalizeChartPref('reference', 'x')).toBe('expense-total');
    expect(normalizeChartPref('neto', 'true')).toBe('true');
    expect(normalizeChartPref('series', '')).toBe('both');
  });
});
