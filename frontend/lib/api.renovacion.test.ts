import { AxiosError, type InternalAxiosRequestConfig } from 'axios';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// Fase 50 (D50-2 a D50-4): renovación antes de pedir. Cada `abrirPestana()` es una copia
// nueva del módulo (su propio estado en memoria) sobre el mismo tarro de cookies.

interface Peticion {
  url: string;
  csrf: string | undefined;
}

let jar: Map<string, string>;
let location: { pathname: string; href: string };
let peticiones: Peticion[];
// Qué hace el servidor con auth/refresh: un status HTTP o 'sin-red'.
let renovacion: number | 'sin-red';
// false = backend anterior a la cookie de vencimiento (o el navegador no la guarda).
let guardaVencimiento: boolean;
let renovaciones: number;
let accessVigente: boolean;

function fallo(config: InternalAxiosRequestConfig, status: number) {
  const response = { status, statusText: '', headers: {}, config, data: {} };
  return new AxiosError('error', AxiosError.ERR_BAD_RESPONSE, config, null, response);
}

async function adapter(config: InternalAxiosRequestConfig) {
  peticiones.push({ url: config.url!, csrf: config.headers['X-CSRF-Token'] as string });
  await new Promise((resolve) => setTimeout(resolve, 0));
  const ok = { status: 200, statusText: '', headers: {}, config, data: {} };
  if (config.url === 'auth/refresh') {
    if (renovacion === 'sin-red') {
      throw new AxiosError('Network Error', AxiosError.ERR_NETWORK, config);
    }
    if (renovacion !== 200) throw fallo(config, renovacion);
    renovaciones += 1;
    accessVigente = true;
    jar.set('csrf_token', `csrf-${renovaciones}`);
    if (guardaVencimiento) jar.set('access_expires_at', `${1000 + renovaciones}`);
    return ok;
  }
  if (!accessVigente && !config.url!.startsWith('auth/')) throw fallo(config, 401);
  return ok;
}

async function abrirPestana() {
  vi.resetModules();
  const { api } = await import('./api');
  api.defaults.adapter = adapter;
  return api;
}

/** Web Locks mínimo: exclusión en orden de llegada, como la del navegador. */
function crearLocks() {
  let cola: Promise<unknown> = Promise.resolve();
  return {
    request: (
      _nombre: string,
      { signal }: { signal: AbortSignal },
      tarea: () => Promise<unknown>
    ) => {
      const turno = cola.then(() => (signal.aborted ? undefined : tarea()));
      cola = turno.catch(() => {});
      return Promise.race([
        turno,
        new Promise((_, reject) =>
          signal.addEventListener('abort', () => reject(new DOMException('', 'AbortError')))
        ),
      ]);
    },
  };
}

const urls = () => peticiones.map((p) => p.url);
const refrescos = () => urls().filter((url) => url === 'auth/refresh').length;

beforeEach(() => {
  jar = new Map([['csrf_token', 'csrf-viejo']]);
  location = { pathname: '/', href: '/' };
  peticiones = [];
  renovacion = 200;
  guardaVencimiento = true;
  renovaciones = 0;
  accessVigente = false;
  vi.stubGlobal('window', { location });
  vi.stubGlobal('navigator', {});
  vi.stubGlobal('document', {
    get cookie() {
      return [...jar].map(([nombre, valor]) => `${nombre}=${valor}`).join('; ');
    },
  });
});

afterEach(() => vi.unstubAllGlobals());

describe('renovación antes de pedir', () => {
  it('sin cookie de vencimiento renueva una vez y ninguna petición da 401', async () => {
    const api = await abrirPestana();

    await Promise.all([api.get('a/'), api.get('b/'), api.get('c/')]);

    expect(urls()).toEqual(['auth/refresh', 'a/', 'b/', 'c/']);
  });

  it('manda el X-CSRF-Token que dejó la renovación', async () => {
    const api = await abrirPestana();

    await api.post('a/');

    expect(peticiones.at(-1)).toEqual({ url: 'a/', csrf: 'csrf-1' });
  });

  it('con la cookie presente no renueva, aunque su hora ya haya pasado', async () => {
    jar.set('access_expires_at', '1');
    accessVigente = true;
    const api = await abrirPestana();

    await api.get('a/');

    expect(urls()).toEqual(['a/']);
  });

  it('sin sesión no renueva', async () => {
    jar.clear();
    accessVigente = true;
    const api = await abrirPestana();

    await api.get('a/');

    expect(urls()).toEqual(['a/']);
  });

  it('las rutas auth/* no esperan la renovación', async () => {
    const api = await abrirPestana();

    await api.post('auth/logout');

    expect(urls()).toEqual(['auth/logout']);
  });

  it('renueva una sola vez por carga si la cookie sigue ausente después', async () => {
    guardaVencimiento = false;
    const api = await abrirPestana();

    await api.get('a/');
    await api.get('b/');
    await api.get('c/');

    expect(urls()).toEqual(['auth/refresh', 'a/', 'b/', 'c/']);
  });

  it('sin la cookie, el camino del 401 sigue renovando', async () => {
    guardaVencimiento = false;
    const api = await abrirPestana();
    await api.get('a/');
    accessVigente = false;

    await expect(api.get('b/')).resolves.toMatchObject({ status: 200 });

    expect(urls()).toEqual(['auth/refresh', 'a/', 'b/', 'auth/refresh', 'b/']);
  });
});

describe('renovación fallida', () => {
  it('con 401 redirige a /login y no envía la petición', async () => {
    renovacion = 401;
    const api = await abrirPestana();

    await expect(api.get('a/')).rejects.toMatchObject({ response: { status: 401 } });

    expect(urls()).toEqual(['auth/refresh']);
    expect(location.href).toBe('/login');
  });

  it('con 401 en una pantalla de auth no redirige', async () => {
    renovacion = 401;
    location.pathname = location.href = '/login';
    const api = await abrirPestana();

    await expect(api.get('users/me')).rejects.toThrow();

    expect(location.href).toBe('/login');
  });

  it.each(['sin-red', 503] as const)(
    'previa con %s: la petición sigue su curso y no redirige',
    async (resultado) => {
      renovacion = resultado;
      accessVigente = true;
      const api = await abrirPestana();

      await expect(api.get('a/')).resolves.toMatchObject({ status: 200 });

      expect(urls()).toEqual(['auth/refresh', 'a/']);
      expect(location.href).toBe('/');
    }
  );

  it.each(['sin-red', 503] as const)(
    'tras un 401, con %s rechaza sin redirigir ni entrar en bucle',
    async (resultado) => {
      renovacion = resultado;
      jar.set('access_expires_at', '1000');
      const api = await abrirPestana();

      await expect(api.get('a/')).rejects.toThrow();

      expect(urls()).toEqual(['a/', 'auth/refresh']);
      expect(location.href).toBe('/');
    }
  );

  it('un fallo de red no impide volver a intentarlo después', async () => {
    renovacion = 'sin-red';
    accessVigente = true;
    const api = await abrirPestana();
    await api.get('a/');
    renovacion = 200;

    await api.get('b/');

    expect(refrescos()).toBe(2);
  });
});

describe('dos pestañas', () => {
  async function cargarLasDos() {
    const una = await abrirPestana();
    const otra = await abrirPestana();
    return Promise.all([una.get('a/'), otra.get('b/')]);
  }

  it('con navigator.locks solo una renueva', async () => {
    vi.stubGlobal('navigator', { locks: crearLocks() });

    await cargarLasDos();

    expect(refrescos()).toBe(1);
    expect(urls().sort()).toEqual(['a/', 'auth/refresh', 'b/']);
  });

  it('con navigator.locks y un 401 en las dos, solo una renueva', async () => {
    vi.stubGlobal('navigator', { locks: crearLocks() });
    jar.set('access_expires_at', '1000');

    await cargarLasDos();

    expect(refrescos()).toBe(1);
  });

  it('con navigator.locks, si la primera falla por red la segunda lo intenta', async () => {
    vi.stubGlobal('navigator', { locks: crearLocks() });
    renovacion = 'sin-red';
    accessVigente = true;

    await cargarLasDos();

    expect(refrescos()).toBe(2);
  });

  it('si otra pestaña retiene el turno, la petición sale igual y no se redirige', async () => {
    vi.useFakeTimers();
    try {
      const locks = crearLocks();
      void locks.request(
        'x',
        { signal: new AbortController().signal },
        () => new Promise(() => {})
      );
      vi.stubGlobal('navigator', { locks });
      accessVigente = true;

      const respuesta = (await abrirPestana()).get('a/');
      await vi.advanceTimersByTimeAsync(10_100);

      await expect(respuesta).resolves.toBeDefined();
      expect(urls()).toEqual(['a/']);
      expect(location.href).toBe('/');
    } finally {
      vi.useRealTimers();
    }
  });

  it('sin navigator.locks cada una renueva por su cuenta', async () => {
    await cargarLasDos();

    expect(refrescos()).toBe(2);
  });
});
