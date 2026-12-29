import { create } from 'zustand';
import { useIncomeSplitStore } from '@/store/useIncomeSplitStore';
import type { Transaction } from '@/types/api';

type SavedTransaction = Pick<Transaction, 'id' | 'type'>;

/** Movimientos recién registrados por los que se pregunta si pagan un recurrente (Fase 52, D52-9). En
 *  un store por lo mismo que `useIncomeSplitStore`: sobrevive al cierre del formulario y a la
 *  redirección desde `/capture`. */
interface RecurringMatchState {
  queue: SavedTransaction[];
  offer: (transaction: SavedTransaction) => void;
  /** Termina con ese movimiento (enlazado, descartado o sin parecido) y, si es un ingreso, sigue con
   *  el reparto en sobres: los dos diálogos nunca salen a la vez. */
  finish: (transaction: SavedTransaction) => void;
}

export const useRecurringMatchStore = create<RecurringMatchState>((set) => ({
  queue: [],
  offer: ({ id, type }) => set((s) => ({ queue: [...s.queue, { id, type }] })),
  finish: ({ id, type }) => {
    set((s) => ({ queue: s.queue.filter((t) => t.id !== id) }));
    if (type === 'income') useIncomeSplitStore.getState().offer(id);
  },
}));
