'use client';

import { useEffect } from 'react';
import { useCurrentUser } from '@/lib/hooks/useCurrentUser';
import { syncPushSubscription } from '@/lib/pushSubscription';

/**
 * Renueva la suscripción push de este navegador una vez por carga (Fase 44, D44-9). Vive en el
 * layout y no en la campana para que funcione aunque nunca se abra la bandeja.
 */
export default function PushSubscriptionSync() {
  const { data: user } = useCurrentUser();
  const userId = user?.id;

  useEffect(() => {
    if (userId === undefined) return;
    syncPushSubscription().catch(() => {
      // Silencioso a propósito: la bandeja in-app es el canal garantizado (Decisión 13.2.3) y se
      // vuelve a intentar en la próxima carga.
    });
  }, [userId]);

  return null;
}
