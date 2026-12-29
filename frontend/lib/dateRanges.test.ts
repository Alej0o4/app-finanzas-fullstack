import { describe, expect, it } from 'vitest';
import {
  buildDateRange,
  categoryDetailHref,
  compareMonth,
  currentCalendarPeriodRange,
  formatMonthLabel,
  formatMonthName,
  formatMonthParam,
  formatPeriodLabel,
  monthRange,
  monthTransactionsHref,
  normalizeRef,
  parseMonthParam,
  shiftMonth,
  shiftPeriodRef,
} from './dateRanges';

const TODAY = '2026-08-26'; // miércoles

describe('meses', () => {
  it('parseMonthParam rechaza lo que el backend rechazaría', () => {
    expect(parseMonthParam('2026-08')).toEqual({ year: 2026, month: 8 });
    for (const raw of ['2026-00', '2026-13', '0000-05', '2026-8', '2026-08-01', '']) {
      expect(parseMonthParam(raw)).toBeNull();
    }
  });

  it('formatMonthParam es su inverso', () => {
    expect(formatMonthParam({ year: 2026, month: 3 })).toBe('2026-03');
  });

  it('shiftMonth cruza el año en los dos sentidos', () => {
    expect(shiftMonth({ year: 2026, month: 1 }, -1)).toEqual({ year: 2025, month: 12 });
    expect(shiftMonth({ year: 2026, month: 12 }, 1)).toEqual({ year: 2027, month: 1 });
    expect(shiftMonth({ year: 2026, month: 5 }, -29)).toEqual({ year: 2023, month: 12 });
  });

  it('compareMonth ordena por año y luego por mes', () => {
    expect(compareMonth({ year: 2025, month: 12 }, { year: 2026, month: 1 })).toBeLessThan(0);
    expect(compareMonth({ year: 2026, month: 2 }, { year: 2026, month: 2 })).toBe(0);
  });

  it('monthRange termina hoy en el mes en curso y completo en los demás', () => {
    expect(monthRange(2026, 8, TODAY)).toEqual({ start_date: '2026-08-01', end_date: TODAY });
    expect(monthRange(2024, 2, TODAY)).toEqual({
      start_date: '2024-02-01',
      end_date: '2024-02-29',
    });
  });

  it('rótulos sin "de" y con mayúscula inicial', () => {
    expect(formatMonthLabel(2026, 8)).toBe('Agosto 2026');
    expect(formatMonthName(2026, 8)).toBe('agosto');
  });
});

describe('períodos', () => {
  it('la semana arranca el lunes, también si hoy es domingo', () => {
    expect(currentCalendarPeriodRange('week', TODAY).start_date).toBe('2026-08-24');
    expect(currentCalendarPeriodRange('week', '2026-08-30').start_date).toBe('2026-08-24');
    expect(currentCalendarPeriodRange('year', TODAY)).toEqual({
      start_date: '2026-01-01',
      end_date: TODAY,
    });
  });

  it('normalizeRef lleva al inicio del período y descarta lo futuro o inexistente', () => {
    expect(normalizeRef('month', '2026-05-17', TODAY)).toBe('2026-05-01');
    expect(normalizeRef('month', '2026-02-31', TODAY)).toBe('2026-08-01');
    expect(normalizeRef('week', '2027-01-01', TODAY)).toBe('2026-08-24');
    expect(normalizeRef('custom', 'lo-que-sea', TODAY)).toBe('lo-que-sea');
  });

  it('buildDateRange corta hoy el período en curso y completa los pasados', () => {
    expect(buildDateRange('week', TODAY, '', '', TODAY)).toEqual({
      start_date: '2026-08-24',
      end_date: TODAY,
      granularity: 'day',
    });
    expect(buildDateRange('week', '2026-08-19', '', '', TODAY).end_date).toBe('2026-08-23');
    expect(buildDateRange('year', '2025-06-01', '', '', TODAY)).toEqual({
      start_date: '2025-01-01',
      end_date: '2025-12-31',
      granularity: 'month',
    });
  });

  it('un rango personalizado agrupa por mes a partir de 61 días', () => {
    const range = (end: string) => buildDateRange('custom', '', '2026-01-01', end, TODAY);
    expect(range('2026-03-02').granularity).toBe('day');
    expect(range('2026-03-03').granularity).toBe('month');
  });

  it('un rango personalizado a medias cae al mes en curso', () => {
    expect(buildDateRange('custom', '', '2026-01-01', '', TODAY).start_date).toBe('2026-08-01');
  });

  it('shiftPeriodRef salta de inicio en inicio', () => {
    expect(shiftPeriodRef('week', TODAY, -1, TODAY)).toBe('2026-08-17');
    expect(shiftPeriodRef('month', '2026-01-31', 1, TODAY)).toBe('2026-02-01');
    expect(shiftPeriodRef('year', TODAY, -1, TODAY)).toBe('2025-01-01');
  });

  it('formatPeriodLabel nombra el mes una sola vez si la semana no lo cruza', () => {
    expect(formatPeriodLabel('week', TODAY, '', '', TODAY)).toBe('Semana del 24 al 30 de agosto');
    expect(formatPeriodLabel('week', '2026-08-01', '', '', TODAY)).toBe(
      'Semana del 27 de julio al 2 de agosto'
    );
    expect(formatPeriodLabel('week', '2026-01-01', '', '', TODAY)).toBe(
      'Semana del 29 de diciembre al 4 de enero de 2026'
    );
    expect(formatPeriodLabel('custom', '', '2026-03-01', '2026-03-15', TODAY)).toBe(
      'Desde el 1 de marzo hasta el 15 de marzo'
    );
  });
});

describe('enlaces', () => {
  it('llevan el mes completo y el preset custom', () => {
    expect(monthTransactionsHref(2026, 2)).toBe(
      '/transactions?start=2026-02-01&end=2026-02-28&preset=custom'
    );
    expect(monthTransactionsHref(2026, 2, 7)).toContain('&category=7');
    expect(categoryDetailHref(7, { year: 2026, month: 2 }, 'COP')).toBe(
      '/categories/7?month=2026-02&currency=COP'
    );
  });
});
