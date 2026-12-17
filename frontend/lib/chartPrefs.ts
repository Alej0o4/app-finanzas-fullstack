/**
 * Fase 43 (D43-1…D43-6): preferencias de los gráficos de Analítica (dona y flujo de caja)
 * recordadas por dispositivo en `localStorage`.
 *
 * La URL sigue siendo la fuente de verdad de la vista (Fase 12 §12.1): una URL explícita manda y
 * la preferencia guardada solo rellena los ajustes cuya clave falta. Este módulo es puro (sin
 * React ni acceso directo a `window`): el almacenamiento se inyecta y todo acceso va en
 * `try/catch`, así que sin almacenamiento o con JSON corrupto Analítica se comporta como antes.
 */

export const CHART_PREFS_KEY = 'oikos:analytics-chart-prefs:v1';

/** Valores permitidos por ajuste — la misma whitelist que usan los validadores de la URL. */
export const CHART_PREF_VALUES = {
  type: ['expense', 'income'],
  neto: ['false', 'true'],
  reference: ['expense-total', 'income-total'],
  series: ['both', 'income', 'expense'],
} as const;

export type ChartPrefKey = keyof typeof CHART_PREF_VALUES;

/** Valor por defecto de cada ajuste: el que nunca se escribe en la URL (`useQueryParamState`). */
export const CHART_PREF_DEFAULTS: Record<ChartPrefKey, string> = {
  type: 'expense',
  neto: 'false',
  reference: 'expense-total',
  series: 'both',
};

export type ChartPrefs = Partial<Record<ChartPrefKey, string>>;

type ReadableStorage = Pick<Storage, 'getItem'>;
type WritableStorage = ReadableStorage & Pick<Storage, 'setItem'>;

const PREF_KEYS = Object.keys(CHART_PREF_VALUES) as ChartPrefKey[];

/** Whitelist de un ajuste: devuelve `raw` si es un valor permitido; si no, el default. */
export function normalizeChartPref(key: ChartPrefKey, raw: string): string {
  return (CHART_PREF_VALUES[key] as readonly string[]).includes(raw)
    ? raw
    : CHART_PREF_DEFAULTS[key];
}

/** Conserva por clave solo lo que pasa la whitelist; cualquier otra cosa se descarta. */
export function sanitizeChartPrefs(raw: unknown): ChartPrefs {
  if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) return {};
  const source = raw as Record<string, unknown>;
  const clean: ChartPrefs = {};
  for (const key of PREF_KEYS) {
    const value = source[key];
    if (
      typeof value === 'string' &&
      (CHART_PREF_VALUES[key] as readonly string[]).includes(value)
    ) {
      clean[key] = value;
    }
  }
  return clean;
}

/** `window.localStorage` o `null` si no hay (SSR) o el navegador lo bloquea (puede lanzar). */
export function getBrowserStorage(): WritableStorage | null {
  try {
    return typeof window === 'undefined' ? null : window.localStorage;
  } catch {
    return null;
  }
}

/** Lee la preferencia guardada; sin almacenamiento, JSON corrupto o error → `{}`. */
export function readChartPrefs(storage: ReadableStorage | null): ChartPrefs {
  if (!storage) return {};
  try {
    const text = storage.getItem(CHART_PREFS_KEY);
    return text ? sanitizeChartPrefs(JSON.parse(text)) : {};
  } catch {
    return {};
  }
}

/**
 * Guarda un cambio conservando los demás ajustes (D43-4). Elegir el valor por defecto también se
 * guarda. Una preferencia previa corrupta se reescribe limpia. Nunca lanza.
 */
export function updateChartPrefs(storage: WritableStorage | null, patch: ChartPrefs): ChartPrefs {
  const next = { ...readChartPrefs(storage), ...sanitizeChartPrefs(patch) };
  if (storage) {
    try {
      storage.setItem(CHART_PREFS_KEY, JSON.stringify(next));
    } catch {
      // Sin cuota o bloqueado: la preferencia simplemente no se recuerda.
    }
  }
  return next;
}

/**
 * Qué escribir en la URL al entrar a Analítica (D43-3): los ajustes guardados cuya clave **no
 * está** en la URL y cuyo valor no es el default. Con `detalle` en la URL (link con el panel
 * abierto) no se restaura nada: el link debe verse como se compartió.
 */
export function chartPrefsToApply(
  searchParams: { has(key: string): boolean },
  prefs: ChartPrefs
): Record<string, string> {
  if (searchParams.has('detalle')) return {};
  const updates: Record<string, string> = {};
  for (const key of PREF_KEYS) {
    const value = prefs[key];
    if (value === undefined || searchParams.has(key)) continue;
    if (value !== CHART_PREF_DEFAULTS[key]) updates[key] = value;
  }
  return updates;
}
