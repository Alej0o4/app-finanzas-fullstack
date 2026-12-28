/**
 * Lo que este dispositivo recuerda de la sesión (Fase 50, D50-6 y D50-13), en `localStorage`.
 * Todo acceso va en try/catch: el almacenamiento puede faltar (SSR) o estar bloqueado, y en ese
 * caso la app se comporta como si no recordara nada. Se borra al cerrar o perder la sesión.
 */
const ZONA = 'oikos.timezone';
const PENDIENTES = 'oikos.hadPending';

const leer = (clave: string): string | null => {
  try {
    return window.localStorage.getItem(clave);
  } catch {
    return null;
  }
};

const escribir = (clave: string, valor: string | null): void => {
  try {
    if (valor === null) window.localStorage.removeItem(clave);
    else window.localStorage.setItem(clave, valor);
  } catch {
    // Sin almacenamiento no se recuerda.
  }
};

/** Última zona IANA de la cuenta, o `undefined` si no hay o no es válida. */
export function readTimezone(): string | undefined {
  const zona = leer(ZONA);
  if (!zona) return undefined;
  try {
    new Intl.DateTimeFormat('en-CA', { timeZone: zona });
    return zona;
  } catch {
    return undefined;
  }
}

export const writeTimezone = (zona: string): void => escribir(ZONA, zona);

/** ¿La última vez había pendientes por revisar? (D50-13) */
export const readHadPending = (): boolean => leer(PENDIENTES) === '1';

export const writeHadPending = (hay: boolean): void => escribir(PENDIENTES, hay ? '1' : '0');

export function forgetDevice(): void {
  escribir(ZONA, null);
  escribir(PENDIENTES, null);
}
