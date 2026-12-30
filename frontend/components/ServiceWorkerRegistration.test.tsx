// @vitest-environment jsdom
// Una notificación tocada con la app abierta (QA-067).
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import ServiceWorkerRegistration from './ServiceWorkerRegistration';
import { useUiStore } from '@/store/useUiStore';

const push = vi.fn();
const router = { push };
vi.mock('next/navigation', () => ({ useRouter: () => router }));

const sw = Object.assign(new EventTarget(), { register: vi.fn(async () => {}) });
const avisar = (data: unknown) => sw.dispatchEvent(new MessageEvent('message', { data }));
const tocar = (path: string) => avisar({ type: 'open-notification', path });

beforeEach(() => {
  push.mockReset();
  Object.defineProperty(navigator, 'serviceWorker', { value: sw, configurable: true });
  window.history.replaceState(null, '', '/transactions');
  render(
    <>
      <ServiceWorkerRegistration />
      <input aria-label="Monto" />
    </>
  );
});
afterEach(() => {
  useUiStore.setState({ openDialogs: 0 });
  cleanup();
});

it('va al destino, y no recarga si ya está ahí', () => {
  tocar('/transactions');
  avisar({ type: 'otra-cosa', path: '/x' });
  expect(push).not.toHaveBeenCalled();
  tocar('/');
  expect(push).toHaveBeenCalledExactlyOnceWith('/');
});

it('con un diálogo abierto o escribiendo en un campo no se mueve', () => {
  useUiStore.setState({ openDialogs: 1 });
  tocar('/budgets');
  useUiStore.setState({ openDialogs: 0 });
  screen.getByLabelText('Monto').focus();
  tocar('/budgets');
  expect(push).not.toHaveBeenCalled();
});
