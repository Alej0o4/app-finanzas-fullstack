// @vitest-environment jsdom
// Fase 60: sobres y recurrentes pendientes por cuenta (docs/specs/fase_60_spec.md).
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import AccountDetailPage from '@/app/(dashboard)/accounts/[id]/page';
import AccountsPage from '@/app/(dashboard)/accounts/page';
import AccountAvailability from '@/components/accounts/AccountAvailability';
import { api } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';

vi.mock('@/lib/api', () => ({ api: { get: vi.fn() } }));
vi.mock('next/navigation', () => ({
  useParams: () => ({ id: '1' }),
  useRouter: () => ({ back: vi.fn() }),
  usePathname: () => '/accounts',
}));

const cuenta = (id: number, name: string) => ({
  id,
  name,
  type: 'debit',
  currency: 'COP',
  balance: '1000.00',
  opening_balance: '0.00',
  highlighted: false,
});
const fila = (account_id: number, extra = {}) => ({
  account_id,
  currency: 'COP',
  balance: '1000.00',
  committed: '0.00',
  free_to_spend: '1000.00',
  pending_recurring: '0.00',
  free_this_month: '1000.00',
  ...extra,
});
const comprometida = {
  committed: '300.00',
  free_to_spend: '700.00',
  pending_recurring: '50.00',
  free_this_month: '650.00',
};
const movimiento = (id: number) => ({
  kind: 'transaction',
  id,
  type: 'expense',
  amount: '10.00',
  currency: 'COP',
  account_id: 1,
  category_id: 1,
  date: '2026-12-10T17:00:00Z',
  description: `Movimiento ${id}`,
});
const cop = (total: string) => [{ currency: 'COP', total }];
const get = vi.mocked(api.get);
let client: QueryClient;
let respuestas: Record<string, unknown>;

const pintar = (ui: React.ReactElement) =>
  render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
const llamadas = (url: string) => get.mock.calls.filter(([u]) => u === url).length;

beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  respuestas = {
    'users/me': { timezone: 'America/Bogota', preferred_currency: 'COP' },
    'accounts/': [cuenta(1, 'Principal'), cuenta(2, 'Ahorros')],
    'accounts/1': cuenta(1, 'Principal'),
    'accounts/summary': cop('2000.00'),
    'accounts/availability': [fila(1, comprometida), fila(2)],
    'accounts/1/monthly-summary': { currency: 'COP', monthly_flow_balance: '0.00' },
    'movements/': { items: Array.from({ length: 8 }, (_, i) => movimiento(i + 1)), total: 30 },
    'dashboard/summary': {
      net_worth: cop('2000.00'),
      cdt_total: [],
      committed: cop('300.00'),
      free_to_spend: cop('1700.00'),
      pending_recurring: cop('50.00'),
      free_this_month: cop('1650.00'),
    },
    'dashboard/budgets-progress': [
      {
        budget_id: 4,
        category_id: 9,
        category_name: 'Mercado',
        category_icon: null,
        amount_limit: '100.00',
        spent: '50.00',
        fund_covered: '0.00',
        remaining: '50.00',
        percentage: 50,
        currency: 'COP',
      },
    ],
  };
  get.mockReset().mockImplementation(async (url: string) => {
    if (respuestas[url] instanceof Error) throw respuestas[url];
    return { data: respuestas[url] ?? [] };
  });
});
afterEach(cleanup);

it('solo muestra las filas de lo que hay comprometido', () => {
  const { container, rerender } = render(<AccountAvailability figures={fila(1)} />);
  expect(container.textContent).toBe('');

  rerender(
    <AccountAvailability figures={fila(1, { ...comprometida, pending_recurring: '0.00' })} />
  );
  screen.getByText('= Disponible real');
  expect(screen.queryByText('= Libre este mes')).toBeNull();

  rerender(
    <AccountAvailability
      figures={fila(1, { pending_recurring: '1200.00', free_this_month: '-200.00' })}
    />
  );
  expect(screen.queryByText('= Disponible real')).toBeNull();
  const libre = screen.getByText('= Libre este mes').nextElementSibling;
  expect(libre?.className).toContain('text-danger');
});

it('la página de cuentas desglosa el total y solo las cuentas con algo comprometido', async () => {
  pintar(<AccountsPage />);
  // El total y la cuenta 1; la cuenta 2 no tiene nada.
  await waitFor(() => expect(screen.getAllByText('= Libre este mes')).toHaveLength(2));
  const tarjeta = screen.getByRole('link', { name: /Principal/ });
  expect(tarjeta.textContent).toContain('650');
  expect(tarjeta.querySelector('a')).toBeNull();
  expect(screen.getByRole('link', { name: /Ahorros/ }).textContent).not.toContain('Apartado');
});

it('si el desglose falla, las tarjetas siguen mostrando el saldo', async () => {
  respuestas['accounts/availability'] = new Error('500');
  pintar(<AccountsPage />);
  const tarjeta = await screen.findByRole('link', { name: /Principal/ });
  await waitFor(() => expect(llamadas('accounts/availability')).toBe(1));
  expect(tarjeta.textContent).toContain('1.000');
});

it('el detalle muestra el desglose de su cuenta y se refresca con el resumen del dashboard', async () => {
  pintar(<AccountDetailPage />);
  await screen.findByText('Saldo en cuenta');
  const sobres = await screen.findByRole('link', { name: '− Apartado en sobres' });
  expect(sobres.getAttribute('href')).toBe('/funds');

  respuestas['accounts/availability'] = [fila(1)];
  await client.invalidateQueries({ queryKey: queryKeys.dashboard.summary() });
  await waitFor(() => expect(screen.queryByText('− Apartado en sobres')).toBeNull());
});

it('el historial muestra 5 movimientos y despliega el resto', async () => {
  pintar(<AccountDetailPage />);
  await screen.findByText('Movimiento 5');
  expect(screen.queryByText('Movimiento 6')).toBeNull();
  await userEvent.click(screen.getByRole('button', { name: 'Ver 3 más' }));
  screen.getByText('Movimiento 8');
  screen.getByRole('link', { name: 'Ver todos los movimientos (30)' });
  await userEvent.click(screen.getByRole('button', { name: 'Ver menos' }));
  expect(screen.queryByText('Movimiento 6')).toBeNull();
  expect(llamadas('movements/')).toBe(1);
});

it('un presupuesto lleva al detalle de su categoría en el mes en curso', async () => {
  pintar(<AccountDetailPage />);
  const enlace = await screen.findByRole('link', { name: /Mercado/ });
  expect(enlace.getAttribute('href')).toMatch(/^\/categories\/9\?/);
  expect(enlace.getAttribute('href')).toContain('currency=COP');
});
