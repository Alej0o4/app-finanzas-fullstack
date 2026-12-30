'use client';

import { toast } from 'sonner';
import Button from '@/components/ui/Button';
import ModalShell from '@/components/ui/ModalShell';
import QueryErrorState from '@/components/ui/QueryErrorState';
import Skeleton from '@/components/ui/Skeleton';
import { money } from '@/lib/formatters';
import { useCdtUndoPreview, useUndoRedeemCdt } from '@/lib/hooks/useCdts';
import { getApiError } from '@/lib/utils';
import type { Cdt, CdtUndoPreview } from '@/types/api';

interface CdtUndoModalProps {
  cdt: Cdt;
  onClose: () => void;
  onUndone: () => void;
}

/** "Deshacer redención" (Fase 54, D54-4): muestra qué sale de la cuenta antes de confirmar. */
export default function CdtUndoModal({ cdt, onClose, onUndone }: CdtUndoModalProps) {
  const { data, isLoading, isLoadingError: isError, error, refetch } = useCdtUndoPreview(cdt.id);
  const mutation = useUndoRedeemCdt(cdt.id);
  const requestClose = () => {
    if (!mutation.isPending) onClose();
  };
  const undo = () =>
    mutation.mutate(undefined, {
      onSuccess: () => {
        toast.success('Redención deshecha: el CDT vuelve a estar vigente');
        onUndone();
        onClose();
      },
    });

  return (
    <ModalShell isOpen onClose={requestClose} title={`Deshacer la redención de ${cdt.name}`}>
      {isLoading ? (
        <Skeleton className="h-32" />
      ) : isError || !data ? (
        <QueryErrorState
          message={getApiError(error, 'No se pudo calcular el cambio.')}
          onRetry={() => refetch()}
        />
      ) : (
        <div className="space-y-4">
          <Effect preview={data} />
          {mutation.isError && (
            <p role="alert" className="text-danger text-sm">
              {getApiError(mutation.error)}
            </p>
          )}
          <div className="flex flex-col-reverse gap-3 sm:flex-row">
            <Button
              variant="ghost"
              onClick={requestClose}
              disabled={mutation.isPending}
              className="flex-1"
            >
              Cancelar
            </Button>
            <Button onClick={undo} loading={mutation.isPending} className="flex-1">
              Deshacer redención
            </Button>
          </div>
        </div>
      )}
    </ModalShell>
  );
}

function Effect({ preview }: { preview: CdtUndoPreview }) {
  const { account_name, currency, amount, balance_after, unlinked_interest } = preview;
  if (balance_after == null) {
    return (
      <p className="text-text-muted text-sm">
        El CDT vuelve a estar vigente y a sumar a tu patrimonio. No se mueve ningún saldo, porque lo
        redimiste sin cuenta de destino.
      </p>
    );
  }
  const negative = Number(balance_after) < 0;
  return (
    <>
      <p className="text-text-muted text-sm">
        El CDT vuelve a estar vigente y se borra la transferencia de redención
        {unlinked_interest == null && ' y, si lo hubo, el ingreso de rendimientos'}.
      </p>
      <dl className="space-y-1 text-sm">
        <div className="flex justify-between gap-2">
          <dt className="text-text-muted">Sale de {account_name}</dt>
          <dd className="text-text font-medium tabular-nums">{money(amount, currency)}</dd>
        </div>
        <div className="flex justify-between gap-2">
          <dt className="text-text-muted">Saldo resultante</dt>
          <dd className={`font-medium tabular-nums ${negative ? 'text-danger' : 'text-text'}`}>
            {money(balance_after, currency)}
          </dd>
        </div>
      </dl>
      {negative && (
        <p className="border-warning/30 bg-warning/10 text-text rounded-xl border p-3 text-sm">
          La cuenta quedará en negativo.
        </p>
      )}
      {unlinked_interest != null && (
        <p className="border-warning/30 bg-warning/10 text-text rounded-xl border p-3 text-sm">
          El ingreso de {money(unlinked_interest, currency)} por rendimientos no está vinculado a
          este CDT y no se toca. Si sigue en tus movimientos, bórralo a mano.
        </p>
      )}
    </>
  );
}
