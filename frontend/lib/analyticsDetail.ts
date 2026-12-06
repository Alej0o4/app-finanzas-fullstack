/**
 * Fase 42 — lógica pura del panel de detalle de Analítica (`?detalle=`).
 *
 * Todo lo que se puede probar sin React vive acá: parseo/serialización del query param, el recorte
 * del mes a medias al rango visto y la decisión de "detalle obsoleto". Ninguna función suma ni
 * promedia dinero: los totales los entrega el backend (AGENTS.md, "fuente de verdad").
 */

/** Detalle abierto: una categoría de la dona o una barra (día o mes) del flujo de caja. */
export type DetalleTarget =
  | { kind: 'category'; categoryId: number }
  /** `label` es el `date_label` del bucket: `YYYY-MM-DD` (día) o `YYYY-MM` (mes). */
  | { kind: 'bucket'; label: string };

const DAY_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const MONTH_RE = /^(\d{4})-(\d{2})$/;

const isRealDay = (year: number, month: number, day: number): boolean => {
  if (month < 1 || month > 12 || day < 1) return false;
  return day <= new Date(Date.UTC(year, month, 0)).getUTCDate();
};

/** `?detalle=cat:<id>` / `bucket:<YYYY-MM-DD|YYYY-MM>` → destino, o `null` si falta o está mal formado. */
export function parseDetalleParam(raw: string | null | undefined): DetalleTarget | null {
  if (!raw) return null;
  const sep = raw.indexOf(':');
  if (sep < 0) return null;
  const kind = raw.slice(0, sep);
  const value = raw.slice(sep + 1);

  if (kind === 'cat') {
    if (!/^[1-9]\d{0,9}$/.test(value)) return null;
    return { kind: 'category', categoryId: Number(value) };
  }
  if (kind === 'bucket') {
    const day = DAY_RE.exec(value);
    if (day) {
      return isRealDay(Number(day[1]), Number(day[2]), Number(day[3]))
        ? { kind: 'bucket', label: value }
        : null;
    }
    const month = MONTH_RE.exec(value);
    if (month && Number(month[2]) >= 1 && Number(month[2]) <= 12) {
      return { kind: 'bucket', label: value };
    }
  }
  return null;
}

/** Inverso de `parseDetalleParam`. */
export function serializeDetalleParam(target: DetalleTarget): string {
  return target.kind === 'category' ? `cat:${target.categoryId}` : `bucket:${target.label}`;
}

/**
 * Validador de lectura para `useQueryParamState('detalle', '', validateDetalleParam)`: devuelve el
 * valor canónico o `''` (ausente). Un valor mal formado se trata como si no estuviera, sin
 * reescribir la URL (mismo criterio que el resto de los validators de Analítica, Fase 13 §13.6).
 */
export function validateDetalleParam(raw: string): string {
  const parsed = parseDetalleParam(raw);
  return parsed ? serializeDetalleParam(parsed) : '';
}

/**
 * Rango de días `[start, end]` (`YYYY-MM-DD`, inclusivo) que cubre una barra del flujo de caja.
 *
 * Un `date_label` de día es su propio rango. Uno de mes cubre del día 1 al último, recortado al
 * rango visto: en un rango personalizado largo el primer y el último mes están a medias, y el
 * recorte hace que la lista coincida con el total de la barra. Las fechas ISO se comparan bien
 * como strings. Se extrajo de `bucketHref` de `analytics/page.tsx` (Fase 42, D42-9).
 */
export function clipBucketRange(
  dateLabel: string,
  rangeStart: string,
  rangeEnd: string
): { start: string; end: string } {
  const parts = dateLabel.split('-').map(Number);
  if (parts.length !== 2) return { start: dateLabel, end: dateLabel };

  const lastDay = new Date(Date.UTC(parts[0], parts[1], 0)).getUTCDate();
  let start = `${dateLabel}-01`;
  let end = `${dateLabel}-${String(lastDay).padStart(2, '0')}`;
  const visibleStart = rangeStart.slice(0, 10);
  const visibleEnd = rangeEnd.slice(0, 10);
  if (start < visibleStart) start = visibleStart;
  if (end > visibleEnd) end = visibleEnd;
  return { start, end };
}

interface StaleContext {
  /** Ids de la dona ya cargada; `undefined` mientras carga (o si falló). */
  categoryIds: number[] | undefined;
  /** Buckets del flujo ya cargado; `undefined` mientras carga (o si falló). */
  buckets: { date_label: string; income: number | string; expense: number | string }[] | undefined;
}

/**
 * ¿El detalle pedido ya no tiene a qué apuntar? Una categoría que no aparece en la dona cargada o
 * una barra inexistente o sin movimientos se descartan en silencio (D42-8). **Nunca** devuelve
 * `true` mientras los datos no cargaron: un panel válido en una recarga no se cierra por una
 * carrera con el fetch.
 */
export function isDetalleStale(target: DetalleTarget, ctx: StaleContext): boolean {
  if (target.kind === 'category') {
    if (!ctx.categoryIds) return false;
    return !ctx.categoryIds.includes(target.categoryId);
  }
  if (!ctx.buckets) return false;
  const bucket = ctx.buckets.find((b) => b.date_label === target.label);
  // Comparar contra cero no es aritmética de dinero: solo decide si la barra se puede abrir.
  return !bucket || (Number(bucket.income) === 0 && Number(bucket.expense) === 0);
}

/**
 * Cómo cerrar el panel (D42-6): `'back'` solo si la entrada de historial actual la apiló ESTE montaje
 * de la página (el marcador `oikosDetalle` lleva el id de sesión del montaje). El marcador sobrevive
 * a una recarga y a navegar fuera y volver; con otro id, sin marcador o sin `history.state` hay que
 * reemplazar la URL, porque `back()` sacaría al usuario de Analítica.
 */
export function detalleCloseAction(state: unknown, sessionId: string): 'back' | 'replace' {
  if (typeof state !== 'object' || state === null) return 'replace';
  return (state as { oikosDetalle?: unknown }).oikosDetalle === sessionId ? 'back' : 'replace';
}

/**
 * Enlace del pie del panel, «Ver en Transacciones →»: `/transactions` con el rango, la cuenta y,
 * si hay, la categoría ya puestos. `preset=custom` explícito: sin él `/transactions` cae en el
 * preset «Todo el histórico» con un rango activo (mismo motivo que `monthTransactionsHref`).
 */
export function transactionsHref(filters: {
  start: string;
  end: string;
  categoryId?: number;
  accountFilter: string;
}): string {
  const qs = new URLSearchParams({ start: filters.start, end: filters.end, preset: 'custom' });
  if (filters.categoryId !== undefined) qs.set('category', String(filters.categoryId));
  if (filters.accountFilter !== 'all') qs.set('account', filters.accountFilter);
  return `/transactions?${qs.toString()}`;
}
