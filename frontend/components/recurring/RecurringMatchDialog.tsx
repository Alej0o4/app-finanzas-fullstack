'use client';

import { useEffect, useRef, useState } from 'react';
import FundUntouchedNote from '@/components/recurring/FundUntouchedNote';
import Button from '@/components/ui/Button';
import ModalShell from '@/components/ui/ModalShell';
import { formatDay, money } from '@/lib/formatters';
import { useLinkRecurring, useRecurringMatch } from '@/lib/hooks/useRecurring';
import { getApiError } from '@/lib/utils';
import { useRecurringMatchStore } from '@/store/useRecurringMatchStore';
import type { PaymentMatch } from '@/types/api';

/** "¿Es el pago de Arriendo?" (Fase 52): tras registrar un movimiento parecido a un recurrente
 *  pendiente. Sin parecido, o si la consulta falla, no se muestra nada: el movimiento ya se guardó. */
export default function RecurringMatchDialog() {
  const transaction = useRecurringMatchStore((s) => s.queue[0] ?? null);
  const finish = useRecurringMatchStore((s) => s.finish);
  const { data: match, isLoadingError: isError } = useRecurringMatch(transaction?.id ?? null);
  const nothingToOffer = isError || match === null;

  useEffect(() => {
    if (transaction && nothingToOffer) finish(transaction);
  }, [transaction, nothingToOffer, finish]);

  if (!transaction || !match) return null;
  return <MatchForm key={transaction.id} match={match} onClose={() => finish(transaction)} />;
}

function MatchForm({ match, onClose }: { match: PaymentMatch; onClose: () => void }) {
  const mutation = useLinkRecurring();
  // `isPending` llega con el siguiente render: el ref cierra la ventana del doble clic.
  const inFlight = useRef(false);
  const [error, setError] = useState<string>();
  const isIncome = match.type === 'income';
  const requestClose = () => {
    if (!inFlight.current) onClose();
  };

  const link = () => {
    if (inFlight.current) return;
    inFlight.current = true;
    setError(undefined);
    mutation.mutate(
      {
        ruleId: match.rule_id,
        occurrenceDate: match.occurrence_date,
        transactionId: match.transaction_id,
      },
      {
        onSuccess: onClose,
        onError: (e) => setError(getApiError(e)),
        onSettled: () => (inFlight.current = false),
      }
    );
  };

  return (
    <ModalShell
      isOpen
      onClose={requestClose}
      title={isIncome ? `¿Es tu ingreso «${match.name}»?` : `¿Es el pago de «${match.name}»?`}
    >
      <div className="space-y-4">
        <p className="text-text-muted text-sm">
          Se parece a tu recurrente del {formatDay(match.occurrence_date)}. Si es el mismo, queda{' '}
          {isIncome ? 'recibido' : 'pagado y deja de restar en «Libre este mes»'}.
        </p>
        <dl className="space-y-1 text-sm">
          <div className="flex justify-between gap-2">
            <dt className="text-text-muted">Acabas de registrar</dt>
            <dd className="text-text font-medium tabular-nums">
              {money(match.transaction_amount, match.currency)}
            </dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-text-muted">Monto de la regla</dt>
            <dd className="text-text font-medium tabular-nums">
              {money(match.amount, match.currency)}
            </dd>
          </div>
        </dl>
        {match.fund_name && !match.paid_with_fund && (
          <FundUntouchedNote fundName={match.fund_name} />
        )}
        {error && (
          <p role="alert" className="text-danger text-sm">
            {error}
          </p>
        )}
        <div className="flex flex-col-reverse gap-3 sm:flex-row">
          <Button
            variant="ghost"
            onClick={requestClose}
            disabled={mutation.isPending}
            className="flex-1"
          >
            No, es otro
          </Button>
          <Button onClick={link} loading={mutation.isPending} className="flex-1">
            {isIncome ? 'Sí, marcar como recibido' : 'Sí, marcar como pagado'}
          </Button>
        </div>
      </div>
    </ModalShell>
  );
}
