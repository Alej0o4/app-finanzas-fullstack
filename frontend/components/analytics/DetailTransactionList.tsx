'use client';

import type { InfiniteData } from '@tanstack/react-query';
import { formatCurrency, formatDateLabel } from '@/lib/utils';
import { useAppConfig } from '@/providers/AppConfigProvider';
import { useTimezone } from '@/lib/hooks/useTimezone';
import { useCategories } from '@/lib/hooks/useCategories';
import Button from '@/components/ui/Button';
import QueryErrorState from '@/components/ui/QueryErrorState';
import Skeleton from '@/components/ui/Skeleton';
import type { PaginatedResponse, Transaction } from '@/types/api';

interface DetailTransactionListProps {
  data: InfiniteData<PaginatedResponse<Transaction>> | undefined;
  isPending: boolean;
  isError: boolean;
  onRetry: () => void;
  hasNextPage: boolean;
  isFetchingNextPage: boolean;
  onLoadMore: () => void;
}

/**
 * Lista de solo lectura del panel de detalle de Analítica (Fase 42, D42-7): sin editar ni borrar
 * (eso se hace en Transacciones, desde el enlace del pie). Muestra lo que el backend devolvió: no
 * suma ni cuenta nada en el cliente.
 */
export default function DetailTransactionList({
  data,
  isPending,
  isError,
  onRetry,
  hasNextPage,
  isFetchingNextPage,
  onLoadMore,
}: DetailTransactionListProps) {
  const { config } = useAppConfig();
  const { displayTimezone } = useTimezone();
  const { data: categories } = useCategories();

  if (isPending) {
    return (
      <div className="space-y-3 py-2" aria-busy="true">
        {Array.from({ length: 5 }, (_, i) => (
          <Skeleton key={i} className="h-10" />
        ))}
      </div>
    );
  }
  if (isError && !data) {
    return (
      <QueryErrorState
        message="No se pudieron cargar los movimientos."
        onRetry={onRetry}
        className="p-6!"
      />
    );
  }

  const items = data?.pages.flatMap((page) => page.items) ?? [];
  if (items.length === 0) {
    return (
      <p className="text-text-muted py-8 text-center text-sm">Sin movimientos en este período.</p>
    );
  }

  return (
    <div>
      <ul className="divide-border/40 divide-y">
        {items.map((tx) => {
          const isExpense = tx.type === 'expense';
          const category = categories?.find((c) => c.id === tx.category_id);
          return (
            <li key={tx.id} className="flex items-start justify-between gap-3 py-3 text-sm">
              <div className="min-w-0">
                <p className="text-text truncate font-medium">
                  {tx.description || category?.name || 'Sin descripción'}
                </p>
                <p className="text-text-muted text-xs">
                  {formatDateLabel(tx.date, config.locale, displayTimezone)}
                  {tx.description && category ? ` · ${category.name}` : ''}
                </p>
              </div>
              <p
                className={`shrink-0 font-semibold tabular-nums ${isExpense ? 'text-text' : 'text-primary'}`}
              >
                {isExpense ? '-' : '+'}
                {formatCurrency(tx.amount, tx.currency)}
              </p>
            </li>
          );
        })}
      </ul>
      {hasNextPage && (
        <div className="flex justify-center py-4">
          <Button
            variant="secondary"
            size="sm"
            onClick={onLoadMore}
            disabled={isFetchingNextPage}
            loading={isFetchingNextPage}
          >
            {isFetchingNextPage ? 'Cargando...' : 'Cargar más'}
          </Button>
        </div>
      )}
    </div>
  );
}
