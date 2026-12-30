import { useCallback, useRef } from 'react';

/**
 * `Idempotency-Key` ligada al contenido del envío (Fase 58, D58-1). Repetir lo mismo reusa la clave, por si
 * el servidor sí lo guardó y se perdió la respuesta; con otro contenido es otro movimiento y lleva otra.
 * Se recuerdan todos los envíos y no solo el último: cambiar el monto, fallar y volver al primero también es
 * repetir. `renew` se llama al guardar: registrar después algo idéntico ya no es un reintento.
 */
export function useIdempotencyKey() {
  const keysRef = useRef(new Map<string, string>());

  const keyFor = useCallback((payload: unknown) => {
    const signature = JSON.stringify(payload);
    const key = keysRef.current.get(signature) ?? crypto.randomUUID();
    keysRef.current.set(signature, key);
    return key;
  }, []);
  const renew = useCallback(() => keysRef.current.clear(), []);

  return { keyFor, renew };
}
