'use client';

import type { ReactNode } from 'react';
import Link from 'next/link';
import { formatCurrency } from '@/lib/utils';

/** Cifras del servidor, sin restar nada aquí: de una cuenta (`GET /accounts/availability`) o de una
 *  moneda (`GET /dashboard/summary`). */
export interface AvailabilityFigures {
  currency: string;
  committed: number | string;
  free_to_spend: number | string;
  pending_recurring: number | string;
  free_this_month: number | string;
}

/** ¿Hay algo que desglosar? Un sobre vacío o ningún recurrente por pagar no agregan nada al saldo. */
export const hasCommitments = (figures: AvailabilityFigures | undefined) =>
  !!figures && (Number(figures.committed) !== 0 || Number(figures.pending_recurring) !== 0);

function Row({
  label,
  value,
  currency,
  isResult = false,
}: {
  label: ReactNode;
  value: number | string;
  currency: string;
  isResult?: boolean;
}) {
  const tone = isResult && Number(value) < 0 ? 'text-danger' : 'text-text';
  return (
    <div className="flex justify-between gap-2">
      <dt>{label}</dt>
      <dd className={`tabular-nums ${tone} ${isResult ? 'font-semibold' : ''}`}>
        {formatCurrency(Number(value), currency)}
      </dd>
    </div>
  );
}

/**
 * Qué parte de un saldo está comprometida (Fase 60, D60-10). Va debajo del saldo, así que empieza por
 * lo que se le resta; es la contraparte de `AvailableCard`, donde la cifra grande es el resultado.
 */
export default function AccountAvailability({
  figures,
  linked = false,
  className = '',
}: {
  figures: AvailabilityFigures | undefined;
  /** Enlaza los conceptos a sus páginas. Apagado cuando ya va dentro de otro enlace. */
  linked?: boolean;
  className?: string;
}) {
  if (!figures || !hasCommitments(figures)) return null;
  const { currency } = figures;
  const concept = (text: string, href: string) =>
    linked ? (
      <Link href={href} className="hover:text-text underline underline-offset-2">
        {text}
      </Link>
    ) : (
      text
    );

  return (
    <dl className={`text-text-muted space-y-1 text-xs ${className}`}>
      {Number(figures.committed) !== 0 && (
        <>
          <Row
            label={concept('− Apartado en sobres', '/funds')}
            value={figures.committed}
            currency={currency}
          />
          <Row
            label="= Disponible real"
            value={figures.free_to_spend}
            currency={currency}
            isResult
          />
        </>
      )}
      {Number(figures.pending_recurring) !== 0 && (
        <>
          <Row
            label={concept('− Recurrentes pendientes', '/recurring')}
            value={figures.pending_recurring}
            currency={currency}
          />
          <Row
            label="= Libre este mes"
            value={figures.free_this_month}
            currency={currency}
            isResult
          />
        </>
      )}
    </dl>
  );
}
