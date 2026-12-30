// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import CdtRedeemModal from './CdtRedeemModal';
import { api } from '@/lib/api';
import type { Account, Cdt } from '@/types/api';

vi.mock('@/lib/api', () => ({ api: { get: vi.fn(), post: vi.fn() } }));

const accounts = [
  { id: 1, name: 'Principal', currency: 'COP', type: 'debit' },
  { id: 3, name: 'Dólares', currency: 'USD', type: 'debit' },
] as Account[];
const AVISO = /deja de contar en tu patrimonio/;

let responderCuentas: () => Promise<{ data: Account[] }>;

beforeEach(() => {
  vi.clearAllMocks();
  responderCuentas = async () => ({ data: accounts });
  vi.mocked(api.get).mockImplementation(async (url: string) => {
    if (url === 'accounts/') return responderCuentas();
    if (url === 'users/me') return { data: { timezone: 'America/Bogota' } };
    throw new Error(`GET sin simular: ${url}`);
  });
  vi.mocked(api.post).mockResolvedValue({ data: {} });
});
afterEach(cleanup);

function montar(source_account_id: number | null) {
  const cdt = {
    id: 5,
    name: 'CDT',
    currency: 'COP',
    maturity_on: '2026-01-01',
    source_account_id,
  } as unknown as Cdt;
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <CdtRedeemModal cdt={cdt} onClose={() => {}} />
    </QueryClientProvider>
  );
  return userEvent.setup();
}

const destino = () => screen.getByLabelText('Cuenta de destino (opcional)') as HTMLSelectElement;
const redimir = () => screen.getByRole('button', { name: 'Redimir' }) as HTMLButtonElement;

describe('CdtRedeemModal: cuenta de destino (QA-046)', () => {
  it('propone la cuenta de la que salió el CDT y la envía', async () => {
    const user = montar(1);
    await screen.findByRole('option', { name: 'Principal (COP)' });
    expect(destino().value).toBe('1');
    expect(screen.queryByText(AVISO)).toBeNull();
    await user.click(redimir());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    expect(vi.mocked(api.post).mock.calls[0][1]).toMatchObject({ account_id: 1 });
  });

  it('avisa si se elige "Ninguna" en un CDT vinculado, y la respeta', async () => {
    const user = montar(1);
    await screen.findByRole('option', { name: 'Principal (COP)' });
    await user.selectOptions(destino(), '');
    expect(screen.getByText(AVISO)).toBeTruthy();
    await user.click(redimir());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    expect(vi.mocked(api.post).mock.calls[0][1]).not.toHaveProperty('account_id');
  });

  it.each([
    ['borrada', 99],
    ['en otra moneda', 3],
  ])('si la cuenta de origen está %s queda "Ninguna" con el aviso', async (_caso, id) => {
    montar(id);
    await screen.findByRole('option', { name: 'Principal (COP)' });
    expect(destino().value).toBe('');
    expect(screen.getByText(AVISO)).toBeTruthy();
  });

  it('un CDT sin cuenta de origen sigue en "Ninguna", sin aviso', async () => {
    montar(null);
    await screen.findByRole('option', { name: 'Principal (COP)' });
    expect(destino().value).toBe('');
    expect(screen.queryByText(AVISO)).toBeNull();
  });

  it('un CDT vinculado no se puede redimir hasta saber sus cuentas', async () => {
    responderCuentas = () => new Promise(() => {});
    montar(1);
    expect(redimir().disabled).toBe(true);
    expect(screen.queryByText(AVISO)).toBeNull();
  });
});
