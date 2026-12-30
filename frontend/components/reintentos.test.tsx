// @vitest-environment jsdom
// Fase 58: reintentos, edición sobre caché vieja y refresco al volver a la pestaña.
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { focusManager, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import FundDetailPage from '@/app/(dashboard)/funds/[id]/page';
import TransactionCaptureForm from '@/components/forms/TransactionCaptureForm';
import EditTransactionModal from '@/components/modals/EditTransactionModal';
import TransactionModal from '@/components/modals/TransactionModal';
import TransferModal from '@/components/modals/TransferModal';
import QueryProvider from '@/components/QueryProvider';
import { api } from '@/lib/api';
import type { Account, Category, Transaction } from '@/types/api';

vi.mock('@/lib/api', () => ({ api: { get: vi.fn(), post: vi.fn() } }));
vi.mock('next/navigation', () => ({
  useParams: () => ({ id: '5' }),
  useRouter: () => ({ push: vi.fn() }),
}));

const accounts = [
  { id: 1, name: 'Débito', currency: 'COP', type: 'debit' },
  { id: 2, name: 'Ahorros', currency: 'COP', type: 'debit' },
] as Account[];
const categories = [
  { id: 10, name: 'Ropa', type: 'expense', is_hidden: false, user_id: null },
] as Category[];
// La fila en caché dice 100.000; otro dispositivo ya la corrigió a 200.000.
const vieja = {
  id: 9,
  amount: '100000.00',
  currency: 'COP',
  type: 'expense',
  description: 'Zapatos',
  date: '2026-12-10T17:00:00Z',
  account_id: 1,
  category_id: 10,
} as unknown as Transaction;
const sobre = {
  id: 5,
  name: 'Viaje',
  account_id: 1,
  currency: 'COP',
  balance: '100000.00',
  kind: 'goal',
  status: 'active',
  required_contribution: null,
  entries: [],
  linked_expenses: [],
};

const get = vi.mocked(api.get);
const post = vi.mocked(api.post);
let respuestas: Record<string, unknown>;

beforeEach(() => {
  respuestas = {
    'accounts/': accounts,
    'categories/': categories,
    'funds/': [],
    'users/me': { timezone: 'America/Bogota' },
    'transactions/9': { ...vieja, amount: '200000.00' },
    'funds/5': sobre,
  };
  get.mockReset().mockImplementation(async (url: string) => {
    if (respuestas[url] === undefined) throw new Error(`GET sin simular: ${url}`);
    return { data: respuestas[url] };
  });
  post.mockReset().mockRejectedValue(new Error('Network Error'));
});
afterEach(() => {
  cleanup();
  focusManager.setFocused(undefined);
});

function montar(ui: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
  return userEvent.setup();
}

const claves = () => post.mock.calls.map((call) => call[2]?.headers?.['Idempotency-Key']);
const opcion = (label: string, valor: string) => ({ label, valor });

describe.each([
  {
    nombre: 'Nueva transacción',
    ui: <TransactionModal isOpen onClose={() => {}} />,
    boton: 'Guardar',
    selects: [opcion('Cuenta', '1'), opcion('Categoría', '10')],
    radio: undefined,
  },
  {
    nombre: 'Gasto rápido',
    ui: <TransactionCaptureForm onSuccess={() => {}} />,
    boton: 'Registrar',
    selects: [],
    radio: 'Ropa',
  },
  {
    nombre: 'Transferir',
    ui: <TransferModal isOpen onClose={() => {}} />,
    boton: 'Transferir',
    selects: [opcion('Desde', '1'), opcion('Hacia', '2')],
    radio: undefined,
  },
])('$nombre', ({ ui, boton, selects, radio }) => {
  it('reintentar lo mismo reusa la clave, y cambiar el monto lleva otra', async () => {
    const user = montar(ui);
    const enviar = async (veces: number) => {
      await user.click(screen.getByRole('button', { name: boton }));
      await waitFor(() => expect(post).toHaveBeenCalledTimes(veces));
      await waitFor(() =>
        expect(screen.getByRole('button', { name: boton }).hasAttribute('disabled')).toBe(false)
      );
    };
    if (radio) await user.click(await screen.findByRole('radio', { name: radio }));
    await screen.findAllByRole('option', { name: /Débito/ });
    if (boton === 'Guardar') await screen.findByRole('option', { name: 'Ropa' });
    for (const { label, valor } of selects) {
      await user.selectOptions(screen.getByLabelText(label), valor);
    }
    await user.type(screen.getByLabelText(/^(Valor|Monto que sale)/), '5000');
    await enviar(1);
    await enviar(2);
    await user.type(screen.getByLabelText(/^(Valor|Monto que sale)/), '0');
    await enviar(3);

    const [primera, reintento, otra] = claves();
    expect(primera).toEqual(expect.any(String));
    expect(reintento).toBe(primera);
    expect(otra).not.toBe(primera);
  });
});

it('después de guardar, registrar lo mismo otra vez lleva otra clave', async () => {
  post.mockResolvedValue({ data: { id: 1, type: 'expense' } });
  const user = montar(<TransactionCaptureForm onSuccess={() => {}} />);
  for (const veces of [1, 2]) {
    await user.click(await screen.findByRole('radio', { name: 'Ropa' }));
    await user.type(screen.getByLabelText('Valor'), '5000');
    await user.click(screen.getByRole('button', { name: 'Registrar' }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(veces));
    await waitFor(() =>
      expect((screen.getByLabelText('Valor') as HTMLInputElement).value).toBe('')
    );
  }
  expect(claves()[0]).not.toBe(claves()[1]);
});

describe('editar una transacción', () => {
  const editar = (onSave = vi.fn()) => ({
    onSave,
    user: montar(
      <EditTransactionModal
        isOpen
        transaction={vieja}
        accounts={accounts}
        categories={categories}
        isSaving={false}
        onClose={() => {}}
        onSave={onSave}
      />
    ),
  });

  it('cambiar solo la descripción no reenvía el monto viejo de la caché', async () => {
    const { onSave, user } = editar();
    await user.type(await screen.findByLabelText('Descripción'), ' de cuero');
    await user.click(screen.getByRole('button', { name: 'Guardar' }));
    const [payload, previous] = onSave.mock.calls[0];
    expect(payload).toMatchObject({ amount: 200000, description: 'Zapatos de cuero' });
    expect(previous.amount).toBe('200000.00');
  });

  it('si no se puede releer, no deja editar y ofrece reintentar', async () => {
    const actual = respuestas['transactions/9'];
    delete respuestas['transactions/9'];
    const { user } = editar();
    const reintentar = await screen.findByRole('button', { name: /reintentar/i });
    expect(screen.queryByLabelText('Descripción')).toBeNull();
    respuestas['transactions/9'] = actual;
    await user.click(reintentar);
    await screen.findByLabelText('Descripción');
  });
});

it('volver a la pestaña refresca, y si falla no cierra el formulario abierto', async () => {
  focusManager.setFocused(false);
  render(
    <QueryProvider>
      <FundDetailPage />
    </QueryProvider>
  );
  const user = userEvent.setup();
  await user.click(await screen.findByRole('button', { name: /Aportar/ }));
  await user.type(screen.getByLabelText(/Monto/), '7000');

  const lecturas = () => get.mock.calls.filter(([url]) => url === 'funds/5').length;
  const antes = lecturas();
  // Un 404 no se reintenta: la consulta queda en error, con los datos anteriores.
  get.mockRejectedValue(
    Object.assign(new Error('404'), { isAxiosError: true, response: { status: 404 } })
  );
  focusManager.setFocused(true);
  await waitFor(() => expect(lecturas()).toBe(antes + 1));
  await new Promise((resolve) => setTimeout(resolve, 50));
  expect((screen.getByLabelText(/Monto/) as HTMLInputElement).value).toMatch(/7.?000/);
});
