'use client';

import { useMemo, useState } from 'react';
import Link from 'next/link';
import { Wallet } from 'lucide-react';
import CategoryIcon from '@/components/ui/CategoryIcon';
import ShowMoreButton from '@/components/ui/ShowMoreButton';
import { categoryDetailHref, type CalendarMonth } from '@/lib/dateRanges';
import { formatCurrency } from '@/lib/utils';
import type { BudgetProgress } from '@/types/api';

const VISIBLE_ROWS = 4;

interface BudgetProgressBarsProps {
  budgets: BudgetProgress[];
  /** Mes visible: cada fila enlaza al detalle de su categoría en ese mes. */
  month: CalendarMonth;
}

/**
 * Presupuestos del dashboard en barras (Fase 45, D45-4): primero los más cerca del límite. El
 * porcentaje es el del backend y no se topa (106 %, no 100 %); solo la barra se llena hasta el 100 %.
 */
export default function BudgetProgressBars({ budgets, month }: BudgetProgressBarsProps) {
  const [expanded, setExpanded] = useState(false);
  const sorted = useMemo(
    () => [...budgets].sort((a, b) => Number(b.percentage) - Number(a.percentage)),
    [budgets]
  );
  const rows = expanded ? sorted : sorted.slice(0, VISIBLE_ROWS);

  return (
    <>
      <ul className="space-y-2">
        {rows.map((budget) => {
          const percentage = Number(budget.percentage) || 0;
          const remaining = Number(budget.remaining) || 0;
          // Mismos umbrales que el motor de alertas y `BudgetRing`: 80 % y 100 %.
          const tone =
            percentage >= 100
              ? { text: 'text-danger', bar: 'bg-danger' }
              : percentage >= 80
                ? { text: 'text-warning', bar: 'bg-warning' }
                : { text: 'text-text-muted', bar: 'bg-primary' };
          return (
            <li key={budget.budget_id}>
              <Link
                href={categoryDetailHref(budget.category_id, month, budget.currency)}
                className="hover:bg-surface-elevated/60 focus-visible:ring-primary -mx-3 block rounded-xl px-3 py-1.5 transition-colors focus-visible:ring-2 focus-visible:outline-none"
              >
                <div className="flex items-center justify-between gap-3 text-sm">
                  <span className="flex min-w-0 items-center gap-2">
                    <CategoryIcon
                      icon={budget.category_icon}
                      size={16}
                      fallback={<Wallet size={16} className="text-text-muted" />}
                    />
                    <span className="text-text truncate font-medium">{budget.category_name}</span>
                  </span>
                  <span className={`shrink-0 font-semibold tabular-nums ${tone.text}`}>
                    {percentage.toFixed(0)}%
                  </span>
                </div>
                <div className="bg-surface-elevated my-1.5 h-2 w-full overflow-hidden rounded-full">
                  <div
                    className={`h-full rounded-full ${tone.bar}`}
                    style={{ width: `${Math.min(Math.max(percentage, 0), 100)}%` }}
                  />
                </div>
                <p className="text-text-muted text-xs tabular-nums">
                  {formatCurrency(Number(budget.spent), budget.currency)} de{' '}
                  {formatCurrency(Number(budget.amount_limit), budget.currency)},{' '}
                  {remaining < 0
                    ? `${formatCurrency(Math.abs(remaining), budget.currency)} por encima`
                    : `quedan ${formatCurrency(remaining, budget.currency)}`}
                  {Number(budget.fund_covered) > 0 &&
                    ` (+ ${formatCurrency(Number(budget.fund_covered), budget.currency)} con sobres)`}
                </p>
              </Link>
            </li>
          );
        })}
      </ul>
      <ShowMoreButton
        hiddenCount={sorted.length - VISIBLE_ROWS}
        expanded={expanded}
        onToggle={() => setExpanded((prev) => !prev)}
      />
    </>
  );
}
