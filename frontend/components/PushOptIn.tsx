'use client';

import { useEffect, useState } from 'react';
import { BellPlus } from 'lucide-react';
import { getPushSubscription, isPushSupported, subscribeToPush } from '@/lib/pushSubscription';

type PushOptInState = 'idle' | 'done' | 'blocked' | 'unavailable';

/**
 * Opt-in discreto de push web (Fase 13 §13.2): se monta en el footer del popover de
 * notificaciones — nunca un modal que bloquee. Maneja silenciosamente todo fallo:
 * permiso denegado, push no soportado, 503 de VAPID y suscripción ya existente.
 * iOS sin service worker/push soportado → no renderiza nada. El botón aparece siempre que este
 * navegador no tenga suscripción; mantenerla registrada es tarea de `PushSubscriptionSync` (Fase 44).
 */
export default function PushOptIn() {
  const [status, setStatus] = useState<PushOptInState>('idle');

  useEffect(() => {
    let cancelled = false;

    void (async () => {
      // Fuerza una continuación async para que ninguna transición de estado ocurra
      // de forma síncrona dentro del efecto (regla react-hooks/set-state-in-effect).
      await Promise.resolve();

      if (!isPushSupported()) {
        if (!cancelled) setStatus('unavailable');
        return;
      }

      if (Notification.permission === 'denied') {
        if (!cancelled) setStatus('blocked');
        return;
      }

      try {
        const existing = await getPushSubscription();
        // Con permiso revocado y vuelto a 'default' el navegador ya no tiene suscripción: queda
        // 'idle' y se muestra el botón.
        if (existing && !cancelled) setStatus('done');
      } catch {
        if (!cancelled) setStatus('unavailable');
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  const handleOptIn = async () => {
    if (status !== 'idle') return;

    try {
      let permission = Notification.permission;
      if (permission === 'default') {
        permission = await Notification.requestPermission();
      }
      if (permission !== 'granted') {
        setStatus('blocked');
        return;
      }

      await subscribeToPush();
      setStatus('done');
    } catch {
      // Fallo silencioso (denegado, 503 de VAPID, red, navegador sin consentimiento):
      // la bandeja in-app sigue siendo el canal garantizado (Decisión 13.2.3).
      setStatus('unavailable');
    }
  };

  if (status !== 'idle') return null;

  return (
    <div className="border-border/40 text-text-muted flex items-center justify-between gap-2 border-t px-3 py-2">
      <span className="text-[11px]">¿Quieres avisos fuera de Oikos?</span>
      <button
        type="button"
        onClick={handleOptIn}
        className="text-text hover:bg-surface flex shrink-0 cursor-pointer items-center gap-1 rounded-md px-1.5 py-1 text-[11px] font-medium transition-colors active:scale-95"
      >
        <BellPlus size={12} />
        Activar
      </button>
    </div>
  );
}
