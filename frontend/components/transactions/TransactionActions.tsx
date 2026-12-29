'use client';

import { Pencil, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { useConfirmStore } from '@/store/useConfirmStore';
import type { Transaction } from '@/types/api';

interface TransactionActionsProps {
  tx: Transaction;
  onEdit: (transaction: Transaction) => void;
  onDelete: (id: number) => void;
}

const CDT_REASON =
  'Es el rendimiento de un CDT. Para quitarlo, deshaz la redención desde la página de CDT.';

/** Editar y eliminar de una fila de movimiento. El rendimiento de un CDT no se borra (el servidor
 *  responde 409): el botón queda `aria-disabled` y no `disabled` para poder explicar por qué al
 *  pasar, enfocar o tocar (Fase 54, D54-3). */
export default function TransactionActions({ tx, onEdit, onDelete }: TransactionActionsProps) {
  const locked = tx.cdt_id != null;
  return (
    <div className="flex items-center gap-1 opacity-100 sm:opacity-0 sm:transition-opacity sm:group-focus-within:opacity-100 sm:group-hover:opacity-100">
      <button
        type="button"
        onClick={() => onEdit(tx)}
        className="text-text-muted hover:text-text hover:bg-surface-elevated rounded-lg p-2 transition-colors active:scale-95"
        aria-label="Editar transacción"
      >
        <Pencil size={16} />
      </button>
      <button
        type="button"
        onClick={() =>
          locked
            ? toast.info(CDT_REASON)
            : useConfirmStore.getState().confirm('¿Borrar esta transacción?', () => onDelete(tx.id))
        }
        aria-disabled={locked}
        title={locked ? CDT_REASON : undefined}
        className={`text-text-muted rounded-lg p-2 transition-colors ${locked ? 'cursor-not-allowed opacity-40' : 'hover:text-danger hover:bg-surface-elevated active:scale-95'}`}
        aria-label="Eliminar transacción"
      >
        <Trash2 size={16} />
      </button>
    </div>
  );
}
