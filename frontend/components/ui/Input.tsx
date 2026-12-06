'use client';

import { type InputHTMLAttributes, forwardRef, useId } from 'react';

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  /** Texto fijo dentro del campo (`''` solo reserva el espacio), a la izquierda (p. ej. el código de moneda de `AmountInput`). */
  prefixText?: string;
}

const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ label, error, id, className = '', prefixText, ...rest }, ref) => {
    const generatedId = useId();
    const inputId = id ?? generatedId;
    return (
      <div className="flex min-w-0 flex-col gap-1.5">
        {label && (
          <label htmlFor={inputId} className="text-text-soft text-sm font-medium">
            {label}
          </label>
        )}
        <div className="relative">
          {prefixText && (
            <span
              aria-hidden="true"
              className="text-text-muted pointer-events-none absolute inset-y-0 left-4 flex items-center text-sm"
            >
              {prefixText}
            </span>
          )}
          <input
            ref={ref}
            id={inputId}
            className={`bg-surface text-text placeholder-text-muted/60 focus-visible:ring-primary/50 w-full min-w-0 rounded-xl border px-4 py-2.5 text-sm transition-colors duration-200 focus-visible:ring-2 focus-visible:outline-none ${
              prefixText !== undefined ? 'pl-14' : ''
            } ${
              error
                ? 'border-danger/50 focus-visible:ring-danger/50'
                : 'border-border focus:border-primary/50'
            } ${className}`}
            {...rest}
          />
        </div>
        {error && <span className="text-danger text-xs">{error}</span>}
      </div>
    );
  }
);

Input.displayName = 'Input';

export default Input;
