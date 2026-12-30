import { useCallback, useRef } from 'react';

/**
 * `Idempotency-Key` ligada al contenido del envío (Fase 58, D58-1). Repetir lo mismo reusa la clave, por si
 * el servidor sí lo guardó y se perdió la respuesta; con otro contenido es otro movimiento y lleva otra.
 * `renew` se llama al guardar: registrar después algo idéntico ya no es un reintento.
 */
export function useIdempotencyKey() {
  const attemptRef = useRef<{ signature: string; key: string } | null>(null);

  const keyFor = useCallback((payload: unknown) => {
    const signature = JSON.stringify(payload);
    if (attemptRef.current?.signature !== signature) {
      attemptRef.current = { signature, key: crypto.randomUUID() };
    }
    return attemptRef.current.key;
  }, []);
  const renew = useCallback(() => {
    attemptRef.current = null;
  }, []);

  return { keyFor, renew };
}
