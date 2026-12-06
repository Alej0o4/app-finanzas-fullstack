'use client';

import {
  type ChangeEvent,
  type ComponentProps,
  forwardRef,
  useCallback,
  useLayoutEffect,
  useRef,
  useState,
} from 'react';

import { applyAmountInput, cleanToDisplay } from '@/lib/amountFormat';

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
}

/**
 * Campo de dinero (Fase 41). Muestra el monto con miles es-CO (`15.000.000`, `1.234,50`) mientras
 * se escribe, pero el formulario siempre ve el valor limpio. Al teclear, `.` y `,` son siempre el
 * decimal; al pegar rige la heurística de `interpretPasted`. Tope: 12 enteros y 2 decimales.
 * La validación sigue siendo `validateAmountText` sobre el valor limpio.
 */
const AmountInput = forwardRef<HTMLInputElement, AmountInputProps>(
  ({ value, onChange, currency, ...rest }, forwardedRef) => {
    const [text, setText] = useState(() => cleanToDisplay(value));
    // Último valor limpio que conoce este campo: si `value` cambia desde afuera (abrir editar,
    // resetear el formulario) se resincroniza el texto visible.
    const [knownClean, setKnownClean] = useState(value);
    if (value !== knownClean) {
      setKnownClean(value);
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

    function handleChange(event: ChangeEvent<HTMLInputElement>) {
      const target = event.target;
      const result = applyAmountInput(
        text,
        target.value,
        target.selectionStart ?? target.value.length
      );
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
      onChange(result.clean);
    }

    return (
      <Input
        {...rest}
        ref={setRefs}
        type="text"
        inputMode="decimal"
        autoComplete="off"
        prefixText={currency}
        value={text}
        onChange={handleChange}
      />
    );
  }
);

AmountInput.displayName = 'AmountInput';

export default AmountInput;
