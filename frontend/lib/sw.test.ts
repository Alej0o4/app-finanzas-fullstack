// Notificaciones del service worker (QA-067): `public/sw.js` se ejecuta con un `self` simulado.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { beforeEach, expect, it, vi } from 'vitest';

type Evento = Record<string, unknown>;

const origen = 'https://oikos.test';
let manejadores: Record<string, (evento: Evento) => void>;
let ventanas: ReturnType<typeof ventana>[];
let mostrada: { data?: { url: string } } | undefined;
const openWindow = vi.fn();

const ventana = (ruta: string, navigate = vi.fn(async () => {})) => ({
  url: origen + ruta,
  focus: vi.fn(async function (this: unknown) {
    return this;
  }),
  navigate,
});

beforeEach(() => {
  manejadores = {};
  ventanas = [];
  mostrada = undefined;
  openWindow.mockReset();
  const self = {
    addEventListener: (nombre: string, fn: (evento: Evento) => void) => (manejadores[nombre] = fn),
    location: { origin: origen },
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

it('con la app cerrada abre el destino del aviso', async () => {
  await recibirYTocar('/');
  expect(openWindow).toHaveBeenCalledWith(`${origen}/`);
});

it('con la app abierta en otra página la enfoca y la lleva al destino', async () => {
  const abierta = ventana('/settings');
  ventanas = [abierta];
  await recibirYTocar('/budgets');
  expect(abierta.focus).toHaveBeenCalled();
  expect(abierta.navigate).toHaveBeenCalledWith(`${origen}/budgets`);
  expect(openWindow).not.toHaveBeenCalled();
});

it('si una ventana ya está en el destino solo la enfoca, sin recargarla', async () => {
  const otra = ventana('/settings');
  const enDestino = ventana('/budgets');
  ventanas = [otra, enDestino];
  await recibirYTocar('/budgets');
  expect(enDestino.focus).toHaveBeenCalled();
  expect(enDestino.navigate).not.toHaveBeenCalled();
  expect(otra.focus).not.toHaveBeenCalled();
});

it('si la ventana no se puede navegar abre una nueva', async () => {
  ventanas = [
    ventana(
      '/settings',
      vi.fn(async () => Promise.reject(new TypeError()))
    ),
  ];
  await recibirYTocar('/budgets');
  expect(openWindow).toHaveBeenCalledWith(`${origen}/budgets`);
});

it('sin destino, o con uno de otro sitio, abre el inicio', async () => {
  await recibirYTocar(undefined);
  await recibirYTocar('https://otro.test/x');
  expect(openWindow.mock.calls).toEqual([[`${origen}/`], [`${origen}/`]]);
});
