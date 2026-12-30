'use client';

import { useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import AmountInput from '@/components/ui/AmountInput';
import Button from '@/components/ui/Button';
import ModalShell from '@/components/ui/ModalShell';
import { useSplitIncome, useSplitProposal } from '@/lib/hooks/useFunds';
import { splitTotals } from '@/lib/incomeSplit';
import { formatCurrency, getApiError } from '@/lib/utils';
import { validateAmountText } from '@/lib/validateAmount';
import { useIncomeSplitStore } from '@/store/useIncomeSplitStore';
import type { SplitProposal } from '@/types/api';

/** "Págate primero" (Fase 47): tras guardar un ingreso, propone repartirlo en los sobres de su
 *  cuenta. Si la propuesta falla o viene vacía no se muestra nada: el ingreso ya quedó guardado. */
export default function IncomeSplitDialog() {
  const transactionId = useIncomeSplitStore((s) => s.queue[0] ?? null);
  const dismiss = useIncomeSplitStore((s) => s.dismiss);
  const { data: proposal, isLoadingError: isError } = useSplitProposal(transactionId);
  const nothingToOffer = isError || proposal?.items.length === 0;

  // Sin esto el ingreso quedaría en la cola y el diálogo saldría mucho después, al volver a montar
  // el layout con un sobre nuevo.
  useEffect(() => {
    if (transactionId !== null && nothingToOffer) dismiss(transactionId);
  }, [transactionId, nothingToOffer, dismiss]);

  if (transactionId === null || nothingToOffer || !proposal) return null;
  return (
    <SplitForm key={transactionId} proposal={proposal} onClose={() => dismiss(transactionId)} />
  );
}

function SplitForm({ proposal, onClose }: { proposal: SplitProposal; onClose: () => void }) {
  const { currency, income, items } = proposal;
  const mutation = useSplitIncome();
  // `isPending` llega con el siguiente render: el ref cierra la ventana del doble clic.
  const inFlight = useRef(false);
  // Una por diálogo: reintentar tras perder la respuesta no aporta dos veces.
  const [idempotencyKey] = useState(() => crypto.randomUUID());
  // Con el envío en curso no se cierra: se perdería el aviso de si funcionó o no.
  const requestClose = () => {
    if (!inFlight.current) onClose();
  };
  const [amounts, setAmounts] = useState<Record<number, string>>(() =>
    Object.fromEntries(
      items.map((i) => [i.fund_id, Number(i.amount) > 0 ? String(Number(i.amount)) : ''])
    )
  );
  const [errors, setErrors] = useState<Record<number, string>>({});
  const [formError, setFormError] = useState<string>();

  const { assigned, left } = splitTotals(
    income,
    items.map((i) => amounts[i.fund_id])
  );

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (inFlight.current) return;
    setFormError(undefined);

    const next: Record<number, string> = {};
    for (const { fund_id } of items) {
      const error = validateAmountText(amounts[fund_id], { allowEmpty: true, allowZero: true });
      if (error) next[fund_id] = error;
    }
    setErrors(next);
    if (Object.keys(next).length > 0) return;
    if (left < 0) return setFormError('El reparto supera el ingreso.');

    inFlight.current = true;
    mutation.mutate(
      {
        idempotencyKey,
        transaction_id: proposal.transaction_id,
        items: items
          .map((i) => ({ fund_id: i.fund_id, amount: Number(amounts[i.fund_id]) }))
          .filter((i) => i.amount > 0),
      },
      {
        onSuccess: () => {
          toast.success(`Apartaste ${formatCurrency(assigned, currency)}`);
          onClose();
        },
        onError: (error) => setFormError(getApiError(error)),
        onSettled: () => (inFlight.current = false),
      }
    );
  };

  return (
    <ModalShell isOpen onClose={requestClose} title="Reparte este ingreso">
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <p className="text-text-muted text-sm">
          Aparta primero lo de tus sobres. Ingreso:{' '}
          <span className="text-text font-medium tabular-nums">
            {formatCurrency(Number(income), currency)}
          </span>
        </p>

        {items.map((item) => (
          <div key={item.fund_id}>
            <AmountInput
              label={item.name}
              value={amounts[item.fund_id]}
              currency={currency}
              onChange={(value) => setAmounts((prev) => ({ ...prev, [item.fund_id]: value }))}
              error={errors[item.fund_id]}
              className="bg-background"
              placeholder="0"
            />
            <p className="text-text-muted mt-1 text-xs tabular-nums">
              Este mes faltan {formatCurrency(Number(item.suggested), currency)}
            </p>
          </div>
        ))}

        <dl className="border-border/50 space-y-1 border-t pt-3 text-sm">
          <div className="flex justify-between gap-2">
            <dt className="text-text-muted">Apartas</dt>
            <dd className="text-text font-medium tabular-nums">
              {formatCurrency(assigned, currency)}
            </dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-text-muted">Te queda de este ingreso</dt>
            <dd className={`font-medium tabular-nums ${left < 0 ? 'text-danger' : 'text-text'}`}>
              {formatCurrency(left, currency)}
            </dd>
          </div>
        </dl>

        {formError && (
          <p role="alert" className="text-danger text-sm">
            {formError}
          </p>
        )}

        <div className="mt-6 flex gap-3">
          <Button
            type="button"
            variant="ghost"
            onClick={requestClose}
            disabled={mutation.isPending}
            className="flex-1"
          >
            Ahora no
          </Button>
          <Button
            type="submit"
            loading={mutation.isPending}
            disabled={assigned <= 0}
            className="flex-1"
          >
            Apartar
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
