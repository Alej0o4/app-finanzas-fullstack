// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import FabManager from './FabManager';
import { api } from '@/lib/api';
import type { Account, Category } from '@/types/api';

vi.mock('@/lib/api', () => ({ api: { get: vi.fn(), post: vi.fn() } }));

const accounts = [
  { id: 1, name: 'Débito', currency: 'COP', type: 'debit' },
  { id: 2, name: 'Ahorros', currency: 'COP', type: 'debit' },
] as Account[];
const categories = [
  { id: 10, name: 'Ropa', type: 'expense', is_hidden: false, user_id: null },
] as Category[];

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.get).mockImplementation(async (url: string) => {
    if (url === 'accounts/') return { data: accounts };
    if (url === 'categories/') return { data: categories };
    if (url === 'funds/') return { data: [] };
    if (url === 'users/me') return { data: { timezone: 'America/Bogota' } };
    return { data: [] };
  });
  vi.mocked(api.post).mockResolvedValue({
    data: { id: 1, type: 'expense', amount: '50000', currency: 'COP', fund_id: null },
  });
});
afterEach(cleanup);

async function abrir(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole('button', { name: 'Registrar movimiento' }));
  await user.click(screen.getByRole('button', { name: 'Nueva transacción' }));
  await screen.findByRole('option', { name: 'Ropa' });
}

const valor = (label: string) => (screen.getByLabelText(label) as HTMLInputElement).value;

/** Abre "Nueva transacción", la llena con otra fecha y la cierra con `boton`. */
async function llenarYReabrir(boton: 'Guardar' | 'Cancelar') {
  const user = userEvent.setup();
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <FabManager />
    </QueryClientProvider>
  );
  await abrir(user);
  const hoy = valor('Fecha');
  await user.type(screen.getByLabelText('Valor'), '50000');
  await user.type(screen.getByLabelText('Descripción'), 'Zapatos');
  await user.selectOptions(screen.getByLabelText('Cuenta'), '1');
  await user.selectOptions(screen.getByLabelText('Categoría'), '10');
  await user.clear(screen.getByLabelText('Fecha'));
  await user.type(screen.getByLabelText('Fecha'), '2026-11-15');
  await user.click(screen.getByRole('button', { name: boton }));
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  await abrir(user);
  return { user, hoy };
}

describe('FabManager, "Nueva transacción" (QA-045)', () => {
  it.each(['Guardar', 'Cancelar'] as const)(
    'al reabrir tras %s sale vacía y con la fecha de hoy',
    async (boton) => {
      const { hoy } = await llenarYReabrir(boton);
      expect({
        valor: valor('Valor'),
        descripcion: valor('Descripción'),
        cuenta: valor('Cuenta'),
        categoria: valor('Categoría'),
        fecha: valor('Fecha'),
      }).toEqual({ valor: '', descripcion: '', cuenta: '', categoria: '', fecha: hoy });
    }
  );

  it('un Guardar al reabrir no repite el movimiento anterior', async () => {
    const { user } = await llenarYReabrir('Guardar');
    await user.click(screen.getByRole('button', { name: 'Guardar' }));
    await screen.findByText('Elige una cuenta.');
    expect(api.post).toHaveBeenCalledTimes(1);
  });

  it('un guardado que responde tarde no cierra el formulario abierto después', async () => {
    let responder = (value: unknown) => void value;
    vi.mocked(api.post).mockReturnValue(new Promise((resolve) => (responder = resolve)));
    const user = userEvent.setup();
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <FabManager />
      </QueryClientProvider>
    );
    await abrir(user);
    await user.type(screen.getByLabelText('Valor'), '50000');
    await user.selectOptions(screen.getByLabelText('Cuenta'), '1');
    await user.selectOptions(screen.getByLabelText('Categoría'), '10');
    await user.click(screen.getByRole('button', { name: 'Guardar' }));
    await user.click(screen.getByRole('button', { name: 'Cancelar' }));
    await abrir(user);
    await user.type(screen.getByLabelText('Valor'), '700');
    responder({ data: { id: 1, type: 'expense', amount: '50000', currency: 'COP' } });
    await waitFor(() => expect(qc.isMutating()).toBe(0));
    expect(valor('Valor')).toBe('700');
  });
});
