import { formatCurrency } from '@/lib/formatters';
import type { Fund } from '@/types/api';

/** Consecuencias de guardar un gasto que se suelta de su sobre por cambiar de cuenta o de tipo. */
export function fundUnlinkWarning({
  fund,
  appliedAmount,
  currency,
  becomesIncome,
  nextFundName,
}: {
  fund?: Pick<Fund, 'name' | 'status'>;
  appliedAmount: number;
  currency: string;
  becomesIncome: boolean;
  /** Sobre de la cuenta nueva elegido en su lugar. */
  nextFundName?: string;
}): string {
  const name = fund ? `el sobre «${fund.name}»` : 'un sobre';
  const reason = becomesIncome ? 'Al pasarlo a ingreso' : 'Al cambiar la cuenta';
  if (fund?.status === 'archived') {
    return `Este gasto se pagó con ${name}, que está archivado. Para cambiarle la cuenta o el tipo, primero desarchiva el sobre.`;
  }
  const amount = formatCurrency(appliedAmount, currency);
  const consequence = becomesIncome
    ? 'y el movimiento contará como ingreso.'
    : nextFundName
      ? `y el gasto se pagará con «${nextFundName}».`
      : 'y el gasto saldrá completo del dinero disponible de la otra cuenta.';
  return `Este gasto se pagó con ${name}. ${reason} se desvincula: ${amount} vuelven al sobre ${consequence}`;
}
