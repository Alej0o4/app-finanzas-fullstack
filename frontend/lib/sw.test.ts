// Notificaciones del service worker (QA-067): `public/sw.js` se ejecuta con un `self` simulado.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { beforeEach, expect, it, vi } from 'vitest';

type Evento = Record<string, unknown>;

let manejadores: Record<string, (evento: Evento) => void>;
let ventanas: { postMessage: () => void; focus: () => Promise<void> }[];
let mostrada: { data?: { url: string } } | undefined;
const openWindow = vi.fn();

beforeEach(() => {
  manejadores = {};
  ventanas = [];
  mostrada = undefined;
  openWindow.mockReset();
  const self = {
    addEventListener: (nombre: string, fn: (evento: Evento) => void) => (manejadores[nombre] = fn),
    location: { origin: 'https://oikos.test' },
    registration: {
      showNotification: async (_titulo: string, opciones: typeof mostrada) => {
        mostrada = opciones;
      },
    },
    clients: { matchAll: async () => ventanas, openWindow },
  };
  const codigo = readFileSync(path.join(__dirname, '../public/sw.js'), 'utf8');
  vm.runInNewContext(codigo, { self, URL, caches: {}, fetch: vi.fn() });
});

async function lanzar(nombre: string, evento: Evento) {
  let espera: unknown;
  manejadores[nombre]({ ...evento, waitUntil: (promesa: unknown) => (espera = promesa) });
  await espera;
}
/** Llega un push con ese destino y se toca la notificación. */
async function recibirYTocar(url: string | undefined) {
  await lanzar('push', { data: { json: () => ({ title: 'Aviso', body: 'x', url }) } });
  await lanzar('notificationclick', { notification: { close: vi.fn(), data: mostrada?.data } });
}

it('con la app cerrada abre el destino del aviso, o el inicio si no trae', async () => {
  await recibirYTocar('/budgets');
  await recibirYTocar('/');
  await recibirYTocar(undefined);
  expect(openWindow.mock.calls).toEqual([['/budgets'], ['/'], ['/']]);
});

it('con la app abierta enfoca la ventana y le pasa el destino, sin recargarla', async () => {
  const reciente = { postMessage: vi.fn(), focus: vi.fn(async () => {}) };
  const otra = { postMessage: vi.fn(), focus: vi.fn(async () => {}) };
  ventanas = [reciente, otra];
  await recibirYTocar('/budgets');
  expect(reciente.focus).toHaveBeenCalled();
  expect(reciente.postMessage).toHaveBeenCalledWith({
    type: 'open-notification',
    path: '/budgets',
  });
  expect(otra.focus).not.toHaveBeenCalled();
  expect(openWindow).not.toHaveBeenCalled();
});
