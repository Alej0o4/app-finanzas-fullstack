'use client';

import { toast } from 'sonner';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';
import { getApiError } from '@/lib/utils';
import { invalidateAfterTransactionChange } from '@/lib/invalidateAfterTransactionChange';
import type {
  Cdt,
  CdtListResponse,
  CdtUndoPreview,
  CreateCdtPayload,
  RedeemCdtPayload,
  UpdateCdtPayload,
} from '@/types/api';

// Fase 38. El backend es la fuente de verdad: interés causado, valores, alerta y totales llegan
// calculados; aquí no se calcula nada. Las cifras dependen de "hoy" (zona del usuario), así que la
// lectura usa `staleTime: 0` y se re-lee al montar la página o la tarjeta del dashboard.

/** Todos los CDT (vigentes primero, luego redimidos) con `totals` de los vigentes. Una sola
 *  query sin filtro: la página y la tarjeta del dashboard comparten caché. */
export function useCdts(options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: queryKeys.cdts.all(),
    queryFn: async () => (await api.get('cdts/')).data as CdtListResponse,
    staleTime: 0,
    ...options,
  });
}

/** Fase 39: un CDT con cuenta de origen/destino crea o borra transferencias y un ingreso
 *  "Rendimientos", así que toda mutación invalida lo mismo que una transacción, más `cdts`. */
function useInvalidateCdts() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.cdts.all() }),
      invalidateAfterTransactionChange(queryClient),
    ]);
}

export function useCreateCdt() {
  const invalidate = useInvalidateCdts();
  return useMutation({
    mutationFn: async (payload: CreateCdtPayload) => (await api.post('cdts/', payload)).data as Cdt,
    onSuccess: () => invalidate(),
  });
}

export function useUpdateCdt(id: number) {
  const invalidate = useInvalidateCdts();
  return useMutation({
    mutationFn: async (payload: UpdateCdtPayload) =>
      (await api.put(`cdts/${id}`, payload)).data as Cdt,
    // También en error: un 409 (ya redimido en otra pestaña) se arregla re-leyendo la lista.
    onSettled: () => invalidate(),
  });
}

export function useRedeemCdt(id: number) {
  const invalidate = useInvalidateCdts();
  return useMutation({
    mutationFn: async (payload: RedeemCdtPayload) =>
      (await api.post(`cdts/${id}/redeem`, payload)).data as Cdt,
    onSettled: () => invalidate(),
  });
}

/** Cuánto sale de la cuenta si se deshace la redención (Fase 54). */
export function useCdtUndoPreview(id: number) {
  return useQuery({
    queryKey: queryKeys.cdts.undoPreview(id),
    queryFn: async () => (await api.get(`cdts/${id}/undo-redeem`)).data as CdtUndoPreview,
    staleTime: 0,
    gcTime: 0,
    retry: false,
  });
}

export function useUndoRedeemCdt(id: number) {
  const invalidate = useInvalidateCdts();
  return useMutation({
    mutationFn: async () => (await api.post(`cdts/${id}/undo-redeem`)).data as Cdt,
    // Sin devolver la promesa: el modal cierra ya, y la página mueve el foco cuando la tarjeta cambia.
    onSettled: () => {
      void invalidate();
    },
  });
}

/** `onDeleted` avisa a la página, que sigue montada: la tarjeta desaparece al refrescar la lista. */
export function useDeleteCdt(id: number, onDeleted?: () => void) {
  const invalidate = useInvalidateCdts();
  return useMutation({
    mutationFn: async () => {
      await api.delete(`cdts/${id}`);
    },
    // El toast vive aquí: la tarjeta se desmonta al refrescar la lista y TanStack no ejecuta los
    // callbacks por-llamada de un observer desmontado.
    onSuccess: () => {
      toast.success('CDT eliminado');
      onDeleted?.();
      return invalidate();
    },
    // El 409 de un redimido con transferencias trae su propio copy desde el backend
    // ("No se puede borrar un CDT redimido con transferencias vinculadas...").
    onError: (error) => toast.error(getApiError(error), { duration: 8000 }),
  });
}
