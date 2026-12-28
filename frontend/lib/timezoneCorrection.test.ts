import { QueryClient, QueryObserver } from '@tanstack/react-query';
import { describe, expect, it } from 'vitest';
import { corregirZona } from './timezoneCorrection';

describe('corregirZona', () => {
  it('no deja en caché la respuesta en vuelo con el rango viejo', async () => {
    const client = new QueryClient();
    const queryKey = ['dashboard-category-breakdown', undefined, 'COP'];
    let responderViejo!: (v: string) => void;
    const observer = new QueryObserver<string>(client, {
      queryKey,
      queryFn: () => new Promise<string>((resolve) => (responderViejo = resolve)),
    });
    const unsubscribe = observer.subscribe(() => {});
    // La pantalla ya renderizó con la zona nueva: misma key, otro queryFn.
    observer.setOptions({ queryKey, queryFn: async () => 'rango nuevo' });

    await corregirZona(client);
    responderViejo('rango viejo');
    await Promise.resolve();

    expect(client.getQueryData(queryKey)).toBe('rango nuevo');
    unsubscribe();
  });

  it('invalida lo que depende de fechas y deja lo demás', async () => {
    const client = new QueryClient();
    const conFechas = [['dashboardSummary'], ['transactions', {}], ['fund', '1'], ['cdts']];
    const sinFechas = [['currentUser'], ['accounts'], ['categories']];
    for (const key of [...conFechas, ...sinFechas]) client.setQueryData(key, 1);

    await corregirZona(client);

    const invalidada = (key: unknown[]) => client.getQueryState(key)?.isInvalidated;
    expect(conFechas.map(invalidada)).toEqual(conFechas.map(() => true));
    expect(sinFechas.map(invalidada)).toEqual(sinFechas.map(() => false));
  });
});
