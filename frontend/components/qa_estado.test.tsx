// @vitest-environment jsdom
// QA (área 5, Estado del frontend): reproducciones. Cada assert expresa lo correcto; hoy fallan.
import { cleanup, render, renderHook, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import TransactionModal from './modals/TransactionModal';
import EditTransactionModal from './modals/EditTransactionModal';
import { useCreateTransfer } from '@/lib/hooks/useTransfers';
import { useDeleteFund } from '@/lib/hooks/useFunds';
import { queryKeys } from '@/lib/queryKeys';
import { api } from '@/lib/api';
import type { Account, Category, Transaction } from '@/types/api';

vi.mock('@/lib/api', () => ({ api: { get: vi.fn(), post: vi.fn(), delete: vi.fn() } }));

const accounts = [{ id: 1, name: 'Débito', currency: 'COP', type: 'debit' }] as Account[];
const categories = [
  { id: 10, name: 'Ropa', type: 'expense', is_hidden: false, user_id: null },
] as Category[];

beforeEach(() => {
  vi.mocked(api.get).mockImplementation(async (url: string) => {
    if (url === 'accounts/') return { data: accounts };
    if (url === 'categories/') return { data: categories };
    if (url === 'funds/') return { data: [] };
    if (url === 'users/me') return { data: { timezone: 'America/Bogota' } };
    throw new Error(`GET sin simular: ${url}`);
  });
  vi.mocked(api.post).mockReset();
  vi.mocked(api.post).mockResolvedValue({
    data: { id: 1, type: 'expense', amount: '50000', currency: 'COP', fund_id: null },
  });
  vi.mocked(api.delete).mockResolvedValue({ data: {} });
});
afterEach(cleanup);

const client = () =>
  new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 60_000 } } });
const wrap = (qc: QueryClient) =>
  function Wrapper({ children }: { children: React.ReactNode }) {
    return <QueryClientProvider client={qc}>{children}</QueryClientProvider>;
  };

async function registrarYReabrir() {
  const user = userEvent.setup();
  const Wrapper = wrap(client());
  // Igual que FabManager: el modal queda montado y solo cambia isOpen.
  const ui = (isOpen: boolean) => (
    <Wrapper>
      <TransactionModal isOpen={isOpen} onClose={() => {}} />
    </Wrapper>
  );
  const view = render(ui(true));
  await screen.findByRole('option', { name: 'Ropa' });
  await user.type(screen.getByLabelText('Valor'), '50000');
  await user.type(screen.getByLabelText('Descripción'), 'Zapatos');
  await user.selectOptions(screen.getByLabelText('Categoría'), '10');
  const fecha = screen.getByLabelText('Fecha') as HTMLInputElement;
  await user.clear(fecha);
  await user.type(fecha, '2026-11-15');
  await user.click(screen.getByRole('button', { name: 'Guardar' }));
  await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
  view.rerender(ui(false));
  view.rerender(ui(true));
  return user;
}

describe('TransactionModal (FAB "Nueva transacción")', () => {
  it('al reabrir tras guardar, el formulario arranca vacío y con la fecha de hoy', async () => {
    await registrarYReabrir();
    expect({
      valor: (screen.getByLabelText('Valor') as HTMLInputElement).value,
      descripcion: (screen.getByLabelText('Descripción') as HTMLInputElement).value,
      fecha: (screen.getByLabelText('Fecha') as HTMLInputElement).value,
    }).toEqual({ valor: '', descripcion: '', fecha: expect.not.stringMatching('2026-11-15') });
  });

  it('un "Guardar" al reabrir no repite el movimiento anterior', async () => {
    const user = await registrarYReabrir();
    await user.click(screen.getByRole('button', { name: 'Guardar' }));
    await new Promise((r) => setTimeout(r, 100));
    console.log('segundo POST:', JSON.stringify(vi.mocked(api.post).mock.calls[1]));
    expect(api.post).toHaveBeenCalledTimes(1);
  });

  it('manda Idempotency-Key, como el registro rápido', async () => {
    await registrarYReabrir();
    expect(vi.mocked(api.post).mock.calls[0][2]).toMatchObject({
      headers: { 'Idempotency-Key': expect.any(String) },
    });
  });
});

describe('invalidaciones', () => {
  it('transferir invalida el detalle ["account", id] (saldo de /accounts/[id])', async () => {
    const qc = client();
    qc.setQueryData(queryKeys.accounts.byId('1'), { balance: '1000000' });
    const { result } = renderHook(() => useCreateTransfer(), { wrapper: wrap(qc) });
    await result.current.mutateAsync({ from_account_id: 1, to_account_id: 2, amount_out: 1 });
    expect(qc.getQueryState(queryKeys.accounts.byId('1'))?.isInvalidated).toBe(true);
  });

  it('borrar un sobre invalida movimientos y flujo de caja (fund_id / planeado)', async () => {
    const qc = client();
    const lista = queryKeys.transactions.movements({ skip: 0 });
    const flujo = queryKeys.analytics.cashflow('2026-12-01', '2026-12-29', 'day');
    qc.setQueryData(lista, { items: [{ id: 1, fund_id: 5 }] });
    qc.setQueryData(flujo, { planned_expense: '80000' });
    const { result } = renderHook(() => useDeleteFund(5), { wrapper: wrap(qc) });
    await result.current.mutateAsync();
    expect({
      movimientos: qc.getQueryState(lista)?.isInvalidated,
      flujo: qc.getQueryState(flujo)?.isInvalidated,
    }).toEqual({ movimientos: true, flujo: true });
  });
});

describe('edición sobre caché vieja', () => {
  it('cambiar solo la descripción no reenvía el monto viejo de la caché', async () => {
    const user = userEvent.setup();
    const onSave = vi.fn();
    // La fila en caché dice 100.000; otro dispositivo ya la corrigió a 200.000.
    const vieja = {
      id: 9,
      amount: '100000',
      currency: 'COP',
      type: 'expense',
      description: 'Zapatos',
      date: '2026-12-10T17:00:00Z',
      account_id: 1,
      category_id: 10,
    } as unknown as Transaction;
    const Wrapper = wrap(client());
    render(
      <Wrapper>
        <EditTransactionModal
          isOpen
          transaction={vieja}
          accounts={accounts}
          categories={categories}
          isSaving={false}
          onClose={() => {}}
          onSave={onSave}
        />
      </Wrapper>
    );
    await user.type(screen.getByLabelText('Descripción'), ' de cuero');
    await user.click(screen.getByRole('button', { name: 'Guardar' }));
    console.log('PUT:', JSON.stringify(onSave.mock.calls[0][0]));
    expect(onSave.mock.calls[0][0].amount).toBeUndefined();
  });
});
