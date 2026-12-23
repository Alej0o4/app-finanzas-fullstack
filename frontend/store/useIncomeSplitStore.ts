import { create } from 'zustand';

/** Ingresos recién guardados que se ofrecen repartir en sobres (Fase 47, D47-15). Vive en un store porque
 *  el diálogo debe sobrevivir al cierre del formulario y a la redirección desde `/capture`. Es una cola:
 *  confirmar dos ingresos recurrentes seguidos ofrece los dos, uno tras otro. */
interface IncomeSplitState {
  queue: number[];
  offer: (transactionId: number) => void;
  /** Quita ese ingreso de la cola (repartido, descartado o sin nada que proponer). */
  dismiss: (transactionId: number) => void;
}

export const useIncomeSplitStore = create<IncomeSplitState>((set) => ({
  queue: [],
  offer: (transactionId) => set((s) => ({ queue: [...s.queue, transactionId] })),
  dismiss: (transactionId) => set((s) => ({ queue: s.queue.filter((id) => id !== transactionId) })),
}));
