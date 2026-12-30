// @vitest-environment jsdom
// Fase 61: ocultar una categoría de la dona la quita de toda la página (docs/specs/fase_61_spec.md).
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import AnalyticsPage from '@/app/(dashboard)/analytics/page';
import AnalyticsDetailPanel from '@/components/analytics/AnalyticsDetailPanel';
import { api } from '@/lib/api';

vi.mock('@/lib/api', () => ({ api: { get: vi.fn() } }));
let query = new URLSearchParams();
const replace = vi.fn();
vi.mock('next/navigation', () => ({
  useRouter: () => ({ back: vi.fn(), push: vi.fn(), replace }),
  usePathname: () => '/analytics',
  useSearchParams: () => query,
}));

const serie = (income: string, expense: string, net: string, savings_rate: number) => ({
  buckets: [{ date_label: '2026-12-10', income, expense, net }],
  total_income: income,
  total_expense: expense,
  planned_expense: '0.00',
  net,
  savings_rate,
});
const get = vi.mocked(api.get);
let client: QueryClient;
/** Respuesta de `cashflow-series` con categorías ocultas; el test decide cuándo llega. */
let filtrada: Promise<unknown>;

beforeAll(() => {
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
});
beforeEach(() => {
  query = new URLSearchParams();
  localStorage.clear();
  replace.mockReset();
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  filtrada = Promise.resolve({ data: serie('1000.00', '100.00', '900.00', 90) });
  get.mockReset().mockImplementation(async (url: string, config) => {
    if (url === 'users/me')
      return { data: { timezone: 'America/Bogota', preferred_currency: 'COP' } };
    if (url === 'accounts/') return { data: [] };
    if (url === 'categories/')
      return {
        data: [
          { id: 1, name: 'Arriendo' },
          { id: 2, name: 'Mercado' },
        ],
      };
    if (url === 'transactions/') return { data: { items: [], total: 0 } };
    if (url === 'dashboard/category-distribution')
      return {
        data: [
          { category_id: 1, category_name: 'Arriendo', total: '400.00' },
          { category_id: 2, category_name: 'Mercado', total: '100.00' },
        ],
      };
    if (url === 'dashboard/cashflow-series')
      return config?.params.exclude_category_id.length
        ? filtrada
        : { data: serie('1000.00', '500.00', '500.00', 50) };
    return { data: [] };
  });
});
afterEach(cleanup);

const pintar = (ui = <AnalyticsPage />) =>
  render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
/** El primer «Gastos» es la tarjeta de arriba. */
const gastos = () => screen.getAllByText('Gastos')[0].parentElement!.textContent;
const pedidas = () =>
  get.mock.calls
    .filter(([url]) => url === 'dashboard/cashflow-series')
    .map(([, config]) => config?.params.exclude_category_id);
const enLeyenda = (nombre: string) =>
  screen
    .getByRole('button', { name: `Ver detalle de ${nombre}` })
    .closest('div')!
    .querySelector('.truncate')!;

it('ocultar una categoría recalcula las cifras en el backend y lo avisa', async () => {
  let llegar: (respuesta: unknown) => void = () => {};
  filtrada = new Promise((resolve) => (llegar = resolve));
  pintar();
  await waitFor(() => expect(gastos()).toContain('500'));
  expect(screen.queryByRole('status')).toBeNull();

  await userEvent.click(enLeyenda('Arriendo'));
  await waitFor(() => expect(pedidas()).toEqual([[], [1]]));
  // Las cifras aún cuentan Arriendo: el aviso no puede decir lo contrario.
  screen.getByText('Actualizando las cifras…');
  expect(gastos()).toContain('500'); // sin parpadeo mientras llega

  llegar({ data: serie('1000.00', '100.00', '900.00', 90) });
  await waitFor(() => expect(gastos()).toContain('100'));
  screen.getByText('Sin contar: Arriendo');
  expect(screen.getByText('Balance Neto').parentElement!.textContent).toContain('900');
  // La leyenda la conserva, para poder restaurarla.
  screen.getByRole('button', { name: 'Ver detalle de Arriendo' });

  await userEvent.click(screen.getByRole('button', { name: 'Mostrar todas' }));
  await waitFor(() => expect(gastos()).toContain('500'));
  expect(screen.queryByText(/Sin contar/)).toBeNull();
});

it('con otro período no deja a la vista las cifras del anterior', async () => {
  const vista = pintar();
  await waitFor(() => expect(gastos()).toContain('500'));
  const base = get.getMockImplementation()!;
  get.mockImplementation((url, config) =>
    url === 'dashboard/cashflow-series' ? new Promise(() => {}) : base(url, config)
  );
  query = new URLSearchParams('period=year');
  vista.rerender(
    <QueryClientProvider client={client}>
      <AnalyticsPage />
    </QueryClientProvider>
  );
  await waitFor(() => expect(gastos()).not.toContain('500'));
});

it('elegir «Bruto» no restaura lo oculto', async () => {
  pintar();
  await waitFor(() => expect(gastos()).toContain('500'));
  await userEvent.click(enLeyenda('Arriendo'));
  await userEvent.click(
    (await screen.findAllByRole('button', { name: 'Configurar visualización' })).at(-1)!
  );
  await userEvent.click(await screen.findByRole('button', { name: 'Bruto' }));
  await screen.findByText('Sin contar: Arriendo');
});

const panel = (excluidas: number[], destino: 'bucket' | 'category' = 'bucket') => (
  <AnalyticsDetailPanel
    target={
      destino === 'bucket'
        ? { kind: 'bucket', label: '2026-12-10' }
        : { kind: 'category', categoryId: 1 }
    }
    bucket={{ date_label: '2026-12-10', income: '0', expense: '100', net: '-100' }}
    slice={{
      name: 'Arriendo',
      value: 400,
      percentage: 80,
      percentageReference: 'del subtotal',
      color: 'red',
    }}
    onClose={() => {}}
    fallbackFocusRef={{ current: null }}
    currency="COP"
    accountFilter="all"
    period="month"
    rangeStart="2026-12-01"
    rangeEnd="2026-12-30"
    categoryType="expense"
    netMode={false}
    excludedCategoryIds={excluidas}
  />
);
const listada = () =>
  get.mock.calls.find(([url]) => url === 'transactions/')?.[1]?.params.exclude_category_id;

it('la lista de una barra tampoco cuenta lo oculto, y avisa que /transactions sí', async () => {
  pintar(panel([1]));
  await waitFor(() => expect(listada()).toEqual([1]));
  screen.getByText('Allí también salen las categorías ocultas.');
});

it('el panel de una categoría oculta sigue mostrando sus movimientos', async () => {
  pintar(panel([1], 'category'));
  await waitFor(() => expect(get.mock.calls.some(([url]) => url === 'transactions/')).toBe(true));
  expect(listada()).toBeUndefined();
  expect(screen.queryByText(/Allí también/)).toBeNull();
});
