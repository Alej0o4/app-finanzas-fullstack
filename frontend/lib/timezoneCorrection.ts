import type { Query, QueryClient } from '@tanstack/react-query';

/**
 * Raíces de query cuyo resultado depende de la zona: porque el `queryFn` manda un rango o un mes
 * calculado con ella, o porque el backend resuelve "hoy" o los límites del período en la zona de
 * la cuenta. Cuentas, categorías, notificaciones y preferencias no dependen de fechas.
 */
const DEPENDEN_DE_LA_ZONA = new Set([
  'dashboardSummary',
  'budgets-progress',
  'budgets',
  'dashboard-category-breakdown',
  'transactions',
  'account-monthly-summary',
  'account-category-breakdown',
  'account-budgets-progress',
  'analytics-cashflow',
  'analytics-categories',
  'funds',
  'fund',
  'fund-split',
  'recurring',
  'recurring-match',
  'recurring-payment-candidates',
  'cdts',
]);

const predicate = (query: Query) => DEPENDEN_DE_LA_ZONA.has(query.queryKey[0] as string);

/**
 * Fase 50 (D50-7): la zona de la cuenta no es la que se venía usando. Primero se cancela:
 * `invalidateQueries` no descarta una primera carga en vuelo, y su respuesta (con el rango viejo)
 * quedaría en caché como buena.
 */
export async function corregirZona(queryClient: QueryClient): Promise<void> {
  await queryClient.cancelQueries({ predicate });
  await queryClient.invalidateQueries({ predicate });
}
