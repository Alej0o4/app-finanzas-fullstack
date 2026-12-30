'use client';

import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';
import type { CategoryMonthlyAverage, PaginatedResponse, Transaction } from '@/types/api';

/** Tamaño de página de la lista del panel (D42-7, mismo criterio que el detalle de categoría). */
export const DETAIL_PAGE_SIZE = 20;

interface CategoryMonthlyAverageParams {
  categoryId: number;
  /** Día `YYYY-MM-DD` del inicio del período visto. */
  periodStart: string;
  /** Mismo `type`/`neto` que la dona, para que el promedio sea de la misma medida que la rebanada. */
  type: 'income' | 'expense';
  neto: boolean;
  currency: string;
  /** `'all'` o el id de la cuenta, como en la URL de Analítica. */
  accountFilter: string;
  enabled: boolean;
}

/** Promedio mensual de 6 meses de una categoría (`GET /dashboard/category-monthly-average`). El
 *  cálculo es del backend; `average` es `null` sin historia previa. */
export function useCategoryMonthlyAverage({
  categoryId,
  periodStart,
  type,
  neto,
  currency,
  accountFilter,
  enabled,
}: CategoryMonthlyAverageParams) {
  return useQuery({
    queryKey: queryKeys.analytics.categoryMonthlyAverage(
      categoryId,
      periodStart,
      type,
      neto,
      accountFilter,
      currency
    ),
    enabled,
    queryFn: async () => {
      const res = await api.get('dashboard/category-monthly-average', {
        params: {
          category_id: categoryId,
          period_start: periodStart,
          type,
          neto: neto || undefined,
          currency,
          account_id: accountFilter !== 'all' ? Number(accountFilter) : undefined,
        },
      });
      return res.data as CategoryMonthlyAverage;
    },
  });
}

export interface DetailTransactionsFilters {
  /** Sin categoría para la barra del flujo de caja. */
  category_id?: number;
  /** Días `YYYY-MM-DD` inclusivos, en la zona del usuario. */
  start_date: string;
  end_date: string;
  currency: string;
  account_id?: number;
  /** Fase 61: categorías ocultas en la dona, para que la lista de una barra cuadre con su total. */
  exclude_category_id?: number[];
  /** Ausente en modo neto y en la barra del flujo. */
  type?: 'income' | 'expense';
}

/** Lista paginada del panel (`GET /transactions/`, 20 por página + «Cargar más»). `total` de la
 *  primera página es el conteo de «Movimientos»; el frontend no cuenta ni suma. */
export function useDetailTransactions(filters: DetailTransactionsFilters, enabled: boolean) {
  return useInfiniteQuery({
    queryKey: queryKeys.analytics.detailTransactions({ ...filters }),
    enabled,
    initialPageParam: 0,
    queryFn: async ({ pageParam }) => {
      const res = await api.get('transactions/', {
        params: { ...filters, skip: pageParam, limit: DETAIL_PAGE_SIZE },
        // Sin esto axios manda `exclude_category_id[]=3`, que el backend ignora sin error.
        paramsSerializer: { indexes: null },
      });
      return res.data as PaginatedResponse<Transaction>;
    },
    getNextPageParam: (lastPage, pages) => {
      const loaded = pages.reduce((count, page) => count + page.items.length, 0);
      return loaded < lastPage.total ? loaded : undefined;
    },
  });
}
