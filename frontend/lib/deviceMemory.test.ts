import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  forgetDevice,
  readHadPending,
  readTimezone,
  writeHadPending,
  writeTimezone,
} from './deviceMemory';

const almacen = () => {
  const datos = new Map<string, string>();
  return {
    getItem: (k: string) => datos.get(k) ?? null,
    setItem: (k: string, v: string) => void datos.set(k, v),
    removeItem: (k: string) => void datos.delete(k),
  };
};

afterEach(() => vi.unstubAllGlobals());

describe('deviceMemory', () => {
  it('recuerda la zona y los pendientes, y los olvida', () => {
    vi.stubGlobal('window', { localStorage: almacen() });
    writeTimezone('America/Bogota');
    writeHadPending(true);
    expect(readTimezone()).toBe('America/Bogota');
    expect(readHadPending()).toBe(true);
    forgetDevice();
    expect(readTimezone()).toBeUndefined();
    expect(readHadPending()).toBe(false);
  });

  it('descarta una zona corrupta', () => {
    const localStorage = almacen();
    localStorage.setItem('oikos.timezone', 'No/Existe');
    vi.stubGlobal('window', { localStorage });
    expect(readTimezone()).toBeUndefined();
  });

  it.each([
    ['sin window', undefined],
    [
      'con localStorage bloqueado',
      {
        get localStorage(): Storage {
          throw new Error('SecurityError');
        },
      },
    ],
  ])('no falla %s', (_caso, win) => {
    vi.stubGlobal('window', win);
    expect(() => {
      writeTimezone('UTC');
      writeHadPending(true);
      forgetDevice();
    }).not.toThrow();
    expect(readTimezone()).toBeUndefined();
    expect(readHadPending()).toBe(false);
  });
});
