'use client';

import {
  useMutation,
  useQueries,
  useQuery,
  useQueryClient,
  type UseQueryOptions,
  type UseQueryResult,
} from '@tanstack/react-query';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import { fundSpendNotice } from '@/lib/fundSpendNotice';
import { invalidateAfterTransactionChange } from '@/lib/invalidateAfterTransactionChange';
import { queryKeys } from '@/lib/queryKeys';
import { getApiError } from '@/lib/utils';
import type {
  Movement,
  PaginatedResponse,
  Transaction,
  UpdateTransactionPayload,
} from '@/types/api';

type TransactionsQueryKey = readonly ['transactions', Record<string, unknown>];

/** Opciones de `useQuery` que el caller puede pasar. `queryKey` y `queryFn` los fija el hook. */
type TransactionsQueryOptions = Omit<
  UseQueryOptions<
    PaginatedResponse<Transaction>,
    Error,
    PaginatedResponse<Transaction>,
    TransactionsQueryKey
  >,
  'queryKey' | 'queryFn'
>;

/** Feed paginado y filtrado de transacciones (`GET /transactions/`). `params` es el
 *  mismo objeto de query params que ya arma transactions/page.tsx (skip, limit,
 *  account_id, category_id, start_date, end_date) — Fase 25 §25.4.
 *
 *  `options` son opciones de `useQuery` (p. ej. `enabled`). */
export function useTransactions(
  params: Record<string, unknown>,
  options?: TransactionsQueryOptions
) {
  return useQuery({
    queryKey: queryKeys.transactions.filtered(params),
    queryFn: async () => {
      const response = await api.get('transactions/', { params });
      return response.data as PaginatedResponse<Transaction>;
    },
    ...options,
  });
}

/** Une las páginas cargadas. Un movimiento puede salir en dos páginas mientras se refrescan (al
 *  borrar uno, los demás se corren), y los ids se repiten entre transacciones y transferencias: la
 *  identidad es `kind-id`. Fuera del hook para que TanStack memorice el resultado de `combine`. */
function combineMovementPages(pages: UseQueryResult<PaginatedResponse<Movement>>[]) {
  const seen = new Set<string>();
  const items: Movement[] = [];
  for (const page of pages) {
    for (const item of page.data?.items ?? []) {
      const key = `${item.kind}-${item.id}`;
      if (seen.has(key)) continue;
      seen.add(key);
      items.push(item);
    }
  }
  // El total de la respuesta más reciente: si cambió desde otro dispositivo, el de la primera página
  // dejaría "Cargar más" pidiendo páginas vacías.
  const latest = pages.reduce<(typeof pages)[number] | undefined>(
    (newest, page) =>
      page.data && page.dataUpdatedAt >= (newest?.dataUpdatedAt ?? 0) ? page : newest,
    undefined
  );
  return {
    items,
    total: latest?.data?.total ?? 0,
    /** Primera carga, sin datos aún. Un refresco en segundo plano no la activa. */
    isLoading: pages.some((page) => page.isLoading),
    isFetching: pages.some((page) => page.isFetching),
    isLoadingMore:
      pages.length > 1 && !pages[pages.length - 1].data && pages.some((p) => p.isFetching),
    error: pages.find((page) => page.isError)?.error ?? null,
  };
}

/**
 * Feed mixto transacciones + transferencias (`GET /movements/`, Fase 39), una query por página:
 * una invalidación refresca todas las cargadas y no solo la última. Mismos filtros que
 * `useTransactions` más `include_transfers`. Cada item trae `kind`.
 */
export function useMovementPages(
  filters: Record<string, unknown>,
  { pageCount, pageSize, enabled }: { pageCount: number; pageSize: number; enabled: boolean }
) {
  const queryClient = useQueryClient();
  const pages = useQueries({
    queries: Array.from({ length: pageCount }, (_, page) => {
      const params = { ...filters, skip: page * pageSize, limit: pageSize };
      return {
        queryKey: queryKeys.transactions.movements(params),
        queryFn: async () => {
          // Sin `indexes: null` axios manda `category_id[]=3`, que el backend ignora sin error.
          const response = await api.get('movements/', {
            params,
            paramsSerializer: { indexes: null },
          });
          return response.data as PaginatedResponse<Movement>;
        },
        enabled,
      };
    }),
    combine: combineMovementPages,
  });
  /** Vuelve a pedir solo las páginas que fallaron. */
  const retry = () =>
    void queryClient.refetchQueries({
      queryKey: ['transactions', 'movements'],
      type: 'active',
      predicate: (query) => query.state.status === 'error',
    });
  return { ...pages, retry };
}

/**
 * Una transacción recién leída (`GET /transactions/{id}`), para editarla (D58-3). Se pide al abrir y no se
 * refresca con el formulario abierto: cambiaría los valores con los que se compara lo que se edita.
 */
export function useTransaction(id: number, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.transactions.byId(id),
    enabled,
    queryFn: async () => (await api.get(`transactions/${id}`)).data as Transaction,
    staleTime: Infinity,
    gcTime: 0,
  });
}

/** Editar una transacción. `previous` es la fila antes del cambio, para el aviso del sobre. */
export function useUpdateTransaction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      payload,
    }: {
      payload: UpdateTransactionPayload;
      previous: Transaction | null;
    }) => (await api.put(`transactions/${payload.id}`, payload)).data as Transaction,
    onSuccess: (updated, { payload, previous }) => {
      // Antes de invalidar: el nombre del sobre sale del caché de la lista de sobres.
      const description = fundSpendNotice(queryClient, updated, payload.fund_id, previous);
      void invalidateAfterTransactionChange(queryClient);
      toast.success('Transacción actualizada', { description });
    },
    onError: (error) => toast.error(getApiError(error)),
  });
}

export function useDeleteTransaction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => {
      await api.delete(`transactions/${id}`);
    },
    onSuccess: () => {
      void invalidateAfterTransactionChange(queryClient);
      toast.success('Transacción eliminada');
    },
    onError: (error) => toast.error(getApiError(error)),
  });
}
