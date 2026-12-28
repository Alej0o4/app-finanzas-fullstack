import { AxiosError, type InternalAxiosRequestConfig } from 'axios';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// Sin DOM ni red (Fase 50, D50-25): `document` y `window` simulados y el adapter de axios
// reemplazado. El módulo se reimporta en cada test porque guarda el estado de la renovación.

let location: { pathname: string; href: string };
let llamadas: string[];
let renovada: boolean;
let renovacionFalla: boolean;

function responder(config: InternalAxiosRequestConfig, status: number) {
  const response = { status, statusText: '', headers: {}, config, data: {} };
  if (status < 400) return Promise.resolve(response);
  return Promise.reject(
    new AxiosError('error', AxiosError.ERR_BAD_REQUEST, config, null, response)
  );
}

async function cargarApi() {
  const { api } = await import('./api');
  api.defaults.adapter = async (config) => {
    llamadas.push(config.url!);
    await Promise.resolve();
    if (config.url === 'auth/refresh') {
      if (renovacionFalla) return responder(config, 401);
      renovada = true;
      return responder(config, 200);
    }
    return responder(config, renovada ? 200 : 401);
  };
  return api;
}

const refrescos = () => llamadas.filter((url) => url === 'auth/refresh').length;

beforeEach(() => {
  vi.resetModules();
  llamadas = [];
  renovada = false;
  renovacionFalla = false;
  location = { pathname: '/', href: '/' };
  vi.stubGlobal('window', { location });
  // Sesión con la cookie de vencimiento presente: aquí se prueba el camino del 401.
  vi.stubGlobal('document', { cookie: 'csrf_token=abc; access_expires_at=1000' });
});

afterEach(() => vi.unstubAllGlobals());

describe('renovación de sesión tras un 401', () => {
  it('varios 401 a la vez comparten una sola renovación y todas se reintentan', async () => {
    const api = await cargarApi();

    const respuestas = await Promise.all([api.get('a/'), api.get('b/'), api.get('c/')]);

    expect(respuestas.map((r) => r.status)).toEqual([200, 200, 200]);
    expect(refrescos()).toBe(1);
    expect(llamadas.filter((url) => url !== 'auth/refresh').sort()).toEqual([
      'a/',
      'a/',
      'b/',
      'b/',
      'c/',
      'c/',
    ]);
  });

  it('si la renovación falla rechaza todas y redirige a /login', async () => {
    renovacionFalla = true;
    const api = await cargarApi();

    const resultados = await Promise.allSettled([api.get('a/'), api.get('b/'), api.get('c/')]);

    expect(resultados.map((r) => r.status)).toEqual(['rejected', 'rejected', 'rejected']);
    expect(refrescos()).toBe(1);
    expect(location.href).toBe('/login');
  });

  it.each(['/login', '/register', '/forgot-password', '/reset-password', '/verify-email'])(
    'en %s no redirige',
    async (ruta) => {
      renovacionFalla = true;
      location.pathname = ruta;
      location.href = ruta;
      const api = await cargarApi();

      await expect(api.get('a/')).rejects.toThrow();

      expect(location.href).toBe(ruta);
    }
  );

  it('el 401 de auth/refresh rechaza sin encolarse ni renovar de nuevo', async () => {
    renovacionFalla = true;
    const api = await cargarApi();

    await expect(api.post('auth/refresh')).rejects.toMatchObject({ response: { status: 401 } });

    expect(llamadas).toEqual(['auth/refresh']);
  });
});
