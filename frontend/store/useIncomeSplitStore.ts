import { create } from 'zustand';

/** Ingreso recién guardado que se ofrece repartir en sobres (Fase 47, D47-15). Vive en un store porque
 *  el diálogo debe sobrevivir al cierre del formulario y a la redirección desde `/capture`. */
interface IncomeSplitState {
  transactionId: number | null;
  offer: (transactionId: number) => void;
  close: () => void;
}

export const useIncomeSplitStore = create<IncomeSplitState>((set) => ({
  transactionId: null,
  offer: (transactionId) => set({ transactionId }),
  close: () => set({ transactionId: null }),
}));
