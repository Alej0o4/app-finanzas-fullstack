import { describe, expect, it } from 'vitest';
import { pushSyncAction } from './pushSubscription';

describe('pushSyncAction', () => {
  it('vuelve a registrar una suscripción existente, tenga o no la marca', () => {
    for (const optedIn of [true, false]) {
      expect(pushSyncAction({ permission: 'granted', hasSubscription: true, optedIn })).toBe(
        'register'
      );
    }
  });

  it('recrea una suscripción perdida si ya se había activado en este navegador', () => {
    expect(pushSyncAction({ permission: 'granted', hasSubscription: false, optedIn: true })).toBe(
      'resubscribe'
    );
  });

  it('no suscribe a quien nunca lo activó', () => {
    expect(pushSyncAction({ permission: 'granted', hasSubscription: false, optedIn: false })).toBe(
      'none'
    );
  });

  it('no hace nada sin permiso concedido', () => {
    for (const permission of ['default', 'denied'] as const) {
      expect(pushSyncAction({ permission, hasSubscription: true, optedIn: true })).toBe('none');
    }
  });
});
