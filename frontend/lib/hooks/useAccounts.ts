'use client';

import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';
import type { Account, AccountAvailability } from '@/types/api';

/** Lista de cuentas del usuario (`GET /accounts/`) — reemplaza el useQuery inline
 *  duplicado en 10 páginas/componentes (Fase 25 §25.4). */
export function useAccounts(options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: queryKeys.accounts.all(),
    queryFn: async () => {
      const response = await api.get('accounts/');
      return response.data as Account[];
    },
    ...options,
  });
}

/** Sobres, recurrentes pendientes y disponible de cada cuenta (Fase 60). */
export function useAccountsAvailability() {
  return useQuery({
    queryKey: queryKeys.accounts.availability(),
    queryFn: async () => (await api.get('accounts/availability')).data as AccountAvailability[],
  });
}
