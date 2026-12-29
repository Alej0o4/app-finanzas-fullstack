import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  currentMonthInZone,
  dayInZone,
  deviceTimezone,
  hourInZone,
  safeTimezone,
  todayInZone,
} from './dates';

afterEach(() => vi.useRealTimers());

describe('dayInZone', () => {
  it('usa el día de la zona del usuario, no el día UTC', () => {
    expect(dayInZone('2026-03-01T03:00:00Z', 'America/Bogota')).toBe('2026-02-28');
    expect(dayInZone('2026-03-01T03:00:00Z', 'Europe/Madrid')).toBe('2026-03-01');
    expect(dayInZone('2026-12-31T15:30:00Z', 'Asia/Tokyo')).toBe('2027-01-01');
  });

  it('respeta el cambio de hora', () => {
    // Nueva York pasa de UTC-5 a UTC-4 el 2026-03-08.
    expect(dayInZone('2026-03-08T04:30:00Z', 'America/New_York')).toBe('2026-03-07');
    expect(dayInZone('2026-03-09T04:30:00Z', 'America/New_York')).toBe('2026-03-09');
  });

  it('devuelve vacío con una fecha inválida', () => {
    expect(dayInZone('no-es-fecha', 'America/Bogota')).toBe('');
  });
});

describe('hoy, mes y hora en la zona', () => {
  const now = new Date('2027-01-01T02:00:00Z');

  it('siguen en el año anterior si en la zona aún no cambió', () => {
    expect(todayInZone('America/Bogota', now)).toBe('2026-12-31');
    expect(currentMonthInZone('America/Bogota', now)).toEqual({ year: 2026, month: 12 });
    expect(hourInZone('America/Bogota', now)).toBe(21);
  });

  it('la medianoche es la hora 0', () => {
    expect(hourInZone('America/Bogota', new Date('2026-06-10T05:00:00Z'))).toBe(0);
  });

  it('sin instante usan el reloj', () => {
    vi.useFakeTimers();
    vi.setSystemTime(now);
    expect(todayInZone('America/Bogota')).toBe('2026-12-31');
    expect(todayInZone('UTC')).toBe('2027-01-01');
  });
});

describe('safeTimezone', () => {
  it('cae a la zona del dispositivo si no la reconoce o falta', () => {
    expect(safeTimezone('America/Bogota')).toBe('America/Bogota');
    for (const zone of ['Marte/Olympus', '', null, undefined]) {
      expect(safeTimezone(zone)).toBe(deviceTimezone());
    }
  });
});
