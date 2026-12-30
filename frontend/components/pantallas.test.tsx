// @vitest-environment jsdom
// Pantallas y caché (ticket 07 de la evaluación de QA).
import { useState } from 'react';
import { cleanup, render, renderHook, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import AccountDetailPage from '@/app/(dashboard)/accounts/[id]/page';
import CategoryBreakdownSection from '@/components/charts/CategoryBreakdownSection';
import TransactionList from '@/components/transactions/TransactionList';
import ConfirmDialog from '@/components/ui/ConfirmDialog';
import ModalShell from '@/components/ui/ModalShell';
import { api } from '@/lib/api';
import { useDeleteFund } from '@/lib/hooks/useFunds';
import {
  invalidateAfterAccountChange,
  invalidateAfterCategoryChange,
} from '@/lib/invalidateAfterRename';
import { queryKeys } from '@/lib/queryKeys';
import { useConfirmStore } from '@/store/useConfirmStore';
import type { Account, Movement } from '@/types/api';

vi.mock('@/lib/api', () => ({ api: { get: vi.fn(), delete: vi.fn() } }));
let ruta = '/actual';
vi.mock('next/navigation', () => ({
  useParams: () => ({ id: '1' }),
  useRouter: () => ({ back: vi.fn() }),
  usePathname: () => ruta,
}));

const accounts = [
  { id: 1, name: 'Principal', currency: 'COP', type: 'debit', balance: '0', opening_balance: '0' },
  { id: 2, name: 'Ahorros', currency: 'COP', type: 'debit' },
] as Account[];
const transferencia = {
  kind: 'transfer',
  id: 7,
  from_account_id: 1,
  to_account_id: 2,
  cdt_id: null,
  cdt_name: null,
  amount_out: '100.00',
  currency_out: 'COP',
  amount_in: '100.00',
  currency_in: 'COP',
  date: '2026-12-10T17:00:00Z',
  description: null,
} as unknown as Movement;
const get = vi.mocked(api.get);
let client: QueryClient;
const wrapper = ({ children }: { children: React.ReactNode }) => (
  <QueryClientProvider client={client}>{children}</QueryClientProvider>
);

beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  get.mockReset().mockImplementation(async (url: string) => {
    if (url === 'users/me') return { data: { timezone: 'America/Bogota' } };
    if (url === 'accounts/') return { data: accounts };
    if (url === 'accounts/1') return { data: accounts[0] };
    if (url === 'movements/') return { data: { items: [transferencia], total: 76 } };
    if (url === 'transactions/') return { data: { items: [], total: 73 } };
    return { data: [] };
  });
  vi.mocked(api.delete).mockReset().mockResolvedValue({ data: null });
});
afterEach(cleanup);

it('QA-058: al cambiar de moneda no pinta las cifras de la anterior', async () => {
  let responderUsd: (respuesta: unknown) => void = () => {};
  get.mockImplementation(async (_url, config) =>
    config?.params.currency === 'USD'
      ? new Promise((resolve) => (responderUsd = resolve))
      : { data: [{ category_id: 1, category_name: 'Alimentación', total: '363000' }] }
  );
  render(
    <CategoryBreakdownSection
      range={{ start_date: '2026-12-01', end_date: '2026-12-30' }}
      currencyOptions={['COP', 'USD']}
      preferredCurrency="COP"
    />,
    { wrapper }
  );
  await screen.findByText('Alimentación');
  await userEvent.click(screen.getByText('USD'));
  expect(screen.queryByText('Alimentación')).toBeNull();
  responderUsd({ data: [{ category_id: 2, category_name: 'Viajes', total: '20' }] });
  await screen.findByText('Viajes');
});

it('QA-061: el extremo sin cuenta de una transferencia de CDT es el CDT', () => {
  const nada = () => {};
  render(
    <TransactionList
      items={[
        { ...transferencia, from_account_id: null, cdt_id: 3, cdt_name: 'Bancolombia' } as Movement,
        { ...transferencia, id: 8, from_account_id: 99 } as Movement,
      ]}
      accounts={accounts}
      total={2}
      hasMore={false}
      loadingMore={false}
      onEdit={nada}
      onDelete={nada}
      onEditTransfer={nada}
      onDeleteTransfer={nada}
      onLoadMore={nada}
    />,
    { wrapper }
  );
  // Una vez como título y otra como origen; la otra fila sí apunta a una cuenta borrada.
  expect(screen.getAllByText('CDT Bancolombia')).toHaveLength(2);
  expect(screen.getAllByText('Cuenta eliminada')).toHaveLength(1);
});

it('mientras cargan las cuentas no dice que están eliminadas', async () => {
  const base = get.getMockImplementation()!;
  get.mockImplementation((url, config) =>
    url === 'accounts/' ? new Promise(() => {}) : base(url, config)
  );
  render(<AccountDetailPage />, { wrapper });
  await screen.findByRole('button', { name: 'Editar transferencia' });
  expect(screen.queryByText('Cuenta eliminada')).toBeNull();
});

it('QA-062: el detalle de cuenta lista las transferencias y su total es el del enlace', async () => {
  render(<AccountDetailPage />, { wrapper });
  await screen.findByText('Transferencia');
  screen.getByRole('button', { name: 'Editar transferencia' });
  screen.getByRole('link', { name: 'Ver todos los movimientos (76)' });
});

it('QA-062: refrescar una cuenta sin movimientos no reemplaza la página', async () => {
  const base = get.getMockImplementation()!;
  let refrescando = false;
  get.mockImplementation((url, config) => {
    if (url !== 'movements/') return base(url, config);
    return refrescando ? new Promise(() => {}) : Promise.resolve({ data: { items: [], total: 0 } });
  });
  render(<AccountDetailPage />, { wrapper });
  await screen.findByRole('heading', { name: 'Principal' });
  refrescando = true;
  void client.invalidateQueries({ queryKey: queryKeys.transactions.all() });
  await new Promise((resolve) => setTimeout(resolve, 30));
  screen.getByRole('heading', { name: 'Principal' });
});

describe('invalidaciones', () => {
  const invalidadas = async (claves: (readonly unknown[])[], accion: () => unknown) => {
    for (const clave of claves) client.setQueryData(clave, {});
    await accion();
    return claves.map((clave) => client.getQueryState(clave)?.isInvalidated);
  };

  it('QA-063: borrar un sobre refresca los movimientos y el flujo de caja', async () => {
    const { result } = renderHook(() => useDeleteFund(5), { wrapper });
    const claves = [
      queryKeys.transactions.movements({ skip: 0 }),
      queryKeys.analytics.cashflow('2026-12-01', '2026-12-29', 'day'),
    ];
    expect(await invalidadas(claves, () => result.current.mutateAsync())).toEqual([true, true]);
  });

  it('QA-064: renombrar una categoría o una cuenta refresca donde sale su nombre', async () => {
    const deCategoria = [
      queryKeys.categories.byId('3'),
      queryKeys.dashboard.categoryBreakdown('2026-12', 'COP'),
      queryKeys.budgets.progress('2026-12'),
      queryKeys.accounts.categoryBreakdown('1'),
      queryKeys.accounts.budgetsProgress('1'),
      queryKeys.analytics.categories('2026-12-01', '2026-12-29', 'expense'),
      queryKeys.funds.byId(5),
      queryKeys.recurring.pending(),
    ];
    expect(await invalidadas(deCategoria, () => invalidateAfterCategoryChange(client))).toEqual(
      deCategoria.map(() => true)
    );
    const deCuenta = [queryKeys.accounts.byId('1'), queryKeys.recurring.pending()];
    expect(await invalidadas(deCuenta, () => invalidateAfterAccountChange(client))).toEqual([
      true,
      true,
    ]);
  });
});

describe('QA-069: el botón atrás cierra el diálogo', () => {
  const url = () => window.location.pathname;
  const asentar = () => new Promise((resolve) => setTimeout(resolve, 30));
  const atras = async () => {
    window.history.back();
    await asentar();
  };

  function Pagina({ alCerrar = true }: { alCerrar?: boolean }) {
    const [abierto, setAbierto] = useState<1 | 2 | null>(null);
    return (
      <>
        <button onClick={() => setAbierto(1)}>Abrir</button>
        <ModalShell isOpen={abierto === 1} onClose={() => alCerrar && setAbierto(null)} title="Uno">
          <button onClick={() => setAbierto(2)}>Pasar al otro</button>
          <button onClick={() => useConfirmStore.getState().confirm('¿Seguro?', () => {})}>
            Confirmar algo
          </button>
        </ModalShell>
        <ModalShell isOpen={abierto === 2} onClose={() => setAbierto(null)} title="Dos">
          <p>Contenido</p>
        </ModalShell>
        <ConfirmDialog />
      </>
    );
  }
  let vista: ReturnType<typeof render>;
  const montar = async (props = {}) => {
    window.history.pushState(null, '', '/anterior');
    window.history.pushState(null, '', '/actual');
    vista = render(<Pagina {...props} />);
    const user = userEvent.setup();
    await user.click(screen.getByText('Abrir'));
    await asentar();
    return user;
  };
  const titulo = () => screen.queryByRole('heading')?.textContent;

  it('cierra el modal sin salir de la página, y el siguiente atrás sí sale', async () => {
    await montar();
    await atras();
    expect([titulo(), url()]).toEqual([undefined, '/actual']);
    await atras();
    expect(url()).toBe('/anterior');
  });

  it('cerrarlo con el botón no deja una entrada de más', async () => {
    const user = await montar();
    await user.click(screen.getByRole('button', { name: 'Cerrar' }));
    await asentar();
    expect(url()).toBe('/actual');
    await atras();
    expect(url()).toBe('/anterior');
  });

  it('con una confirmación encima cierra primero la confirmación', async () => {
    const user = await montar();
    await user.click(screen.getByText('Confirmar algo'));
    await asentar();
    await atras();
    expect([screen.queryByRole('alertdialog'), titulo()]).toEqual([null, 'Uno']);
    await atras();
    expect([titulo(), url()]).toEqual([undefined, '/actual']);
  });

  it('al pasar de un diálogo a otro, atrás cierra el segundo', async () => {
    const user = await montar();
    await user.click(screen.getByText('Pasar al otro'));
    await asentar();
    expect(titulo()).toBe('Dos');
    await atras();
    expect([titulo(), url()]).toEqual([undefined, '/actual']);
  });

  it('cerrar la confirmación con atrás no vuelve a apilar nada sin un gesto', async () => {
    const user = await montar();
    await user.click(screen.getByText('Confirmar algo'));
    await asentar();
    const apilar = vi.spyOn(window.history, 'pushState');
    await atras();
    await atras();
    expect(apilar).not.toHaveBeenCalled();
    apilar.mockRestore();
  });

  it('si la página cambia con el diálogo abierto, atrás cierra el diálogo y luego vuelve', async () => {
    await montar();
    window.history.pushState(null, '', '/nueva');
    ruta = '/nueva';
    vista.rerender(<Pagina />);
    await asentar();
    await atras();
    expect([titulo(), url()]).toEqual([undefined, '/nueva']);
    await atras();
    expect(window.history.state).toBeNull(); // sin parar en la entrada que dejó el diálogo
    expect(url()).toBe('/actual');
    ruta = '/actual';
  });

  it('un retroceso que otra navegación canceló no deja el botón atrás sin efecto', async () => {
    const user = await montar();
    const ir = vi.spyOn(window.history, 'go').mockImplementation(() => {});
    await user.click(screen.getByRole('button', { name: 'Cerrar' }));
    await asentar();
    expect(ir).toHaveBeenCalled();
    ir.mockRestore();
    await new Promise((resolve) => setTimeout(resolve, 600));
    await user.click(screen.getByText('Abrir'));
    await asentar();
    await atras();
    expect([titulo(), url()]).toEqual([undefined, '/actual']);
  });

  it('si no se deja cerrar, sigue abierto y atrás no saca de la página', async () => {
    await montar({ alCerrar: false });
    await atras();
    await atras();
    expect([titulo(), url()]).toEqual(['Uno', '/actual']);
  });
});
