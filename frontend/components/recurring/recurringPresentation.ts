import { capitalizeFirst, formatDate } from '@/lib/utils';
import type { RecurringFrequency } from '@/types/api';

// Fase 37: solo presentación de campos que ya llegan calculados del backend.

export const FREQUENCY_LABELS: Record<RecurringFrequency, string> = {
  weekly: 'Semanal',
  monthly: 'Mensual',
  yearly: 'Anual',
};

/** Texto corto de la cadencia para junto al monto ("/ mes"). */
export const FREQUENCY_SUFFIX: Record<RecurringFrequency, string> = {
  weekly: 'por semana',
  monthly: 'por mes',
  yearly: 'por año',
};

/** `YYYY-MM` → "Octubre de 2026". */
export function formatMonthLabel(month: string): string {
  return capitalizeFirst(
    formatDate(`${month}-01T12:00:00Z`, 'es-CO', 'UTC', { month: 'long', year: 'numeric' })
  );
}
