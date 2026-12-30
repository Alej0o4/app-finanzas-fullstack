import type { QueryClient } from '@tanstack/react-query';
import { queryKeys } from '@/lib/queryKeys';

const invalidate = (queryClient: QueryClient, keys: (readonly unknown[])[]) =>
  Promise.all(keys.map((queryKey) => queryClient.invalidateQueries({ queryKey })));

/** Todo lo que trae el nombre de una categoría dentro de otra respuesta (QA-064). */
export const invalidateAfterCategoryChange = (queryClient: QueryClient) =>
  invalidate(queryClient, [
    queryKeys.categories.all(),
    ['category'],
    queryKeys.dashboard.categoryBreakdown(),
    queryKeys.budgets.progress(),
    ['account-category-breakdown'],
    ['account-budgets-progress'],
    ['analytics-categories'],
    queryKeys.funds.details(), // gastos enlazados
    queryKeys.recurring.all(),
  ]);

/** Lo mismo para una cuenta. */
export const invalidateAfterAccountChange = (queryClient: QueryClient) =>
  invalidate(queryClient, [queryKeys.accounts.all(), ['account'], queryKeys.recurring.all()]);
