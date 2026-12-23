import { api } from '@/lib/api';

/** Marca de que en este navegador se activaron los avisos push. No prueba que la suscripción siga
 *  viva (Fase 44): solo permite volver a crearla sin pedir nada si el navegador la perdió. */
const OPTED_IN_KEY = 'oikos_push_opted_in';

export type PushSyncAction = 'register' | 'resubscribe' | 'none';

/**
 * Qué hacer al abrir la app (Fase 44, D44-8). Con suscripción se vuelve a registrar, porque el
 * backend pudo haberla borrado (404/410 del push service) y su alta es un upsert por `endpoint`.
 * Sin suscripción solo se recrea si el usuario ya la había activado aquí.
 */
export function pushSyncAction(state: {
  permission: NotificationPermission;
  hasSubscription: boolean;
  optedIn: boolean;
}): PushSyncAction {
  if (state.permission !== 'granted') return 'none';
  if (state.hasSubscription) return 'register';
  return state.optedIn ? 'resubscribe' : 'none';
}

export function isPushSupported(): boolean {
  return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
}

function readOptedIn(): boolean {
  try {
    return localStorage.getItem(OPTED_IN_KEY) === '1';
  } catch {
    return false;
  }
}

function markOptedIn() {
  try {
    localStorage.setItem(OPTED_IN_KEY, '1');
  } catch {
    // Sin localStorage no se puede recrear sola una suscripción perdida; el botón sigue disponible.
  }
}

/** Convierte una clave VAPID base64url (la que devuelve el backend) a Uint8Array,
 *  el formato que exige `PushManager.subscribe({ applicationServerKey })`. El
 *  `Uint8Array<ArrayBuffer>` explícito es requerido por el tipado de BufferSource. */
function urlBase64ToUint8Array(base64String: string): Uint8Array<ArrayBuffer> {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
  const rawData = window.atob(base64);
  const outputArray = new Uint8Array(new ArrayBuffer(rawData.length));
  for (let i = 0; i < rawData.length; i++) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

async function registerSubscription(subscription: PushSubscription): Promise<void> {
  // subscription.toJSON() ya da el shape { endpoint, keys: { p256dh, auth } }.
  const json = subscription.toJSON();
  if (!json.endpoint || !json.keys?.p256dh || !json.keys?.auth) {
    throw new Error('Suscripción push incompleta del navegador');
  }
  await api.post('push/subscribe', {
    endpoint: json.endpoint,
    keys: { p256dh: json.keys.p256dh, auth: json.keys.auth },
  });
  markOptedIn();
}

export async function getPushSubscription(): Promise<PushSubscription | null> {
  const registration = await navigator.serviceWorker.ready;
  return registration.pushManager.getSubscription();
}

/** Crea la suscripción del navegador y la registra en el backend. Requiere el permiso concedido. */
export async function subscribeToPush(): Promise<void> {
  // Endpoint público, pero responde 503 si VAPID no está configurado en el backend.
  const keyResponse = await api.get('push/vapid-public-key');
  const { public_key: publicKey } = keyResponse.data as { public_key: string };
  if (!publicKey) throw new Error('VAPID_PUBLIC_KEY sin configurar');

  const registration = await navigator.serviceWorker.ready;
  const subscription = await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(publicKey),
  });
  await registerSubscription(subscription);
}

/** Mantiene viva la suscripción de este navegador. Lanza si falla; quien llama decide qué hacer. */
export async function syncPushSubscription(): Promise<void> {
  if (!isPushSupported() || Notification.permission !== 'granted') return;
  const subscription = await getPushSubscription();
  const action = pushSyncAction({
    permission: Notification.permission,
    hasSubscription: subscription !== null,
    optedIn: readOptedIn(),
  });
  if (action === 'register' && subscription) await registerSubscription(subscription);
  else if (action === 'resubscribe') await subscribeToPush();
}
