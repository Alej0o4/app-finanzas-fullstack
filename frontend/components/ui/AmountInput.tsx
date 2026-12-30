'use client';

import {
  type ChangeEvent,
  type ClipboardEvent,
  type ComponentProps,
  forwardRef,
  useCallback,
  useLayoutEffect,
  useRef,
  useState,
} from 'react';

import {
  applyAmountInput,
  applyAmountPaste,
  cleanToDisplay,
  NO_DOTS,
  type AmountInputResult,
  type DotMemory,
} from '@/lib/amountFormat';

import Input from './Input';

type InputProps = ComponentProps<typeof Input>;

interface AmountInputProps extends Omit<
  InputProps,
  'value' | 'onChange' | 'type' | 'prefixText' | 'min' | 'max' | 'step'
> {
  /** Valor LIMPIO: dígitos y `.` como único decimal (`"15000000"`, `"1234.50"`, `""`). */
  value: string;
  /** Recibe el valor limpio (nunca `"12."`). */
  onChange: (clean: string) => void;
  /** Código de moneda que se muestra como prefijo dentro del campo. */
  currency?: string;
  /** Tope de decimales (por defecto 2; la tasa de cambio usa 6). */
  maxDecimals?: number;
}

/**
 * Campo de dinero (Fase 41). Muestra el monto con miles es-CO (`15.000.000`, `1.234,50`) mientras
 * se escribe, pero el formulario siempre ve el valor limpio. Al teclear, `,` es siempre el decimal y
 * `.` también, hasta el tercer dígito: ahí pasa a miles (Fase 55, `1.500` es mil quinientos). Al
 * pegar rige la heurística de `interpretPasted`. Tope: 12 enteros y 2 decimales.
 * La validación sigue siendo `validateAmountText` sobre el valor limpio.
 */
const AmountInput = forwardRef<HTMLInputElement, AmountInputProps>((props, forwardedRef) => {
  const { value, onChange, currency, maxDecimals, ...rest } = props;
  // Si `currency` se pasó (aunque sea `undefined` porque la cuenta aún no cargó) se reserva el
  // espacio del prefijo para que el texto no salte; sin la prop no hay padding extra.
  const prefixText = currency ?? ('currency' in props ? '' : undefined);
  const [text, setText] = useState(() => cleanToDisplay(value));
  // Último valor limpio que conoce este campo: si `value` cambia desde afuera (abrir editar,
  // resetear el formulario) se resincroniza el texto visible.
  const [knownClean, setKnownClean] = useState(value);
  const [dots, setDots] = useState<DotMemory>(NO_DOTS);
  if (value !== knownClean) {
    setKnownClean(value);
    setDots(NO_DOTS);
    setText(cleanToDisplay(value));
  }

  const inputRef = useRef<HTMLInputElement | null>(null);
  const pendingCaret = useRef<number | null>(null);

  const setRefs = useCallback(
    (node: HTMLInputElement | null) => {
      inputRef.current = node;
      if (typeof forwardedRef === 'function') forwardedRef(node);
      else if (forwardedRef) forwardedRef.current = node;
    },
    [forwardedRef]
  );

  useLayoutEffect(() => {
    if (pendingCaret.current !== null && inputRef.current) {
      inputRef.current.setSelectionRange(pendingCaret.current, pendingCaret.current);
      pendingCaret.current = null;
    }
  }, [text]);

  function commit(result: AmountInputResult & { dots?: DotMemory }, target: HTMLInputElement) {
    if (result.display === text) {
      // Texto sin cambios (p. ej. una letra rechazada): React no re-renderiza, así que se
      // restauran a mano el valor visible y el cursor.
      target.value = result.display;
      target.setSelectionRange(result.caret, result.caret);
    } else {
      pendingCaret.current = result.caret;
      setText(result.display);
    }
    setKnownClean(result.clean);
    setDots(result.dots ?? NO_DOTS);
    onChange(result.clean);
  }

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const target = event.target;
    const native = event.nativeEvent as InputEvent;
    const typed =
      native.inputType === 'insertText' && native.data?.length === 1 ? native.data : undefined;
    commit(
      applyAmountInput(text, target.value, target.selectionStart ?? target.value.length, {
        maxDecimals,
        typed,
        dots,
      }),
      target
    );
  }

  // El pegado se resuelve aparte porque la diferencia de longitud no lo distingue de un
  // tecleo cuando reemplaza una selección.
  function handlePaste(event: ClipboardEvent<HTMLInputElement>) {
    event.preventDefault();
    const target = event.currentTarget;
    const start = target.selectionStart ?? text.length;
    const end = target.selectionEnd ?? start;
    commit(
      applyAmountPaste(text, start, end, event.clipboardData.getData('text'), maxDecimals),
      target
    );
  }

  return (
    <Input
      {...rest}
      ref={setRefs}
      type="text"
      inputMode="decimal"
      autoComplete="off"
      prefixText={prefixText}
      value={text}
      onChange={handleChange}
      onPaste={handlePaste}
    />
  );
});

AmountInput.displayName = 'AmountInput';

export default AmountInput;
