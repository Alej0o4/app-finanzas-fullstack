'use client';

import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { safeTimezone } from '@/lib/dates';
import { readTimezone, writeTimezone } from '@/lib/deviceMemory';
import { useCurrentUser } from '@/lib/hooks/useCurrentUser';
import { corregirZona } from '@/lib/timezoneCorrection';

/**
 * Fase 50 (D50-6/D50-7): único dueño de recordar la zona de la cuenta y de corregir la caché si
 * cambia (recordada vieja, otra cuenta, Ajustes u otro dispositivo). Se monta una vez, en el
 * layout: sus efectos corren después de los de las páginas, que ya tienen el rango nuevo.
 */
export function useTimezoneSync() {
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const zona = user?.timezone ? safeTimezone(user.timezone) : undefined;
  // La recordada se lee al montar, que es la que usaron las queries de esta pestaña: al llegar
  // `users/me`, otra pestaña puede haber escrito ya la nueva.
  const [recordada] = useState(readTimezone);
  const usada = useRef<string | undefined>(undefined);

  useEffect(() => {
    if (!zona) return;
    const anterior = usada.current ?? recordada;
    usada.current = zona;
    writeTimezone(zona);
    if (anterior && anterior !== zona) void corregirZona(queryClient);
  }, [zona, recordada, queryClient]);
}
