'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Wallet } from 'lucide-react';
import type { CategoryDistributionItem } from '@/types/api';
import CategoryIcon from '@/components/ui/CategoryIcon';
import EmptyState from '@/components/ui/EmptyState';
import QueryErrorState from '@/components/ui/QueryErrorState';
import ShowMoreButton from '@/components/ui/ShowMoreButton';
import Skeleton from '@/components/ui/Skeleton';
import { formatCurrency } from '@/lib/utils';
import { useAppConfig } from '@/providers/AppConfigProvider';

interface CategoryBreakdownBarsProps {
  data: CategoryDistributionItem[] | undefined;
  isLoading: boolean;
  /** Fase 24 §24.1: distingue "falló la query" de "no hay gastos todavía". */
  isError?: boolean;
  /** Fase 24 §24.1: refetch de la query de category-distribution del caller. */
  onRetry?: () => void;
  /** Moneda para formatear los montos. Si se omite, cae a la preferida global (retrocompatible
   *  con el dashboard, Fase 17 §17.1 — la vista por cuenta pasa la moneda real de la cuenta). */
  currency?: string;
  /** Fase 29 §F5.4: el dashboard navega por mes, así que su mensaje de "sin gastos" nombra el
   *  mes visible. Si se omite queda el texto genérico (vista por cuenta, sin período). */
  emptyMessage?: string;
  /** Fase 40 (D5): si se pasa, cada fila es un enlace real a ese destino (fila completa). */
  getRowHref?: (item: CategoryDistributionItem) => string;
  /** Fase 45 (D45-5): filas visibles antes de "Ver N más". Si se omite, se ven todas. */
  maxRows?: number;
  /** Fase 45: sin tarjeta propia, para usarlo dentro de `SectionCard`. */
  bare?: boolean;
}

/**
 * Desglose de gastos del mes en curso por categoría, en barras horizontales proporcionales
 * al gasto máximo (Fase 11 §11.4).
 *
 * Vista de solo lectura: recibe datos ya calculados y ordenados por el backend
 * (GET /dashboard/category-distribution ordena descendente — no se reordena aquí) y no tiene
 * controles de filtro propios; esos viven en Analítica (CategoryDonutChart).
 */
export default function CategoryBreakdownBars({
  data,
  isLoading,
  isError = false,
  onRetry,
  currency,
  emptyMessage,
  getRowHref,
  maxRows,
  bare = false,
}: CategoryBreakdownBarsProps) {
  const [expanded, setExpanded] = useState(false);
  const { config } = useAppConfig();
  const rows = data ?? [];
  const limit = maxRows ?? rows.length;
  const hiddenCount = rows.length - limit;
  const visibleRows = expanded ? rows : rows.slice(0, limit);

  // El backend solo devuelve categorías con gasto agregado > 0; el piso en 1 evita
  // división por cero si algún día llega una fila con total 0.
  const maxTotal = Math.max(...rows.map((row) => Number(row.total)), 1);

  return (
    <div
      className={
        bare
          ? undefined
          : 'bg-surface border-border/70 shadow-background/20 rounded-2xl border p-6 shadow-sm'
      }
    >
      {isError ? (
        <QueryErrorState message="No se pudo cargar el desglose por categoría." onRetry={onRetry} />
      ) : isLoading ? (
        <div className={bare ? 'space-y-3' : 'space-y-5'}>
          {Array.from({ length: maxRows ?? 3 }).map((_, i) => (
            <div key={i} className={getRowHref ? 'py-1.5' : undefined}>
              <div className="mb-1.5 flex items-center justify-between">
                <Skeleton className="h-5 w-32" />
                <Skeleton className="h-5 w-20" />
              </div>
              <Skeleton className="h-2 w-full rounded-full" />
            </div>
          ))}
        </div>
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<Wallet size={48} className="opacity-20" />}
          message={emptyMessage ?? 'No hay gastos registrados este mes.'}
          description="El desglose por categoría aparecerá cuando registres movimientos."
        />
      ) : (
        <ul className={bare ? 'space-y-3' : 'space-y-5'}>
          {visibleRows.map((item) => {
            const content = (
              <>
                <div className="mb-1.5 flex items-center justify-between gap-3">
                  <span className="flex min-w-0 items-center gap-2">
                    {/* Fase 24 §24.4: el contrato ahora incluye category_icon; el fallback solo
                        cubre categorías sin ícono asignado (icon: null), no todas. */}
                    <CategoryIcon
                      icon={item.category_icon}
                      fallback={<Wallet size={16} className="text-text-muted" />}
                    />
                    <span className="text-text truncate text-sm font-medium">
                      {item.category_name}
                    </span>
                  </span>
                  <span className="text-text shrink-0 text-sm font-semibold tabular-nums">
                    {formatCurrency(Number(item.total), currency ?? config.currency)}
                  </span>
                </div>
                <div className="bg-surface-elevated h-2 w-full overflow-hidden rounded-full">
                  <div
                    className="bg-primary h-full rounded-full"
                    style={{ width: `${(Number(item.total) / maxTotal) * 100}%` }}
                  />
                </div>
              </>
            );
            return (
              <li key={item.category_id}>
                {getRowHref ? (
                  <Link
                    href={getRowHref(item)}
                    className="hover:bg-surface-elevated/60 focus-visible:ring-primary -mx-3 block cursor-pointer rounded-xl px-3 py-1.5 transition-colors focus-visible:ring-2 focus-visible:outline-none"
                  >
                    {content}
                  </Link>
                ) : (
                  content
                )}
              </li>
            );
          })}
        </ul>
      )}
      {!isError && !isLoading && hiddenCount > 0 && !expanded && (
        <p className="text-text-muted mt-3 flex items-center justify-between gap-3 text-sm">
          <span>{hiddenCount === 1 ? 'Otra categoría' : `Otras ${hiddenCount} categorías`}</span>
          <span className="tabular-nums">
            {formatCurrency(
              Number(visibleRows[visibleRows.length - 1].rest_total),
              currency ?? config.currency
            )}
          </span>
        </p>
      )}
      {!isError && !isLoading && (
        <ShowMoreButton
          hiddenCount={hiddenCount}
          expanded={expanded}
          onToggle={() => setExpanded((prev) => !prev)}
        />
      )}
    </div>
  );
}
