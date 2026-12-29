// @vitest-environment jsdom
// QA fase 4: reproducciones de lo encontrado en el recorrido. Cada assert expresa lo correcto; hoy fallan.
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import TransferModal from './modals/TransferModal';
import CdtRedeemModal from './cdts/CdtRedeemModal';
import { api } from '@/lib/api';
import type { Account, Cdt, Transfer } from '@/types/api';

vi.mock('@/lib/api', () => ({
  api: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() },
}));

const accounts = [
  { id: 1, name: 'Principal', currency: 'COP', type: 'debit' },
  { id: 2, name: 'Ahorros', currency: 'COP', type: 'debit' },
  { id: 3, name: 'Dólares', currency: 'USD', type: 'debit' },
] as Account[];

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

const montar = (ui: React.ReactNode) =>
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      {ui}
    </QueryClientProvider>
  );

it('editar una transferencia COP→COP hacia una cuenta USD no reenvía la cifra en pesos', async () => {
  const user = userEvent.setup();
  const transfer = {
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
  montar(<TransferModal isOpen onClose={() => {}} transfer={transfer} />);
  await screen.findAllByRole('option', { name: 'Dólares (USD)' });
  await user.selectOptions(screen.getByLabelText('Hacia'), '3');
  await user.click(screen.getByRole('button', { name: 'Guardar' }));
  await new Promise((r) => setTimeout(r, 100));
  // Lo correcto: pedir el monto en USD antes de guardar.
  expect(vi.mocked(api.put).mock.calls).toEqual([]);
});

it('control: una transferencia nueva COP→USD sin monto de entrada no se envía', async () => {
  const user = userEvent.setup();
  montar(<TransferModal isOpen onClose={() => {}} />);
  await screen.findAllByRole('option', { name: 'Dólares (USD)' });
  await user.selectOptions(screen.getByLabelText('Desde'), '1');
  await user.selectOptions(screen.getByLabelText('Hacia'), '3');
  await user.type(screen.getByLabelText('Monto que sale (COP)'), '400000');
  await user.click(screen.getByRole('button', { name: 'Transferir' }));
  await new Promise((r) => setTimeout(r, 100));
  expect(api.post).not.toHaveBeenCalled();
});

// D41-3 (decisión documentada): muestra la consecuencia en la tasa.
it('teclear la tasa "4.000" no manda 4 pesos por dólar', async () => {
  const user = userEvent.setup();
  montar(<TransferModal isOpen onClose={() => {}} />);
  await screen.findAllByRole('option', { name: 'Dólares (USD)' });
  await user.selectOptions(screen.getByLabelText('Desde'), '1');
  await user.selectOptions(screen.getByLabelText('Hacia'), '3');
  await user.type(screen.getByLabelText('Monto que sale (COP)'), '400000');
  await user.click(screen.getByRole('button', { name: 'Indicar tasa' }));
  await user.type(screen.getByLabelText('Tasa (COP por 1 USD)'), '4.000');
  await user.click(screen.getByRole('button', { name: 'Transferir' }));
  await waitFor(() => expect(api.post).toHaveBeenCalled());
  const enviado = vi.mocked(api.post).mock.calls[0][1] as { exchange_rate: string };
  expect(Number(enviado.exchange_rate)).toBe(4000);
});

it('redimir un CDT que salió de una cuenta propone esa cuenta como destino', async () => {
  const cdt = {
    id: 5,
    name: 'CDT',
    currency: 'COP',
    maturity_on: '2026-01-01',
    source_account_id: 1,
  } as unknown as Cdt;
  montar(<CdtRedeemModal cdt={cdt} onClose={() => {}} />);
  await screen.findByRole('option', { name: 'Principal (COP)' });
  expect((screen.getByLabelText('Cuenta de destino (opcional)') as HTMLSelectElement).value).toBe(
    '1'
  );
});
