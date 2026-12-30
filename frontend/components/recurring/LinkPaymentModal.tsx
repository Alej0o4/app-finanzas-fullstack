'use client';

import { useRef, useState } from 'react';
import FundUntouchedNote from '@/components/recurring/FundUntouchedNote';
import Button from '@/components/ui/Button';
import Chip from '@/components/ui/Chip';
import ModalShell from '@/components/ui/ModalShell';
import QueryErrorState from '@/components/ui/QueryErrorState';
import Skeleton from '@/components/ui/Skeleton';
import { dayInZone } from '@/lib/dates';
import { formatDay, money } from '@/lib/formatters';
import { useLinkRecurring, usePaymentCandidates } from '@/lib/hooks/useRecurring';
import { useTimezone } from '@/lib/hooks/useTimezone';
import { getApiError } from '@/lib/utils';
import type { PaymentCandidates, RecurringRule } from '@/types/api';

interface LinkPaymentModalProps {
  rule: Pick<RecurringRule, 'id' | 'name' | 'type'>;
  onClose: () => void;
}

/** "Ya lo pagué" (Fase 52): elegir qué movimiento ya registrado pagó la próxima ocurrencia. */
export default function LinkPaymentModal({ rule, onClose }: LinkPaymentModalProps) {
  const {
    data,
    isLoading,
    isLoadingError: isError,
    error,
    refetch,
  } = usePaymentCandidates(rule.id);
  const inFlightRef = useRef(false);
  const requestClose = () => {
    if (!inFlightRef.current) onClose();
  };
  const title =
    rule.type === 'income'
      ? `¿Con qué recibiste «${rule.name}»?`
      : `¿Con qué pagaste «${rule.name}»?`;

  return (
    <ModalShell isOpen onClose={requestClose} title={title}>
      {isLoading ? (
        <Skeleton className="h-48" />
      ) : isError || !data ? (
        <QueryErrorState
          message={getApiError(error, 'No se pudieron cargar tus movimientos.')}
          onRetry={() => refetch()}
        />
      ) : data.items.length === 0 ? (
        <div className="space-y-4">
          <p className="text-text-muted text-sm">
            No hay {rule.type === 'income' ? 'ingresos' : 'gastos'} en {data.currency} para elegir.
            Si aún no lo registraste, hazlo y vuelve, o espera a confirmarlo el{' '}
            {formatDay(data.occurrence_date)}.
          </p>
          <Button variant="secondary" onClick={onClose} className="w-full">
            Entendido
          </Button>
        </div>
      ) : (
        <CandidateForm data={data} inFlightRef={inFlightRef} onClose={onClose} />
      )}
    </ModalShell>
  );
}

function CandidateForm({
  data,
  inFlightRef,
  onClose,
}: {
  data: PaymentCandidates;
  inFlightRef: React.RefObject<boolean>;
  onClose: () => void;
}) {
  const { displayTimezone } = useTimezone();
  const mutation = useLinkRecurring();
  const [selectedId, setSelectedId] = useState<number | null>(
    data.items[0].is_match ? data.items[0].id : null
  );
  const [error, setError] = useState<string>();
  const selected = data.items.find((item) => item.id === selectedId);
  const isIncome = data.type === 'income';

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (inFlightRef.current || selectedId === null) return;
    inFlightRef.current = true;
    setError(undefined);
    mutation.mutate(
      { ruleId: data.rule_id, occurrenceDate: data.occurrence_date, transactionId: selectedId },
      {
        onSuccess: onClose,
        onError: (e) => setError(getApiError(e)),
        onSettled: () => (inFlightRef.current = false),
      }
    );
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <p className="text-text-muted text-sm">
        Ocurrencia del {formatDay(data.occurrence_date)}, {money(data.amount, data.currency)}. Elige
        el movimiento que ya registraste: no se crea otro ni cambian tus saldos.
      </p>
      <fieldset className="max-h-72 min-w-0 space-y-2 overflow-y-auto">
        <legend className="sr-only">Movimientos</legend>
        {data.items.map((item) => (
          <label
            key={item.id}
            className="border-border has-checked:border-primary has-checked:bg-primary/5 has-focus-visible:ring-primary flex cursor-pointer items-center gap-3 rounded-xl border p-3 has-focus-visible:ring-2"
          >
            <input
              type="radio"
              name="payment"
              checked={item.id === selectedId}
              onChange={() => setSelectedId(item.id)}
              className="accent-primary shrink-0"
            />
            <span className="min-w-0 flex-1">
              <span className="text-text block truncate text-sm font-medium">
                {item.description || item.category_name}
              </span>
              <span className="text-text-muted block truncate text-xs">
                {formatDay(dayInZone(item.date, displayTimezone))} · {item.account_name}
              </span>
            </span>
            <span className="flex shrink-0 flex-col items-end gap-1">
              <span className="text-text text-sm font-semibold tabular-nums">
                {money(item.amount, data.currency)}
              </span>
              {item.is_match && <Chip tone="primary">Parecido</Chip>}
            </span>
          </label>
        ))}
      </fieldset>
      {selected && data.fund_name && !selected.paid_with_fund && (
        <FundUntouchedNote fundName={data.fund_name} />
      )}
      {error && (
        <p role="alert" className="text-danger text-sm">
          {error}
        </p>
      )}
      <div className="flex flex-col-reverse gap-3 sm:flex-row">
        <Button
          type="button"
          variant="ghost"
          onClick={onClose}
          disabled={mutation.isPending}
          className="flex-1"
        >
          Cancelar
        </Button>
        <Button
          type="submit"
          disabled={selectedId === null}
          loading={mutation.isPending}
          className="flex-1"
        >
          {isIncome ? 'Marcar como recibido' : 'Marcar como pagado'}
        </Button>
      </div>
    </form>
  );
}
