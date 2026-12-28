'use client';

import { useSyncExternalStore } from 'react';
import { deviceTimezone, safeTimezone } from '@/lib/dates';
import { readTimezone } from '@/lib/deviceMemory';
import { useCurrentUser } from '@/lib/hooks/useCurrentUser';

// La recordada solo se usa antes de tener la de la cuenta, así que no hay cambios que escuchar.
const sinSuscripcion = () => () => {};

/**
 * Fase 34 §F1 — acceso único a la zona horaria del usuario.
 *
 * - `timezone`: la zona de la cuenta (`User.timezone`) o, mientras llega `/users/me`, la
 *   recordada en el dispositivo (Fase 50, D50-6); `undefined` si no hay ninguna. Las queries que
 *   mandan un rango dependiente de la zona se habilitan con `ready`: calcularlo con la zona
 *   equivocada pediría (y cachearía) el período errado. Si la recordada estaba vieja, lo corrige
 *   `useTimezoneSync`.
 * - `displayTimezone`: siempre definida; cae a la del dispositivo mientras no hay usuario. Es
 *   para formatear fechas en pantalla, donde un parpadeo de zona es inocuo.
 */
export function useTimezone() {
  const { data: user } = useCurrentUser();
  // El snapshot de servidor es `undefined`: la hidratación coincide con el SSR.
  const recordada = useSyncExternalStore(sinSuscripcion, readTimezone, () => undefined);
  const timezone = user?.timezone ? safeTimezone(user.timezone) : recordada;
  return {
    timezone,
    ready: timezone !== undefined,
    displayTimezone: timezone ?? deviceTimezone(),
  };
}
