// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import FundMovementModal from '@/components/funds/FundMovementModal';
import { api } from '@/lib/api';
import type { Fund } from '@/types/api';

vi.mock('@/lib/api', () => ({ api: { post: vi.fn() } }));

const post = vi.mocked(api.post);
const fund = {
  id: 7,
  name: 'Viaje',
  currency: 'COP',
  balance: '100000.00',
  required_contribution: null,
} as unknown as Fund;
const keys = () => post.mock.calls.map((call) => call[2]?.headers?.['Idempotency-Key']);

beforeEach(() => {
  post.mockReset().mockRejectedValue(new Error('Network Error'));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <FundMovementModal fund={fund} mode="contribution" onClose={() => {}} />
    </QueryClientProvider>
  );
});
afterEach(cleanup);

it('reusa la clave al reintentar lo mismo y la cambia si cambian los datos', async () => {
  const user = userEvent.setup();
  const submit = async (calls: number) => {
    await user.click(screen.getByRole('button', { name: 'Aportar' }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(calls));
    await screen.findByRole('alert');
  };
  await user.type(screen.getByLabelText(/Monto/), '5000');
  await submit(1);
  await submit(2);
  await user.type(screen.getByLabelText(/Nota/), 'prima');
  await submit(3);

  const [first, retry, changed] = keys();
  expect(first).toBeTruthy();
  expect(retry).toBe(first);
  expect(changed).not.toBe(first);
});
