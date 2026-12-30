'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useUiStore } from '@/store/useUiStore';

/** Hay algo a medio escribir: un diálogo abierto o el cursor en un campo. */
function isBusy() {
  return (
    useUiStore.getState().openDialogs > 0 ||
    Boolean(document.activeElement?.matches('input, textarea, select'))
  );
}

/**
 * Registra el service worker de Oikos (`/sw.js`, Fase 13 §13.1) con feature-detection:
 * Safari de escritorio y navegadores viejos no soportan SW, y el registro es opcional
 * (mejora progresiva para instalabilidad y push) — un fallo jamás debe tumbar la app.
 *
 * También abre el destino de una notificación tocada con la app ya abierta (QA-067). Con algo a medio
 * escribir no navega, para no perderlo: el aviso sigue en la campana.
 */
export default function ServiceWorkerRegistration() {
  const router = useRouter();

  useEffect(() => {
    if (!('serviceWorker' in navigator)) return;
    navigator.serviceWorker.register('/sw.js').catch(() => {
      // Silencioso a propósito: el app funciona sin SW; solo pierde PWA/push.
    });

    const handleMessage = ({ data }: MessageEvent) => {
      if (data?.type !== 'open-notification' || data.path === window.location.pathname) return;
      if (!isBusy()) router.push(data.path);
    };
    navigator.serviceWorker.addEventListener('message', handleMessage);
    return () => navigator.serviceWorker.removeEventListener('message', handleMessage);
  }, [router]);

  return null;
}
