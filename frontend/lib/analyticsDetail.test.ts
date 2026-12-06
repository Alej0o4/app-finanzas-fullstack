import { describe, expect, it } from 'vitest';
import {
  clipBucketRange,
  detalleCloseAction,
  isDetalleStale,
  parseDetalleParam,
  serializeDetalleParam,
  transactionsHref,
  validateDetalleParam,
} from './analyticsDetail';

describe('parseDetalleParam', () => {
  it('parsea una categoría', () => {
    expect(parseDetalleParam('cat:12')).toEqual({ kind: 'category', categoryId: 12 });
  });

  it('parsea una barra de día y una de mes', () => {
    expect(parseDetalleParam('bucket:2026-12-05')).toEqual({
      kind: 'bucket',
      label: '2026-12-05',
    });
    expect(parseDetalleParam('bucket:2026-12')).toEqual({ kind: 'bucket', label: '2026-12' });
  });

  it.each([
    '',
    'cat',
    'cat:',
    'cat:abc',
    'cat:0',
    'cat:-3',
    'cat:1.5',
    'cat:12345678901',
    'bucket:',
    'bucket:2026',
    'bucket:2026-13',
    'bucket:2026-00',
    'bucket:2026-02-30',
    'bucket:2026-12-5',
    'cuenta:3',
    'cat:1:2',
  ])('trata %j como ausente', (raw) => {
    expect(parseDetalleParam(raw)).toBeNull();
  });

  it('acepta null y undefined', () => {
    expect(parseDetalleParam(null)).toBeNull();
    expect(parseDetalleParam(undefined)).toBeNull();
  });

  it('acepta el 29 de febrero solo en año bisiesto', () => {
    expect(parseDetalleParam('bucket:2028-02-29')).not.toBeNull();
    expect(parseDetalleParam('bucket:2026-02-29')).toBeNull();
  });
});

describe('serializeDetalleParam / validateDetalleParam', () => {
  it('serializa y reparsea sin pérdida', () => {
    for (const raw of ['cat:7', 'bucket:2026-12-05', 'bucket:2026-12']) {
      const parsed = parseDetalleParam(raw)!;
      expect(serializeDetalleParam(parsed)).toBe(raw);
    }
  });

  it('devuelve el valor canónico o vacío', () => {
    expect(validateDetalleParam('cat:7')).toBe('cat:7');
    expect(validateDetalleParam('cat:abc')).toBe('');
    expect(validateDetalleParam('')).toBe('');
  });
});

describe('clipBucketRange', () => {
  it('un día es su propio rango', () => {
    expect(clipBucketRange('2026-12-05', '2026-12-01', '2026-12-31')).toEqual({
      start: '2026-12-05',
      end: '2026-12-05',
    });
  });

  it('un mes completo dentro del rango no se recorta', () => {
    expect(clipBucketRange('2026-03', '2026-01-01', '2026-12-31')).toEqual({
      start: '2026-03-01',
      end: '2026-03-31',
    });
  });

  it('febrero respeta el último día real', () => {
    expect(clipBucketRange('2028-02', '2028-01-01', '2028-12-31').end).toBe('2028-02-29');
  });

  it('recorta el primer mes a medias al inicio del rango', () => {
    expect(clipBucketRange('2026-01', '2026-01-15', '2026-06-30')).toEqual({
      start: '2026-01-15',
      end: '2026-01-31',
    });
  });

  it('recorta el último mes a medias al fin del rango', () => {
    expect(clipBucketRange('2026-06', '2026-01-01', '2026-06-10')).toEqual({
      start: '2026-06-01',
      end: '2026-06-10',
    });
  });

  it('recorta ambos extremos si el rango cae dentro de un mismo mes', () => {
    expect(clipBucketRange('2026-06', '2026-06-05', '2026-06-20')).toEqual({
      start: '2026-06-05',
      end: '2026-06-20',
    });
  });

  it('tolera extremos con hora (toma solo el día)', () => {
    expect(clipBucketRange('2026-01', '2026-01-15T00:00:00', '2026-06-30T00:00:00').start).toBe(
      '2026-01-15'
    );
  });
});

describe('detalleCloseAction', () => {
  it('back solo con el marcador de este montaje', () => {
    expect(detalleCloseAction({ oikosDetalle: 'abc' }, 'abc')).toBe('back');
  });

  it('replace con el marcador de otro montaje (recarga o volver a la página)', () => {
    expect(detalleCloseAction({ oikosDetalle: 'otro' }, 'abc')).toBe('replace');
    expect(detalleCloseAction({ oikosDetalle: true }, 'abc')).toBe('replace');
  });

  it('replace sin marcador o sin history.state', () => {
    expect(detalleCloseAction({}, 'abc')).toBe('replace');
    expect(detalleCloseAction(null, 'abc')).toBe('replace');
    expect(detalleCloseAction(undefined, 'abc')).toBe('replace');
  });
});

describe('transactionsHref', () => {
  it('arma el filtro de categoría con rango y cuenta', () => {
    expect(
      transactionsHref({
        start: '2026-12-01',
        end: '2026-12-31',
        categoryId: 4,
        accountFilter: '9',
      })
    ).toBe('/transactions?start=2026-12-01&end=2026-12-31&preset=custom&category=4&account=9');
  });

  it('omite categoría y cuenta cuando no aplican', () => {
    expect(transactionsHref({ start: '2026-12-05', end: '2026-12-05', accountFilter: 'all' })).toBe(
      '/transactions?start=2026-12-05&end=2026-12-05&preset=custom'
    );
  });
});

describe('isDetalleStale', () => {
  const cat = { kind: 'category', categoryId: 3 } as const;
  const bar = { kind: 'bucket', label: '2026-12-05' } as const;

  it('nunca es obsoleto mientras los datos no cargaron', () => {
    expect(isDetalleStale(cat, { categoryIds: undefined, buckets: [] })).toBe(false);
    expect(isDetalleStale(bar, { categoryIds: [], buckets: undefined })).toBe(false);
  });

  it('una categoría presente en la dona no es obsoleta', () => {
    expect(isDetalleStale(cat, { categoryIds: [1, 3], buckets: undefined })).toBe(false);
  });

  it('una categoría ausente de la dona cargada es obsoleta', () => {
    expect(isDetalleStale(cat, { categoryIds: [1, 2], buckets: undefined })).toBe(true);
    expect(isDetalleStale(cat, { categoryIds: [], buckets: undefined })).toBe(true);
  });

  it('una barra con datos no es obsoleta (aunque lleguen como string)', () => {
    const buckets = [{ date_label: '2026-12-05', income: '0.00', expense: '1500.00' }];
    expect(isDetalleStale(bar, { categoryIds: undefined, buckets })).toBe(false);
  });

  it('una barra inexistente o en cero es obsoleta', () => {
    expect(isDetalleStale(bar, { categoryIds: undefined, buckets: [] })).toBe(true);
    const zero = [{ date_label: '2026-12-05', income: 0, expense: '0.00' }];
    expect(isDetalleStale(bar, { categoryIds: undefined, buckets: zero })).toBe(true);
  });
});
