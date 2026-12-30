'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import type { RefObject } from 'react';
import DetailPanel from '@/components/DetailPanel';
import DetailTransactionList from '@/components/analytics/DetailTransactionList';
import Skeleton from '@/components/ui/Skeleton';
import { api } from '@/lib/api';
import { clipBucketRange, transactionsHref, type DetalleTarget } from '@/lib/analyticsDetail';
import type { AnalyticsPeriod } from '@/lib/dateRanges';
import { formatMonthLabel } from '@/lib/dateRanges';
import {
  useCategoryMonthlyAverage,
  useDetailTransactions,
  type DetailTransactionsFilters,
} from '@/lib/hooks/useAnalyticsDetail';
import { queryKeys } from '@/lib/queryKeys';
import { formatCurrency } from '@/lib/utils';
import type { BudgetProgress } from '@/types/api';

/** Datos de la rebanada tocada, ya calculados para la dona: el panel no vuelve a sumar ni a
 *  calcular porcentajes (D42-7, «el total del encabezado es exactamente el de la rebanada»). */
export interface DetailCategorySlice {
  name: string;
  /** `total` del backend, convertido con `Number()` sin operar sobre él. */
  value: number;
  /** % que la dona muestra para la rebanada. */
  percentage: number;
  /** Texto de la referencia del %: «del ingreso total» o «del subtotal». */
  percentageReference: string;
  /** Color de la rebanada (el mismo de la dona y la leyenda). */
  color: string;
}

/** Barra del flujo de caja tocada, tal como la entregó el backend (`net` incluido). */
export interface DetailBucket {
  date_label: string;
  income: number | string;
  expense: number | string;
  net: number | string;
}

interface AnalyticsDetailPanelProps {
  target: DetalleTarget;
  /** Rebanada de la dona cuando `target` es una categoría. */
  slice?: DetailCategorySlice;
  /** Barra cuando `target` es un bucket. */
  bucket?: DetailBucket;
  onClose: () => void;
  fallbackFocusRef: RefObject<HTMLElement | null>;
  currency: string;
  /** `'all'` o el id de la cuenta, como en la URL de Analítica. */
  accountFilter: string;
  period: AnalyticsPeriod;
  /** Rango visto (`YYYY-MM-DD`, inclusivo): el de la dona y el flujo de caja. */
  rangeStart: string;
  rangeEnd: string;
  /** Tipo y modo de la dona, para que el promedio y la lista midan lo mismo que la rebanada. */
  categoryType: 'income' | 'expense';
  netMode: boolean;
  /** Fase 61: categorías ocultas en la dona; los totales de una barra ya vienen sin ellas. */
  excludedCategoryIds?: number[];
}

function Stat({
  label,
  value,
  hint,
  loading,
}: {
  label: string;
  value: string;
  hint?: string;
  loading?: boolean;
}) {
  return (
    <div className="bg-surface-elevated min-w-0 rounded-xl px-3 py-2">
      <p className="text-text-muted truncate text-[11px]">{label}</p>
      {loading ? (
        <Skeleton className="mt-1 h-5 w-full" />
      ) : (
        <p className="text-text truncate text-sm font-semibold tabular-nums" title={value}>
          {value}
        </p>
      )}
      {hint && !loading && <p className="text-text-muted truncate text-[10px]">{hint}</p>}
    </div>
  );
}

/** «5 de diciembre de 2026» para un `date_label` de día, o «Diciembre 2026» para uno de mes. */
function formatBucketTitle(dateLabel: string): string {
  const parts = dateLabel.split('-').map(Number);
  if (parts.length === 2) return formatMonthLabel(parts[0], parts[1]);
  return new Intl.DateTimeFormat('es-CO', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(Date.UTC(parts[0], parts[1] - 1, parts[2])));
}

/**
 * Contenido del panel de detalle de Analítica (Fase 42): resuelve qué mostrar para una categoría de
 * la dona o una barra del flujo de caja, y lo enchufa en `DetailPanel`. Solo lectura. Las cifras
 * vienen del backend o de lo que la página ya cargó; aquí no se suma, resta ni promedia dinero.
 */
export default function AnalyticsDetailPanel(props: AnalyticsDetailPanelProps) {
  if (props.target.kind === 'category' && props.slice) {
    return <CategoryDetail {...props} categoryId={props.target.categoryId} slice={props.slice} />;
  }
  if (props.target.kind === 'bucket' && props.bucket) {
    return <BucketDetail {...props} bucket={props.bucket} />;
  }
  return null;
}

function CategoryDetail({
  categoryId,
  slice,
  onClose,
  fallbackFocusRef,
  currency,
  accountFilter,
  period,
  rangeStart,
  rangeEnd,
  categoryType,
  netMode,
}: AnalyticsDetailPanelProps & { categoryId: number; slice: DetailCategorySlice }) {
  const type = netMode ? 'expense' : categoryType;
  const accountId = accountFilter !== 'all' ? Number(accountFilter) : undefined;

  const filters: DetailTransactionsFilters = {
    category_id: categoryId,
    start_date: rangeStart,
    end_date: rangeEnd,
    currency,
    account_id: accountId,
    // La lista usa el `type` de la dona; en modo neto no se pasa (el neto mezcla ingresos y gastos).
    type: netMode ? undefined : categoryType,
  };
  const list = useDetailTransactions(filters, true);
  const average = useCategoryMonthlyAverage({
    categoryId,
    periodStart: rangeStart,
    type,
    neto: netMode,
    currency,
    accountFilter,
    enabled: true,
  });

  // Presupuesto: solo con un mes como período y si la categoría tiene uno (D42-7).
  // Con filtro de cuenta se oculta: `budgets-progress` es global y el Total de la rebanada sí está
  // filtrado por cuenta, así que se contradirían. Key y params (`year`, `month`) son los del
  // dashboard para ese mes (salvo el mes en curso, que allí va sin segmento: entrada propia).
  const showBudget = period === 'month' && accountFilter === 'all';
  const budgetMonth = rangeStart.slice(0, 7);
  const budgets = useQuery({
    queryKey: queryKeys.budgets.progress(budgetMonth),
    enabled: showBudget,
    queryFn: async () => {
      const [year, month] = budgetMonth.split('-').map(Number);
      const res = await api.get('dashboard/budgets-progress', { params: { year, month } });
      return res.data as BudgetProgress[];
    },
  });
  const budget = showBudget
    ? budgets.data?.find((b) => b.category_id === categoryId && b.currency === currency)
    : undefined;

  const fmt = (amount: number) => formatCurrency(amount, currency);
  const total = list.data?.pages[0]?.total;
  const averageValue = average.data?.average != null ? fmt(Number(average.data.average)) : '—';
  const averageHint =
    average.data && average.data.months > 0 && average.data.months < 6
      ? `sobre ${average.data.months} ${average.data.months === 1 ? 'mes' : 'meses'}`
      : undefined;

  return (
    <DetailPanel
      isOpen
      onClose={onClose}
      title={slice.name}
      subtitle={`${slice.percentage.toFixed(1)}% ${slice.percentageReference}`}
      accent={slice.color}
      fallbackFocusRef={fallbackFocusRef}
      stats={
        <div className="space-y-3">
          <div className="grid grid-cols-3 gap-2">
            <Stat label="Total" value={fmt(slice.value)} />
            <Stat
              label="Movimientos"
              value={total !== undefined ? String(total) : '—'}
              loading={list.isPending}
            />
            <Stat
              label="Prom. mensual (6 m)"
              value={averageValue}
              hint={averageHint}
              loading={average.isPending && average.fetchStatus !== 'idle'}
            />
          </div>
          {budget && (
            <div>
              <div className="text-text-muted mb-1 flex justify-between text-[11px]">
                <span>Presupuesto del mes</span>
                <span className="tabular-nums">
                  {fmt(budget.spent)} de {fmt(budget.amount_limit)}
                  {Number(budget.fund_covered) > 0 && ` (+ ${fmt(budget.fund_covered)} con sobres)`}
                </span>
              </div>
              <div
                className="bg-surface-elevated h-2 overflow-hidden rounded-full"
                role="progressbar"
                aria-label="Presupuesto del mes"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.min(Math.round(budget.percentage), 100)}
              >
                <div
                  className={`h-full rounded-full ${budget.percentage >= 100 ? 'bg-danger' : 'bg-primary'}`}
                  style={{ width: `${Math.min(budget.percentage, 100)}%` }}
                />
              </div>
            </div>
          )}
        </div>
      }
      footer={
        <Link
          href={transactionsHref({
            start: rangeStart,
            end: rangeEnd,
            categoryId,
            accountFilter,
          })}
          className="text-primary text-sm font-semibold hover:underline"
        >
          Ver en Transacciones →
        </Link>
      }
    >
      {netMode && (
        <p className="text-text-muted pb-1 text-xs">Incluye ingresos y gastos (modo neto)</p>
      )}
      <DetailTransactionList
        data={list.data}
        isPending={list.isPending}
        isError={list.isError}
        onRetry={() => list.refetch()}
        hasNextPage={list.hasNextPage}
        isFetchingNextPage={list.isFetchingNextPage}
        onLoadMore={() => list.fetchNextPage()}
      />
    </DetailPanel>
  );
}

function BucketDetail({
  bucket,
  onClose,
  fallbackFocusRef,
  currency,
  accountFilter,
  rangeStart,
  rangeEnd,
  excludedCategoryIds = [],
}: AnalyticsDetailPanelProps & { bucket: DetailBucket }) {
  const hasExcluded = excludedCategoryIds.length > 0;
  // Un mes a medias en un rango personalizado se recorta al rango visto para que la lista cuadre
  // con el total de la barra (misma regla que el enlace del pie).
  const { start, end } = clipBucketRange(bucket.date_label, rangeStart, rangeEnd);
  const accountId = accountFilter !== 'all' ? Number(accountFilter) : undefined;
  const list = useDetailTransactions(
    {
      start_date: start,
      end_date: end,
      currency,
      account_id: accountId,
      exclude_category_id: hasExcluded ? excludedCategoryIds : undefined,
    },
    true
  );
  const fmt = (amount: number | string) => formatCurrency(Number(amount), currency);

  return (
    <DetailPanel
      isOpen
      onClose={onClose}
      title={formatBucketTitle(bucket.date_label)}
      subtitle="Flujo de caja"
      fallbackFocusRef={fallbackFocusRef}
      stats={
        <div className="grid grid-cols-3 gap-2">
          <Stat label="Gasto" value={fmt(bucket.expense)} />
          <Stat label="Ingreso" value={fmt(bucket.income)} />
          <Stat label="Neto" value={fmt(bucket.net)} />
        </div>
      }
      footer={
        <>
          <Link
            href={transactionsHref({ start, end, accountFilter })}
            className="text-primary text-sm font-semibold hover:underline"
          >
            Ver en Transacciones →
          </Link>
          {hasExcluded && (
            <p className="text-text-muted mt-1 text-xs">
              Allí también salen las categorías ocultas.
            </p>
          )}
        </>
      }
    >
      <DetailTransactionList
        data={list.data}
        isPending={list.isPending}
        isError={list.isError}
        onRetry={() => list.refetch()}
        hasNextPage={list.hasNextPage}
        isFetchingNextPage={list.isFetchingNextPage}
        onLoadMore={() => list.fetchNextPage()}
      />
    </DetailPanel>
  );
}
