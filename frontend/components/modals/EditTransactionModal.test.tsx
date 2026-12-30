// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import EditTransactionModal from './EditTransactionModal';
import ConfirmDialog from '@/components/ui/ConfirmDialog';
import { api } from '@/lib/api';
import { useConfirmStore } from '@/store/useConfirmStore';
import type { Account, Category, Fund, Transaction } from '@/types/api';

// Solo se simula la red: hooks, store y diálogos son los reales.
vi.mock('@/lib/api', () => ({ api: { get: vi.fn() } }));

const accounts = [
  { id: 1, name: 'Débito', currency: 'COP' },
  { id: 2, name: 'Tarjeta', currency: 'COP' },
] as Account[];
const categories = [
  { id: 10, name: 'Ropa', type: 'expense', is_hidden: false },
  { id: 11, name: 'Mercado', type: 'expense', is_hidden: false },
  { id: 20, name: 'Salario', type: 'income', is_hidden: false },
] as Category[];
const sobre = (status: string) =>
  ({ id: 5, name: 'Vestir', account_id: 1, currency: 'COP', balance: '0', status }) as Fund;
const transaction = {
  id: 99,
  amount: '100000',
  currency: 'COP',
  type: 'expense',
  description: 'Zapatos',
  date: '2026-08-10T17:00:00Z',
  account_id: 1,
  category_id: 10,
  fund_id: 5,
  fund_applied_amount: '80000',
} as unknown as Transaction;

async function setup(overrides: Partial<Transaction> = {}, fundStatus = 'active') {
  vi.mocked(api.get).mockImplementation(async (url) => {
    if (url === 'transactions/99') return { data: { ...transaction, ...overrides } };
    if (url === 'funds/') return { data: [sobre(fundStatus)] };
    if (url === 'users/me') return { data: { timezone: 'America/Bogota' } };
    throw new Error(`GET sin simular: ${url}`);
  });
  const onSave = vi.fn();
  const onClose = vi.fn();
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <ConfirmDialog />
      <EditTransactionModal
        isOpen
        transaction={{ ...transaction, ...overrides }}
        accounts={accounts}
        categories={categories}
        isSaving={false}
        onClose={onClose}
        onSave={(payload) => onSave(payload)}
      />
    </QueryClientProvider>
  );
  await screen.findByRole('button', { name: 'Guardar' });
  return { onSave, onClose, user: userEvent.setup() };
}

const guardar = () => screen.getByRole('button', { name: 'Guardar' });
const aviso = () => screen.getByRole('status').textContent;

beforeEach(() => useConfirmStore.getState().cancel());
afterEach(cleanup);

describe('EditTransactionModal', () => {
  it('sin tocar la fecha no la manda, y conserva el sobre', async () => {
    const { onSave, user } = await setup();
    await user.click(guardar());
    expect(onSave).toHaveBeenCalledExactlyOnceWith({
      id: 99,
      description: 'Zapatos',
      amount: 100000,
      type: 'expense',
      date: undefined,
      account_id: 1,
      category_id: 10,
      fund_id: 5,
    });
  });

  it('muestra los errores por campo y no guarda', async () => {
    const { onSave, user } = await setup();
    await user.clear(screen.getByLabelText(/^Valor/));
    await user.click(screen.getByRole('button', { name: 'Ingreso' }));
    await user.click(guardar());
    expect(screen.getByText('Elige una categoría.')).toBeTruthy();
    expect(document.activeElement).toBe(screen.getByLabelText(/^Valor/));
    expect(onSave).not.toHaveBeenCalled();
  });

  it('cambiar de cuenta avisa, pide confirmación y desvincula el sobre', async () => {
    const { onSave, onClose, user } = await setup();
    await screen.findByLabelText('Pagar con sobre');
    await user.selectOptions(screen.getByLabelText(/^Cuenta/), '2');
    expect(aviso()).toContain('«Vestir»');
    expect(aviso()).toContain('80.000 vuelven al sobre');

    await user.click(guardar());
    screen.getByRole('alertdialog');
    expect(onSave).not.toHaveBeenCalled();

    // Escape cancela la confirmación, no el formulario.
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(onClose).not.toHaveBeenCalled();

    await user.click(guardar());
    await user.click(
      within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Guardar' })
    );
    expect(onSave.mock.calls).toEqual([
      [expect.objectContaining({ account_id: 2, fund_id: null })],
    ]);
  });

  it('volver a la cuenta original restaura el sobre y quita el aviso', async () => {
    const { user } = await setup();
    await screen.findByLabelText('Pagar con sobre');
    await user.selectOptions(screen.getByLabelText(/^Cuenta/), '2');
    await user.selectOptions(screen.getByLabelText(/^Cuenta/), '1');
    expect(aviso()).toBe('');
    expect((screen.getByLabelText('Pagar con sobre') as HTMLSelectElement).value).toBe('5');
  });

  it('elegir "Ninguno" a mano no avisa y se respeta al ir y volver de tipo', async () => {
    const { onSave, user } = await setup();
    await user.selectOptions(await screen.findByLabelText('Pagar con sobre'), '');
    expect(aviso()).toBe('');
    await user.click(screen.getByRole('button', { name: 'Ingreso' }));
    await user.click(screen.getByRole('button', { name: 'Gasto' }));
    await user.selectOptions(screen.getByLabelText(/^Categoría/), '10');
    await user.click(guardar());
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ fund_id: null }));
  });

  it('con el sobre archivado explica qué hacer y deja que el servidor lo rechace', async () => {
    const { onSave, user } = await setup({}, 'archived');
    await screen.findByLabelText('Pagar con sobre');
    await user.selectOptions(screen.getByLabelText(/^Cuenta/), '2');
    await waitFor(() => expect(aviso()).toContain('desarchiva el sobre'));
    await user.click(guardar());
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(onSave).toHaveBeenCalledOnce();
  });

  it('un gasto sin sobre cambia de cuenta sin avisos y sin mandar `fund_id`', async () => {
    const { onSave, user } = await setup({ fund_id: null, fund_applied_amount: null });
    await user.selectOptions(screen.getByLabelText(/^Cuenta/), '2');
    await user.click(guardar());
    expect(onSave.mock.calls[0][0]).not.toHaveProperty('fund_id');
  });
});

describe('rendimiento de un CDT (Fase 54)', () => {
  it('bloquea lo que descuadraría el CDT y deja editar la descripción', async () => {
    const { onSave, user } = await setup({
      type: 'income',
      category_id: 20,
      fund_id: null,
      fund_applied_amount: null,
      cdt_id: 3,
    });
    for (const control of [
      screen.getByRole('button', { name: 'Gasto' }),
      screen.getByRole('button', { name: 'Ingreso' }),
      screen.getByLabelText(/Valor/),
      screen.getByLabelText(/Cuenta/),
      screen.getByLabelText(/Fecha/),
    ])
      expect(control).toHaveProperty('disabled', true);
    expect(screen.getByRole('link', { name: 'tus CDT' }).getAttribute('href')).toBe(
      '/cdts?redimidos=1'
    );

    const descripcion = screen.getByLabelText(/Descripción/);
    await user.clear(descripcion);
    await user.type(descripcion, 'Intereses');
    await user.click(guardar());
    expect(onSave).toHaveBeenCalledWith(
      expect.objectContaining({ description: 'Intereses', amount: 100000, date: undefined })
    );
  });
});
