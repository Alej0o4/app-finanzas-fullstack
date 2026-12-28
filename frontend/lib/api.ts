import axios from 'axios';
import { haySesionActiva, isAuthRoute, leerCookie } from './authSession';
import { forgetDevice } from './deviceMemory';

export const api = axios.create({
  baseURL: `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/v1`,
  withCredentials: true, // 🆕 Fase 26 — manda/recibe los cookies httpOnly de sesión
});

// Fase 50 (D50-1): su presencia indica que el access token sigue vigente. Solo se mira si
// está, nunca su valor contra el reloj: con el teléfono adelantado se renovaría siempre.
const COOKIE_VENCIMIENTO = 'access_expires_at';

// Si tras renovar la cookie no aparece (backend anterior a ella, o el navegador no la
// guarda), no se vuelve a renovar antes de pedir: queda el camino del 401.
let sinCookieDeVencimiento = false;

let renovacion: Promise<void> | null = null;

const ESPERA_MAXIMA_DEL_TURNO_MS = 10_000;

const es401 = (error: unknown) => axios.isAxiosError(error) && error.response?.status === 401;

// 🆕 Fase 26 (Hallazgo 3): usa `api`, no `axios` crudo — si no, withCredentials no aplica y
// el cookie refresh_token nunca viaja acá.
async function pedirRenovacion(): Promise<void> {
  await api.post('auth/refresh');
  if (!leerCookie(COOKIE_VENCIMIENTO)) sinCookieDeVencimiento = true;
}

// Fase 50 (D50-4): las pestañas se turnan. Si al obtener el turno el vencimiento es otro,
// otra pestaña ya renovó; repetirlo rotaría el refresh token sin necesidad.
async function renovarConTurno(): Promise<void> {
  if (typeof navigator === 'undefined' || !navigator.locks) return pedirRenovacion();

  const antes = leerCookie(COOKIE_VENCIMIENTO);
  // La señal solo corta la ESPERA del turno, nunca una renovación en curso: si otra pestaña se
  // quedó colgada, la petición sigue por el camino del 401.
  const espera = new AbortController();
  const limite = setTimeout(() => espera.abort(), ESPERA_MAXIMA_DEL_TURNO_MS);
  await navigator.locks.request('oikos-auth-refresh', { signal: espera.signal }, async () => {
    clearTimeout(limite);
    const ahora = leerCookie(COOKIE_VENCIMIENTO);
    if (ahora && ahora !== antes) return;
    await pedirRenovacion();
  });
}

/** Una sola renovación a la vez: quien llegue mientras corre espera la misma promesa. */
function renovarSesion(): Promise<void> {
  renovacion ??= renovarConTurno()
    .catch((error) => {
      // Solo un 401 significa que no hay sesión: sin red o con un 5xx no se expulsa a nadie.
      // 🆕 Fase 31 F4 (Q5, QA-021): en una pantalla de auth tampoco se redirige — una cookie
      // csrf_token huérfana recargaría /login en bucle.
      if (es401(error) && typeof window !== 'undefined' && !isAuthRoute(window.location.pathname)) {
        forgetDevice();
        window.location.href = '/login';
      }
      throw error;
    })
    .finally(() => {
      renovacion = null;
    });
  return renovacion;
}

api.interceptors.request.use(async (config) => {
  // Fase 50 (D50-2): con sesión y sin access token se renueva antes de pedir. Las rutas
  // `auth/*` no esperan (entre ellas, la propia renovación).
  if (
    !sinCookieDeVencimiento &&
    !config.url?.startsWith('auth/') &&
    haySesionActiva() &&
    !leerCookie(COOKIE_VENCIMIENTO)
  ) {
    try {
      await renovarSesion();
    } catch (error) {
      // Sin red o con 5xx la petición sigue su curso (D50-3).
      if (es401(error)) throw error;
    }
  }

  // 🆕 Fase 26: el JWT viaja solo en su cookie; aquí solo va X-CSRF-Token en mutaciones. Se
  // lee DESPUÉS de renovar, porque la renovación rota esa cookie.
  const metodo = (config.method || 'get').toUpperCase();
  if (metodo !== 'GET' && metodo !== 'HEAD') {
    const csrfToken = leerCookie('csrf_token');
    if (csrfToken) config.headers['X-CSRF-Token'] = csrfToken;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // La propia llamada de refresh pasa por este mismo interceptor (usa `api`). Si su 401
    // entrara al bloque de abajo, esperaría la renovación en curso, que es ella misma:
    // deadlock y UI colgada en vez de ir a /login.
    if (originalRequest.url === 'auth/refresh') {
      return Promise.reject(error);
    }

    // Red de seguridad: un 401 pese a la renovación previa.
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      await renovarSesion();
      return api(originalRequest);
    }

    return Promise.reject(error);
  }
);
