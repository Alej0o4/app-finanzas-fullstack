// @vitest-environment jsdom
// Aviso al reanudar una regla (Fase 59, D59-1).
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import RecurringFormModal from './RecurringFormModal';
import RecurringRuleCard from './RecurringRuleCard';
import ConfirmDialog from '@/components/ui/ConfirmDialog';
import { api } from '@/lib/api';
import { useConfirmStore } from '@/store/useConfirmStore';
import type { Account, Category, RecurringRule, RecurringSuggestion } from '@/types/api';

vi.mock('@/lib/api', () => ({ api: { get: vi.fn(), put: vi.fn(), post: vi.fn() } }));

const regla = {
  id: 7,
  name: 'Arriendo',
  type: 'expense',
  amount: '1500000',
  currency: 'COP',
  frequency: 'monthly',
  next_date: '2026-10-05',
  status: 'paused',
  monthly_equivalent: '1500000',
  resume_discards: 0,
} as RecurringRule;

const pintar = (ui: React.ReactNode) =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      {ui}
      <ConfirmDialog />
    </QueryClientProvider>
  );
const tarjeta = (extra: Partial<RecurringRule>) =>
  pintar(<RecurringRuleCard rule={{ ...regla, ...extra }} onEdit={vi.fn()} onLink={vi.fn()} />);

beforeEach(() => {
  vi.mocked(api.get).mockReset().mockResolvedValue({ data: [] });
  vi.mocked(api.put).mockReset().mockResolvedValue({ data: regla });
  vi.mocked(api.post).mockReset().mockResolvedValue({ data: regla });
});
afterEach(() => {
  useConfirmStore.getState().cancel();
  cleanup();
});

it('avisa cuántas vencidas se descartan y solo reanuda al confirmar', async () => {
  const user = userEvent.setup();
  tarjeta({ resume_discards: 3 });
  await user.click(screen.getByRole('button', { name: 'Reanudar' }));
  expect(screen.getByRole('alertdialog').textContent).toContain('3 ocurrencias vencidas');
  await user.click(screen.getByRole('button', { name: 'Cancelar' }));
  expect(api.put).not.toHaveBeenCalled();

  await user.click(screen.getByRole('button', { name: 'Reanudar' }));
  await user.click(screen.getAllByRole('button', { name: 'Reanudar' }).at(-1)!);
  await waitFor(() => expect(api.put).toHaveBeenCalledWith('recurring/7', { status: 'active' }));
});

it('con una sola usa el singular', async () => {
  tarjeta({ resume_discards: 1 });
  await userEvent.click(screen.getByRole('button', { name: 'Reanudar' }));
  expect(screen.getByRole('alertdialog').textContent).toContain('1 ocurrencia vencida');
});

it('sin vencidas reanuda sin preguntar, y pausar tampoco pregunta', async () => {
  tarjeta({});
  await userEvent.click(screen.getByRole('button', { name: 'Reanudar' }));
  await waitFor(() => expect(api.put).toHaveBeenCalledWith('recurring/7', { status: 'active' }));
  cleanup();
  tarjeta({ status: 'active' });
  await userEvent.click(screen.getByRole('button', { name: 'Pausar' }));
  await waitFor(() =>
    expect(api.put).toHaveBeenLastCalledWith('recurring/7', { status: 'paused' })
  );
  expect(screen.queryByRole('alertdialog')).toBeNull();
});

it('al aceptar una sugerencia manda el nombre del cargo aunque se cambie (D59-6)', async () => {
  const user = userEvent.setup();
  pintar(
    <RecurringFormModal
      suggestion={
        {
          name: 'Seguro carro',
          account_id: 1,
          category_id: 10,
          currency: 'COP',
          amount: '600000',
          last_date: '2026-02-20',
          suggested_start_date: '2027-02-20',
        } as RecurringSuggestion
      }
      accounts={[{ id: 1, name: 'Débito', currency: 'COP', type: 'debit' } as Account]}
      categories={[{ id: 10, name: 'Transporte', type: 'expense' } as Category]}
      onClose={vi.fn()}
    />
  );
  const nombre = screen.getByLabelText('Nombre');
  await user.clear(nombre);
  await user.type(nombre, 'SOAT');
  await user.click(screen.getByRole('button', { name: /crear/i }));
  await waitFor(() =>
    expect(api.post).toHaveBeenCalledWith(
      'recurring/',
      expect.objectContaining({ name: 'SOAT', source_name: 'Seguro carro' })
    )
  );
});
