'use client';

import type { ReactNode } from 'react';
import Link from 'next/link';
import { useFunds } from '@/lib/hooks/useFunds';
import { ChevronRight, Mail } from 'lucide-react';
import Skeleton from '@/components/ui/Skeleton';
import { formatCurrency } from '@/lib/utils';
import type { BalanceByCurrency, DashboardSummary } from '@/types/api';

interface AvailableCardProps {
  summary: DashboardSummary;
  preferredCurrency: string;
  /** Fase 46 (D46-20): apagado, solo la moneda principal. */
  showOtherCurrencies: boolean;
  /** `true` mientras se muestra el placeholder del mes anterior (la foto de hoy no cambia,
   *  pero se evita un salto visual al navegar). */
  isStale?: boolean;
}

const totalOf = (list: BalanceByCurrency[], currency: string) =>
  Number(list.find((b) => b.currency === currency)?.total ?? 0);

/** Las cifras de una moneda, tal como llegan del servidor: nada se resta aquí. */
const figuresOf = (summary: DashboardSummary, currency: string) => ({
  currency,
  accounts: totalOf(summary.accounts_total, currency),
  committed: totalOf(summary.committed, currency),
  free: totalOf(summary.free_to_spend, currency),
  pending: totalOf(summary.pending_recurring, currency),
  freeThisMonth: totalOf(summary.free_this_month, currency),
});
type Figures = ReturnType<typeof figuresOf>;

const headline = (f: Figures) => (f.pending > 0 ? f.freeThisMonth : f.free);

function Row({ label, value, currency }: { label: ReactNode; value: number; currency: string }) {
  return (
    <div className="flex justify-between gap-2">
      <dt>{label}</dt>
      <dd className="text-text tabular-nums">{formatCurrency(value, currency)}</dd>
    </div>
  );
}

/** De dónde sale la cifra. Con recurrentes pendientes (Fase 46, D46-4) agrega el disponible real y
 *  lo que falta por pagar este mes. */
function Breakdown({ figures: f, className = '' }: { figures: Figures; className?: string }) {
  return (
    <dl className={`text-text-muted space-y-1 text-xs ${className}`}>
      <Row label="Saldo en cuentas" value={f.accounts} currency={f.currency} />
      <Row label="− Apartado en sobres" value={f.committed} currency={f.currency} />
      {f.pending > 0 && (
        <>
          <div className="border-border/50 border-t pt-1">
            <Row label="= Disponible real" value={f.free} currency={f.currency} />
          </div>
          <Row
            label={
              <Link href="/recurring" className="hover:text-text underline underline-offset-2">
                − Recurrentes pendientes
              </Link>
            }
            value={f.pending}
            currency={f.currency}
          />
        </>
      )}
    </dl>
  );
}

/** Hueco con las medidas de la tarjeta con recurrentes pendientes y aviso (Fase 50, D50-14). Que
 *  la tarjeta crezca al llegar empuja todo lo de abajo en móvil. */
export function AvailableCardSkeleton() {
  return (
    <div className="border-border bg-surface h-full rounded-2xl border p-4">
      <Skeleton className="h-4 w-28" />
      <Skeleton className="mt-1 h-7 w-40 sm:h-8" />
      <Skeleton className="mt-3 h-[81px] w-full" />
      <Skeleton className="mt-3 h-[52px] w-full" />
    </div>
  );
}

/**
 * Tarjeta SECUNDARIA del dashboard (el flujo mensual sigue siendo la cifra principal). Muestra el
 * "Disponible real" (cuentas - sobres, Fase 35) o, si faltan recurrentes por pagar este mes,
 * "Libre este mes" (Fase 46).
 */
export default function AvailableCard({
  summary,
  preferredCurrency,
  showOtherCurrencies,
  isStale = false,
}: AvailableCardProps) {
  // "Tiene sobres" = hay sobres activos, no que haya algo apartado: uno recién creado (o vaciado)
  // tiene committed 0 y aun así la tarjeta debe mostrar el disponible real.
  // El estado vacío solo se muestra cuando la lista cargó y de verdad está vacía: mientras
  // carga (o si falla) se muestra el disponible real, que ya viene en el summary.
  const { data: funds, isSuccess } = useFunds();
  const hasFunds =
    !isSuccess || funds.length > 0 || summary.committed.some((b) => Number(b.total) !== 0);

  // Moneda principal primero (el backend ya ordena así). Con las demás ocultas, la principal se
  // muestra aunque no tenga cuentas (en 0), nunca otra en su lugar.
  const currencies = summary.free_to_spend.map((b) => b.currency);
  const primaryCurrency =
    showOtherCurrencies && !currencies.includes(preferredCurrency)
      ? (currencies[0] ?? preferredCurrency)
      : preferredCurrency;
  const primary = figuresOf(summary, primaryCurrency);
  const others = showOtherCurrencies
    ? currencies.filter((c) => c !== primaryCurrency).map((c) => figuresOf(summary, c))
    : [];

  if (!hasFunds && [primary, ...others].every((f) => f.pending === 0)) {
    return (
      <div className="border-border bg-surface flex h-full flex-col justify-center gap-2 rounded-2xl border border-dashed p-4">
        <p className="text-text-muted text-xs sm:text-sm">Disponible real</p>
        <p className="text-text-muted text-sm">
          Aparta dinero para gastos futuros y verás aquí cuánto es realmente tuyo para gastar.
        </p>
        <Link
          href="/funds"
          className="text-primary hover:text-primary/80 inline-flex items-center gap-1 text-sm font-medium"
        >
          Crea tu primer sobre
          <ChevronRight size={14} aria-hidden="true" />
        </Link>
      </div>
    );
  }

  const value = headline(primary);

  return (
    <div className="border-border bg-surface h-full rounded-2xl border p-4">
      <div className="flex items-center justify-between gap-2">
        <p className="text-text-muted text-xs sm:text-sm">
          {primary.pending > 0 ? 'Libre este mes' : 'Disponible real'}
        </p>
        <Link
          href="/funds"
          className="text-primary hover:text-primary/80 inline-flex items-center gap-1 text-xs font-medium"
        >
          <Mail size={12} aria-hidden="true" />
          Ver sobres
        </Link>
      </div>

      {isStale ? (
        <Skeleton className="mt-2 h-8 w-40" />
      ) : (
        <p
          className={`mt-1 text-xl font-bold tabular-nums sm:text-2xl ${value < 0 ? 'text-danger' : 'text-text'}`}
        >
          {formatCurrency(value, primary.currency)}
        </p>
      )}

      <Breakdown className="mt-3" figures={primary} />

      {value < 0 && (
        <p role="status" className="bg-danger/10 text-text mt-3 rounded-xl p-2.5 text-xs">
          {primary.free < 0
            ? 'Estás usando plata apartada en tus sobres. No pasa nada: revisa si quieres reponerla o ajustar tus aportes.'
            : 'Los recurrentes que faltan este mes superan tu disponible real.'}
        </p>
      )}

      {others.length > 0 && (
        <div className="border-border/50 mt-3 space-y-3 border-t pt-3">
          {others.map((f) => (
            <div key={f.currency} className="space-y-1 text-xs">
              <div className="flex justify-between gap-2">
                <span className="text-text-muted font-medium">
                  {f.currency}
                  {f.pending > 0 && ' · libre este mes'}
                </span>
                <span
                  className={`font-medium tabular-nums ${headline(f) < 0 ? 'text-danger' : 'text-text'}`}
                >
                  {formatCurrency(headline(f), f.currency)}
                </span>
              </div>
              <Breakdown figures={f} />
            </div>
          ))}
        </div>
      )}

      {primary.free >= 0 && others.some((f) => f.free < 0) && (
        <p role="status" className="text-text-muted mt-2 text-xs">
          En otra moneda estás usando plata apartada en tus sobres.
        </p>
      )}
    </div>
  );
}
