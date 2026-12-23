'use client';

import { useMemo } from 'react';
import { keepPreviousData } from '@tanstack/react-query';
import { PieChart } from 'lucide-react';
import Link from 'next/link';
import { formatCurrency, formatDateLabel } from '@/lib/utils';
import { useTransactions } from '@/lib/hooks/useTransactions';
import { useTimezone } from '@/lib/hooks/useTimezone';
import { useCategories } from '@/lib/hooks/useCategories';
import { useAppConfig } from '@/providers/AppConfigProvider';
import EmptyState from '@/components/ui/EmptyState';
import SectionCard from '@/components/ui/SectionCard';
import QueryErrorState from '@/components/ui/QueryErrorState';
import Skeleton from '@/components/ui/Skeleton';
import PlannedBadge from '@/components/funds/PlannedBadge';
import type { DateRange } from '@/lib/dateRanges';

interface RecentTransactionsSectionProps {
  /** Rango del mes visible como días `YYYY-MM-DD`, de `monthRange` (Fase 34 F3). */
  range: Pick<DateRange, 'start_date' | 'end_date'>;
  /** Fase 34 F1: `false` hasta que se conoce la zona del usuario (el rango depende de ella). */
  enabled?: boolean;
  /** Nombre del mes en minúscula (`"agosto"`): lo usan los mensajes de vacío y de error. */
  monthName: string;
  /** Link a `/transactions` filtrado al mes completo (trae `preset=custom`, H5). */
  viewAllHref: string;
}

/**
 * "Últimos movimientos" del dashboard: los 5 más recientes del mes visible (Fase 29 §F5.5).
 *
 * Antes era un `useQuery` inline contra `queryKeys.dashboard.recentTransactions()`, que solo se
 * invalidaba al crear transacciones (H8): editar o borrar dejaba la lista vieja. Ahora usa
 * `useTransactions`, que comparte la key `transactions.all()` que ya invalidan todas las
 * mutaciones, y acota por el rango del mes visible.
 *
 * Componente propio (riesgo R2 de la spec) para que la página no crezca: la lista, sus estados
 * de carga/error/vacío y el link "Ver todas" no dependen de nada del resto del dashboard.
 */
export default function RecentTransactionsSection({
  range,
  enabled = true,
  monthName,
  viewAllHref,
}: RecentTransactionsSectionProps) {
  const { config } = useAppConfig();
  const { displayTimezone } = useTimezone();

  // `useMemo` porque `params` entra en la query key: un objeto nuevo en cada render
  // generaría una key distinta y un refetch por render.
  const params = useMemo(
    () => ({ limit: 5, start_date: range.start_date, end_date: range.end_date }),
    [range.start_date, range.end_date]
  );

  const { data, isLoading, isError, refetch } = useTransactions(params, {
    // Fase 29 §F5.1 (User Story 9): la lista no vuelve al skeleton al navegar de mes.
    placeholderData: keepPreviousData,
    enabled,
  });

  const transactions = data?.items ?? [];
  const { data: categories } = useCategories();
  const categoryNames = useMemo(
    () => new Map((categories ?? []).map((c) => [c.id, c.name])),
    [categories]
  );

  return (
    <SectionCard
      title="Últimos movimientos"
      action={
        <Link href={viewAllHref} className="text-primary hover:text-primary/80 text-sm font-medium">
          Ver todos
        </Link>
      }
    >
      <div className="-mx-5 -mb-5 sm:-mx-6 sm:-mb-6">
        {isLoading || !enabled ? (
          <div className="divide-border/40 divide-y">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="flex items-center justify-between gap-4 p-4 sm:px-6">
                <div className="flex items-center gap-3">
                  <Skeleton className="h-10 w-10 rounded-full" />
                  <div className="space-y-2">
                    <Skeleton className="h-4 w-40" />
                    <Skeleton className="h-3 w-24" />
                  </div>
                </div>
                <Skeleton className="h-5 w-20" />
              </div>
            ))}
          </div>
        ) : isError ? (
          <QueryErrorState
            message={`No se pudieron cargar las transacciones de ${monthName}.`}
            onRetry={() => refetch()}
          />
        ) : transactions.length === 0 ? (
          <EmptyState
            icon={<PieChart size={48} className="opacity-20" />}
            message={`No hay transacciones en ${monthName}.`}
          />
        ) : (
          <div className="divide-border/40 divide-y">
            {transactions.map((tx) => {
              const isExpense = tx.type === 'expense';

              return (
                <div
                  key={tx.id}
                  className="hover:bg-surface-elevated flex items-center justify-between gap-3 p-3 transition-colors sm:gap-4 sm:p-4 sm:px-6"
                >
                  <div className="min-w-0">
                    <div className="flex min-w-0 items-center gap-2">
                      <p className="text-text truncate text-sm font-medium">
                        {tx.description || categoryNames.get(tx.category_id) || 'Sin categoría'}
                      </p>
                      {tx.fund_id != null && <PlannedBadge className="hidden sm:inline-flex" />}
                    </div>
                    <p className="text-text-muted mt-0.5 flex items-center gap-2 text-xs">
                      {formatDateLabel(tx.date, config.locale, displayTimezone)}
                      {tx.description && categoryNames.get(tx.category_id) && (
                        <span className="hidden truncate sm:inline">
                          · {categoryNames.get(tx.category_id)}
                        </span>
                      )}
                      {tx.fund_id != null && <PlannedBadge className="inline-flex sm:hidden" />}
                    </p>
                  </div>
                  <p
                    className={`shrink-0 font-sans text-sm font-semibold tabular-nums sm:text-base ${isExpense ? 'text-text' : 'text-primary'}`}
                  >
                    {isExpense ? '-' : '+'}
                    {/* Fase 29 §F5.5 (Q10): la moneda es la de la transacción, no la
                        preferida global — un gasto de 20 USD salía como $20 COP. Mismo
                        criterio que TransactionList.tsx. */}
                    {formatCurrency(tx.amount, tx.currency)}
                  </p>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </SectionCard>
  );
}
