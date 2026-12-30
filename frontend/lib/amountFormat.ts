// Fase 41: lógica pura de `AmountInput` (formateo es-CO mientras se escribe). Sin DOM ni React,
// para poder probarla en unitario — es el riesgo principal de la fase (ambigüedad `1.500`,
// posición del cursor). El componente es una capa fina sobre estas funciones.
//
// Vocabulario: "limpio" = el valor que ve el formulario (`"15000000"`, `"1234.50"`, `""`:
// solo dígitos y `.` como único decimal). "visible" = lo que muestra el campo (`"15.000.000"`,
// `"1.234,50"`: `.` de miles y `,` decimal).

/** Mismos límites que `Numeric(14,2)` y `validateAmountText`. */
export const MAX_INTEGER_DIGITS = 12;
export const MAX_DECIMAL_PLACES = 2;

const DECIMAL = ',';

function groupThousands(digits: string): string {
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}

/** Resultado de procesar el texto del campo. */
export interface AmountInputResult {
  /** Texto a mostrar. */
  display: string;
  /** Valor limpio para el formulario. */
  clean: string;
  /** Posición del cursor dentro de `display`. */
  caret: number;
}

/**
 * Qué puntos tecleó el usuario (D55-5). El campo muestra `1,5` tanto para `1.5` como para `1,5`, pero
 * solo el punto puede acabar siendo de miles.
 */
export interface DotMemory {
  /** El decimal visible salió de un punto. */
  decimal: boolean;
  /** Un punto anterior ya resultó ser de miles. */
  thousands: boolean;
}

export const NO_DOTS: DotMemory = { decimal: false, thousands: false };

/** Valor limpio → texto visible. `"1234.5"` → `"1.234,5"`. Vacío → vacío. */
export function cleanToDisplay(clean: string): string {
  if (!clean) return '';
  const [integer = '', decimal] = clean.split('.');
  const grouped = groupThousands(integer.replace(/^0+(?=\d)/, ''));
  return decimal === undefined ? grouped : `${grouped}${DECIMAL}${decimal}`;
}

/** Texto visible → valor limpio. `"1.234,50"` → `"1234.50"`; un decimal sin dígitos (`"12,"`)
 *  se descarta (`"12"`), así el formulario nunca recibe `"12."`. */
export function displayToClean(display: string): string {
  const [integer = '', decimal = ''] = display.replace(/\./g, '').split(DECIMAL);
  if (!integer && !decimal) return '';
  return decimal ? `${integer || '0'}.${decimal}` : integer;
}

/**
 * Interpreta un texto PEGADO (D41-4) y lo devuelve con `,` como único decimal y sin miles.
 * - Con ambos separadores, el último es el decimal.
 * - Un solo tipo repetido: miles.
 * - Un solo tipo, una vez, seguido de exactamente 3 dígitos y con 1–3 enteros distintos de
 *   `0` (`1.500`, `1,500`): miles. En cualquier otro caso (`0.500`, `1.5`, `1234.567`): decimal.
 * - Los separadores sueltos del principio y del final se ignoran (D55-4): `$50.000,00.` cierra una
 *   frase. Uno pegado a la primera cifra es decimal si es el único (`$.50`) y no sigue a una letra
 *   (`Rs.500`).
 */
export function interpretPasted(pasted: string): string {
  const [, before = '', number = ''] = /^(\D*)(\d(?:[\s\S]*\d)?)/.exec(pasted) ?? [];
  const body = number.replace(/[^\d.,]/g, '');
  const startsWithDecimal = !/[.,]/.test(body) && /(^|[^\p{L}.,])[.,]$/u.test(before);
  const text = startsWithDecimal ? `${DECIMAL}${body}` : body;
  const lastDot = text.lastIndexOf('.');
  const lastComma = text.lastIndexOf(',');
  let integer: string;
  let decimal = '';

  if (lastDot >= 0 && lastComma >= 0) {
    const last = Math.max(lastDot, lastComma);
    integer = text.slice(0, last).replace(/[.,]/g, '');
    decimal = text.slice(last + 1);
    return `${integer}${DECIMAL}${decimal}`;
  }

  const separator = lastDot >= 0 ? '.' : lastComma >= 0 ? ',' : '';
  if (!separator) return text;

  const parts = text.split(separator);
  if (parts.length > 2) return parts.join('');

  const [left = '', right = ''] = parts;
  const looksLikeThousands = right.length === 3 && /^[1-9]\d{0,2}$/.test(left);
  if (looksLikeThousands) return `${left}${right}`;
  return `${left}${DECIMAL}${right}`;
}

/** Quita los ceros a la izquierda de la parte entera, dejando al menos un dígito. */
function stripLeadingZeros(digits: string): string {
  return digits.replace(/^0+(?=\d)/, '');
}

/**
 * Normaliza un texto ya "plano" (todo `.` es de miles y se descarta; `,` es el decimal) y calcula
 * dónde queda el cursor. `caret` es la posición en `text` antes de normalizar.
 */
function normalize(
  text: string,
  caret: number,
  maxDecimals: number = MAX_DECIMAL_PLACES
): AmountInputResult {
  // Caracteres que sobreviven, con su posición original, para mapear el cursor.
  const kept: { char: string; index: number }[] = [];
  let hasSeparator = false;
  let integerCount = 0;
  let decimalCount = 0;

  for (let index = 0; index < text.length; index += 1) {
    const char = text[index]!;
    if (char === DECIMAL) {
      if (hasSeparator) continue; // el segundo separador se ignora (D41-3)
      hasSeparator = true;
      kept.push({ char, index });
    } else if (char >= '0' && char <= '9') {
      if (hasSeparator) {
        if (decimalCount >= maxDecimals) continue;
        decimalCount += 1;
      } else {
        if (integerCount >= MAX_INTEGER_DIGITS) continue;
        integerCount += 1;
      }
      kept.push({ char, index });
    }
  }

  // Ceros a la izquierda: `007` → `7` (pero `0,5` y `0` se conservan).
  const separatorAt = kept.findIndex((k) => k.char === DECIMAL);
  const integerEnd = separatorAt === -1 ? kept.length : separatorAt;
  let zeros = 0;
  while (zeros < integerEnd - 1 && kept[zeros]!.char === '0') zeros += 1;
  kept.splice(0, zeros);

  const significantBeforeCaret = kept.filter((k) => k.index < caret).length;
  const hasSeparatorNow = kept.some((k) => k.char === DECIMAL);
  const integerDigits = kept
    .filter((k) => k.char !== DECIMAL)
    .map((k) => k.char)
    .join('');
  // Con la coma recién tecleada y sin entero (`,5`) se muestra `0,5`.
  const separatorIsFirst = kept[0]?.char === DECIMAL;

  const rawKept = kept.map((k) => k.char).join('');
  const [intRaw = '', decRaw = ''] = rawKept.split(DECIMAL);
  const intDisplay = groupThousands(stripLeadingZeros(intRaw));
  let display = hasSeparatorNow ? `${intDisplay || '0'}${DECIMAL}${decRaw}` : intDisplay;
  if (!integerDigits && !hasSeparatorNow) display = '';

  // Cursor: tras el mismo número de caracteres significativos que tenía a su izquierda. Si se
  // antepuso un `0` por la coma inicial, se cuenta ese dígito.
  let remaining = significantBeforeCaret + (separatorIsFirst && significantBeforeCaret > 0 ? 1 : 0);
  let position = 0;
  if (remaining > 0) {
    for (position = 0; position < display.length && remaining > 0; position += 1) {
      if (display[position] !== '.') remaining -= 1;
    }
  }

  // Solo la coma (`,`): se ve `0,` pero todavía no hay monto — el valor limpio queda vacío.
  const clean = separatorIsFirst && !decRaw ? '' : displayToClean(display);
  return { display, clean, caret: position };
}

export interface AmountInputOptions {
  /** Tope de decimales (por defecto 2). */
  maxDecimals?: number;
  /** Carácter tecleado (`InputEvent.data` con `inputType === 'insertText'`). Permite distinguir
   *  un tecleo sobre una selección de un pegado, que la diferencia de longitud no distingue. */
  typed?: string;
  /** Memoria del punto que devolvió el cambio anterior. */
  dots?: DotMemory;
}

/**
 * Si el dígito recién tecleado al final (`text[caret - 1]`) es el tercero tras un punto decimal, el punto era
 * de miles (D55-2): devuelve el texto sin él. `text` ya viene sin los puntos de miles del campo.
 */
function joinThousands(
  text: string,
  caret: number,
  maxDecimals: number,
  dots: DotMemory
): string | null {
  const separatorAt = text.indexOf(DECIMAL);
  if (caret !== text.length) return null; // corregir un decimal en medio no es escribir miles
  if (!dots.decimal || separatorAt === -1 || caret - 1 <= separatorAt) return null;
  if (!/\d/.test(text[caret - 1] ?? '')) return null;
  const integer = text.slice(0, separatorAt);
  const decimals = text.slice(separatorAt + 1);
  if (!/^[1-9]\d*$/.test(integer) || !/^\d{3}$/.test(decimals)) return null;
  // Con más de dos decimales permitidos (la tasa), `4000.125` es un valor válido (D55-6)...
  const couldBeDecimal = maxDecimals > MAX_DECIMAL_PLACES && integer.length > 3;
  // ...salvo que un punto anterior ya fuera de miles: `1.500.000` (D55-7).
  if (couldBeDecimal && !dots.thousands) return null;
  if (integer.length + 3 > MAX_INTEGER_DIGITS) return null; // D55-10
  return integer + decimals;
}

/**
 * Procesa un cambio del campo. `previous` es el texto visible antes del cambio, `next` el texto
 * que dejó el navegador y `caret` el cursor tras el cambio.
 *
 * - Un `.` **tecleado** es el decimal, también sobre una selección: los `.` que ya estaban son los
 *   miles que puso el campo y se descartan. Si se pasa `options.typed`, se usa eso; si no, se
 *   infiere de la diferencia de longitud.
 * - Al teclear el tercer dígito tras ese `.`, pasa a miles (Fase 55): `1.50` es 1,5 y `1.500`, mil
 *   quinientos. Con `,` no pasa. Para saber cuál fue, se devuelve `dots` y se vuelve a pasar en
 *   `options.dots` en el cambio siguiente.
 * - Varios caracteres de golpe sin `typed` (autocompletado, arrastrar y soltar) pasan por
 *   `interpretPasted` (D41-4). El pegado normal va por `applyAmountPaste`.
 * - Retroceso sobre un `.` de miles borra también el dígito anterior, para no quedar atascado.
 */
export function applyAmountInput(
  previous: string,
  next: string,
  caret: number,
  options: AmountInputOptions = {}
): AmountInputResult & { dots: DotMemory } {
  const { maxDecimals = MAX_DECIMAL_PLACES, typed, dots = NO_DOTS } = options;
  /** Cada punto se recuerda solo mientras siga visible: el decimal como coma y el de miles como punto. */
  const remember = (result: AmountInputResult, memory: DotMemory = dots) => ({
    ...result,
    dots: {
      decimal: memory.decimal && result.display.includes(DECIMAL),
      thousands: memory.thousands && result.display.includes('.'),
    },
  });
  const delta = next.length - previous.length;
  const isTyped = typed !== undefined && typed.length === 1;

  if (!isTyped && delta > 1) {
    const start = Math.max(0, caret - delta);
    const chunk = interpretPasted(next.slice(start, caret));
    const prefix = next.slice(0, start).replace(/\./g, '');
    const suffix = next.slice(caret).replace(/\./g, '');
    const merged = `${prefix}${chunk}${suffix}`;
    return remember(normalize(merged, prefix.length + chunk.length, maxDecimals), NO_DOTS);
  }

  const dotTyped = isTyped ? typed === '.' : delta === 1 && next[caret - 1] === '.';
  if (dotTyped && next[caret - 1] === '.') {
    // `.` tecleado = decimal.
    const text = `${next.slice(0, caret - 1)}${DECIMAL}${next.slice(caret)}`.replace(/\./g, '');
    // Los `.` anteriores al cursor desaparecen: ajustar el cursor a lo que queda a su izquierda.
    const leftDots = (next.slice(0, caret - 1).match(/\./g) ?? []).length;
    // Un segundo separador se ignora: manda el que ya estaba.
    const isTheDecimal = text.indexOf(DECIMAL) === caret - leftDots - 1;
    return remember(normalize(text, caret - leftDots, maxDecimals), {
      ...dots,
      decimal: isTheDecimal || dots.decimal,
    });
  }

  if (
    delta === -1 &&
    previous[caret] === '.' &&
    previous.slice(0, caret) + previous.slice(caret + 1) === next
  ) {
    // Se borró un separador de miles: se borra además el dígito anterior.
    const text = next.slice(0, Math.max(0, caret - 1)) + next.slice(caret);
    const leftDots = (next.slice(0, Math.max(0, caret - 1)).match(/\./g) ?? []).length;
    return remember(
      normalize(text.replace(/\./g, ''), Math.max(0, caret - 1) - leftDots, maxDecimals)
    );
  }

  const leftDots = (next.slice(0, caret).match(/\./g) ?? []).length;
  const text = next.replace(/\./g, '');
  const at = caret - leftDots;
  let memory = dots;
  if (isTyped || delta === 1) {
    const joined = joinThousands(text, at, maxDecimals, dots);
    // El cursor va tras el dígito tecleado, que perdió la coma que tenía a su izquierda.
    if (joined)
      return remember(normalize(joined, at - 1, maxDecimals), { decimal: false, thousands: true });
    // Una coma tecleada donde no había decimal (o en su lugar) no es un punto.
    if (next[caret - 1] === DECIMAL && text.indexOf(DECIMAL) === at - 1) {
      memory = { ...dots, decimal: false };
    }
  }
  return remember(normalize(text, at, maxDecimals), memory);
}

/**
 * Pegado (D41-4) sobre la selección `[selStart, selEnd)` del texto visible `previous`. El trozo
 * pegado se interpreta con `interpretPasted`; lo que había fuera de la selección se conserva.
 */
export function applyAmountPaste(
  previous: string,
  selStart: number,
  selEnd: number,
  pasted: string,
  maxDecimals: number = MAX_DECIMAL_PLACES
): AmountInputResult {
  const left = previous.slice(0, selStart).replace(/\./g, '');
  const right = previous.slice(selEnd).replace(/\./g, '');
  const chunk = interpretPasted(pasted);
  return normalize(`${left}${chunk}${right}`, left.length + chunk.length, maxDecimals);
}
