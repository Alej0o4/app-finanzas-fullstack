'use client';

import Select from '@/components/ui/Select';
import { FieldSkeleton } from '@/components/ui/Skeleton';
import { useFunds } from '@/lib/hooks/useFunds';
import { formatCurrency } from '@/lib/utils';

interface PayWithFundSelectProps {
  /** Cuenta elegida en el formulario (`''` si todavía no hay). */
  accountId: string;
  /** Sobre elegido (`''` = Ninguno). */
  value: string;
  onChange: (fundId: string) => void;
  /** Sobre ya enlazado a la transacción que se edita: se muestra aunque esté archivado. */
  linkedFundId?: number | null;
  /** Reserva el hueco mientras cargan las cuentas o los sobres (Fase 50, D50-15). */
  placeholder?: { accountsLoading: boolean };
}

/**
 * Selector "Pagar con sobre" (Fase 36, D14). Solo se monta para gastos; no se pinta si la cuenta
 * no tiene sobres activos. Filtrar por cuenta/estado es presentación: cuánto se aplica lo decide
 * el backend. El formulario que lo usa limpia `value` al cambiar de tipo o de cuenta.
 */
export default function PayWithFundSelect({
  accountId,
  value,
  onChange,
  linkedFundId = null,
  placeholder,
}: PayWithFundSelectProps) {
  const { data: funds, isLoading } = useFunds({ includeArchived: linkedFundId !== null });

  const options =
    funds?.filter(
      (f) => String(f.account_id) === accountId && (f.status === 'active' || f.id === linkedFundId)
    ) ?? [];

  if (placeholder && (placeholder.accountsLoading || isLoading)) return <FieldSkeleton />;
  // El sobre elegido pudo archivarse o borrarse en otro dispositivo: se muestra para poder quitarlo.
  const isMissing =
    value !== '' && funds !== undefined && !options.some((f) => String(f.id) === value);
  if (!accountId || (options.length === 0 && !isMissing)) return null;

  return (
    <Select
      label="Pagar con sobre"
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className="bg-background"
    >
      <option value="">Ninguno</option>
      {isMissing && <option value={value}>Sobre no disponible</option>}
      {options.map((fund) => (
        <option key={fund.id} value={fund.id}>
          {fund.name} · {formatCurrency(Number(fund.balance), fund.currency)}
          {fund.status === 'archived' ? ' (archivado)' : ''}
        </option>
      ))}
    </Select>
  );
}
