import type { QueryClient } from '@tanstack/react-query';
import { queryKeys } from '@/lib/queryKeys';

/**
 * Invalida todo lo que cambia al crear, editar, borrar o confirmar una transacción. Es la lista
 * única: una query nueva que dependa de las transacciones se agrega aquí. Son prefijos, así que
 * cubren todos los meses, páginas y detalles en caché.
 */
export function invalidateAfterTransactionChange(queryClient: QueryClient): Promise<unknown> {
  return Promise.all(
    [
      queryKeys.transactions.all(),
      queryKeys.accounts.all(),
      queryKeys.accounts.summary(),
      ['account'],
      ['account-monthly-summary'],
      ['account-category-breakdown'],
      ['account-budgets-progress'],
      queryKeys.dashboard.summary(),
      queryKeys.dashboard.categoryBreakdown(),
      queryKeys.budgets.progress(),
      ['analytics-cashflow'],
      ['analytics-categories'],
      // Fase 36: un gasto enlazado cambia el saldo y los gastos enlazados de algún sobre.
      queryKeys.funds.all(),
      queryKeys.funds.details(),
    ].map((queryKey) => queryClient.invalidateQueries({ queryKey }))
  );
}
