'use client';

import { useCallback } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import { useIdempotencyKey } from '@/lib/hooks/useIdempotencyKey';
import { queryKeys } from '@/lib/queryKeys';
import { getApiError } from '@/lib/utils';
import type { Transfer, TransferPayload } from '@/types/api';

/** Una transferencia mueve saldos de dos cuentas y puede tocar sobres y CDT vinculados (Fase 39,
 *  F4). NO toca presupuestos ni Analítica: las transferencias no son flujo. */
export function useInvalidateAfterTransfer() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.transactions.all() }),
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.all() }),
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.summary() }),
      queryClient.invalidateQueries({ queryKey: ['account'] }),
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.summary() }),
      queryClient.invalidateQueries({ queryKey: queryKeys.cdts.all() }),
      queryClient.invalidateQueries({ queryKey: queryKeys.funds.all() }),
      queryClient.invalidateQueries({ queryKey: queryKeys.funds.details() }),
    ]);
}

export function useCreateTransfer() {
  const invalidate = useInvalidateAfterTransfer();
  const { keyFor, renew } = useIdempotencyKey();
  return useMutation({
    mutationFn: async (payload: TransferPayload) =>
      (
        await api.post('transfers/', payload, {
          headers: { 'Idempotency-Key': keyFor(payload) },
        })
      ).data as Transfer,
    onSuccess: () => {
      renew();
      return invalidate();
    },
  });
}

export function useUpdateTransfer(id: number) {
  const invalidate = useInvalidateAfterTransfer();
  return useMutation({
    mutationFn: async (payload: TransferPayload) =>
      (await api.put(`transfers/${id}`, payload)).data as Transfer,
    // También en error: un 409 (vinculada a un CDT) se arregla re-leyendo la lista.
    onSettled: () => invalidate(),
  });
}

export function useDeleteTransfer() {
  const invalidate = useInvalidateAfterTransfer();
  return useMutation({
    mutationFn: async (id: number) => {
      await api.delete(`transfers/${id}`);
    },
    onSettled: () => invalidate(),
  });
}

/** Borrar una transferencia desde una lista, con sus avisos. Es estable: las filas están memorizadas (D50-18). */
export function useDeleteTransferWithToast() {
  const { mutate } = useDeleteTransfer();
  return useCallback(
    (id: number) =>
      mutate(id, {
        onSuccess: () => toast.success('Transferencia eliminada'),
        onError: (error) => toast.error(getApiError(error)),
      }),
    [mutate]
  );
}
