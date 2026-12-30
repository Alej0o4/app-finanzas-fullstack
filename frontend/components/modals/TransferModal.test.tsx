// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import TransferModal from './TransferModal';
import { api } from '@/lib/api';
import type { Account, Transfer } from '@/types/api';

vi.mock('@/lib/api', () => ({ api: { get: vi.fn(), post: vi.fn(), put: vi.fn() } }));

const accounts = [
  { id: 1, name: 'Principal', currency: 'COP', type: 'debit' },
  { id: 2, name: 'Ahorros', currency: 'COP', type: 'debit' },
  { id: 3, name: 'Dólares', currency: 'USD', type: 'debit' },
  { id: 4, name: 'Dólares 2', currency: 'USD', type: 'debit' },
] as Account[];
const enPesos = {
  id: 9,
  from_account_id: 1,
  to_account_id: 2,
  amount_out: '100000.00',
  amount_in: '100000.00',
  currency_out: 'COP',
  currency_in: 'COP',
  date: '2026-12-20T17:00:00Z',
  description: null,
} as unknown as Transfer;
const aDolares = { ...enPesos, to_account_id: 3, amount_in: '25.00', currency_in: 'USD' };

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.get).mockImplementation(async (url: string) => {
    if (url === 'accounts/') return { data: accounts };
    if (url === 'users/me') return { data: { timezone: 'America/Bogota' } };
    throw new Error(`GET sin simular: ${url}`);
  });
  vi.mocked(api.post).mockResolvedValue({ data: { warnings: [] } });
  vi.mocked(api.put).mockResolvedValue({ data: { warnings: [] } });
});
afterEach(cleanup);

async function montar(transfer?: Transfer) {
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <TransferModal isOpen onClose={() => {}} transfer={transfer} />
    </QueryClientProvider>
  );
  await screen.findAllByRole('option', { name: 'Dólares (USD)' });
  return userEvent.setup();
}

const valor = (label: string) => (screen.getByLabelText(label) as HTMLInputElement).value;

describe('TransferModal: cambio de moneda (QA-044)', () => {
  it('editar una transferencia COP→COP hacia una cuenta USD pide el monto en dólares', async () => {
    const user = await montar(enPesos);
    await user.selectOptions(screen.getByLabelText('Hacia'), '3');
    expect(valor('Monto que entra (USD)')).toBe('');
    await user.click(screen.getByRole('button', { name: 'Guardar' }));
    expect(screen.getByText('Ingresa un monto.')).toBeTruthy();
    expect(api.put).not.toHaveBeenCalled();
  });

  it('cambiar la moneda del origen también borra el monto que entra', async () => {
    const user = await montar(enPesos);
    await user.selectOptions(screen.getByLabelText('Desde'), '3');
    expect(valor('Monto que entra (COP)')).toBe('');
  });

  it('cambiar la moneda borra la tasa escrita', async () => {
    const user = await montar();
    await user.selectOptions(screen.getByLabelText('Desde'), '1');
    await user.selectOptions(screen.getByLabelText('Hacia'), '3');
    await user.click(screen.getByRole('button', { name: 'Indicar tasa' }));
    await user.type(screen.getByLabelText('Tasa (COP por 1 USD)'), '4100');
    await user.selectOptions(screen.getByLabelText('Hacia'), '2');
    await user.selectOptions(screen.getByLabelText('Hacia'), '3');
    expect(valor('Tasa (COP por 1 USD)')).toBe('');
  });

  it('cambiar a otra cuenta de la misma moneda no borra nada', async () => {
    const user = await montar(aDolares);
    await user.selectOptions(screen.getByLabelText('Hacia'), '4');
    await user.selectOptions(screen.getByLabelText('Desde'), '2');
    expect(valor('Monto que entra (USD)')).toBe('25');
    await user.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(api.put).toHaveBeenCalledTimes(1));
    expect(vi.mocked(api.put).mock.calls[0][1]).toMatchObject({
      from_account_id: 2,
      to_account_id: 4,
      amount_in: 25,
    });
  });

  it('teclear la tasa "4.000" manda 4000 pesos por dólar (Fase 55)', async () => {
    const user = await montar();
    await user.selectOptions(screen.getByLabelText('Desde'), '1');
    await user.selectOptions(screen.getByLabelText('Hacia'), '3');
    await user.type(screen.getByLabelText('Monto que sale (COP)'), '400.000');
    await user.click(screen.getByRole('button', { name: 'Indicar tasa' }));
    await user.type(screen.getByLabelText('Tasa (COP por 1 USD)'), '4.000');
    await user.click(screen.getByRole('button', { name: 'Transferir' }));
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    expect(vi.mocked(api.post).mock.calls[0][1]).toMatchObject({
      amount_out: 400000,
      exchange_rate: '4000',
    });
  });

  it('una transferencia nueva COP→USD sin monto de entrada no se envía', async () => {
    const user = await montar();
    await user.selectOptions(screen.getByLabelText('Desde'), '1');
    await user.selectOptions(screen.getByLabelText('Hacia'), '3');
    await user.type(screen.getByLabelText('Monto que sale (COP)'), '400000');
    await user.click(screen.getByRole('button', { name: 'Transferir' }));
    expect(api.post).not.toHaveBeenCalled();
  });
});
