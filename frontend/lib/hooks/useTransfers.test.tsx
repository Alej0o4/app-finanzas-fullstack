// @vitest-environment jsdom
import { renderHook } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { beforeEach, expect, it, vi } from 'vitest';
import { useCreateTransfer, useDeleteTransfer, useUpdateTransfer } from './useTransfers';
import { queryKeys } from '@/lib/queryKeys';
import { api } from '@/lib/api';

vi.mock('@/lib/api', () => ({ api: { post: vi.fn(), put: vi.fn(), delete: vi.fn() } }));

const payload = { from_account_id: 1, to_account_id: 2, amount_out: 1 };

beforeEach(() => {
  vi.mocked(api.post).mockResolvedValue({ data: {} });
  vi.mocked(api.put).mockResolvedValue({ data: {} });
  vi.mocked(api.delete).mockResolvedValue({ data: {} });
});

// QA-049: el saldo de /accounts/[id] sale de ['account', id], fuera del prefijo ['accounts'].
it.each([
  ['crear', () => useCreateTransfer(), payload],
  ['editar', () => useUpdateTransfer(9), payload],
  ['borrar', () => useDeleteTransfer(), 9],
])('%s una transferencia invalida el detalle de sus cuentas', async (_accion, useHook, arg) => {
  const qc = new QueryClient();
  qc.setQueryData(queryKeys.accounts.byId('1'), { balance: '1000000' });
  const { result } = renderHook(
    () => useHook() as { mutateAsync: (arg: unknown) => Promise<unknown> },
    {
      wrapper: ({ children }) => <QueryClientProvider client={qc}>{children}</QueryClientProvider>,
    }
  );
  await result.current.mutateAsync(arg);
  expect(qc.getQueryState(queryKeys.accounts.byId('1'))?.isInvalidated).toBe(true);
});
