'use client';

import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { Check, ChevronDown } from 'lucide-react';
import { useEscapeToClose } from '@/lib/hooks/useEscapeToClose';

export interface FilterPillOption {
  value: string;
  label: string;
}

interface FilterPillProps {
  /** Nombre del filtro: rótulo accesible y texto visible cuando no hay nada elegido. */
  label: string;
  icon: ReactNode;
  options: readonly FilterPillOption[];
  /** Con un arreglo la selección es múltiple: el menú queda abierto y `onChange` recibe la opción
   *  tocada (el padre decide si la marca o la desmarca). */
  value: string | readonly string[];
  onChange: (value: string) => void;
  /** Texto de la pastilla con una opción elegida. `undefined` = se muestra `label`. */
  selectedLabel?: string;
  /** Resalta el borde: el filtro está restringiendo la lista. */
  active: boolean;
  /** Reemplaza el texto por controles propios (rango de fechas); el menú se abre con la flecha. */
  children?: ReactNode;
}

const MENU_WIDTH = 240;

/** Pastilla de filtro con menú de opción única o múltiple. Cierra con Escape, clic afuera o al salir con Tab. */
export default function FilterPill({
  label,
  icon,
  options,
  value,
  onChange,
  selectedLabel,
  active,
  children,
}: FilterPillProps) {
  const [open, setOpen] = useState(false);
  const [alignRight, setAlignRight] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuId = useId();

  const closeToTrigger = useCallback(() => {
    setOpen(false);
    triggerRef.current?.focus();
  }, []);
  useEscapeToClose(open, closeToTrigger);

  useEffect(() => {
    if (!open) return;
    const handlePointerDown = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener('pointerdown', handlePointerDown);
    return () => document.removeEventListener('pointerdown', handlePointerDown);
  }, [open]);

  const toggle = () => {
    // El contenido de la página recorta lo que se sale (`overflow-x-hidden`): si el menú no cabe
    // hacia la derecha, se ancla al borde derecho de la pastilla.
    const root = rootRef.current;
    const limit = root?.closest('main')?.getBoundingClientRect().right ?? window.innerWidth;
    if (root) setAlignRight(root.getBoundingClientRect().left + MENU_WIDTH > limit - 16);
    setOpen((prev) => !prev);
  };

  const triggerProps = {
    ref: triggerRef,
    type: 'button' as const,
    onClick: toggle,
    'aria-expanded': open,
    'aria-controls': open ? menuId : undefined,
  };
  const pillClass = `bg-surface text-text flex h-11 items-center gap-2 rounded-full border text-sm font-medium transition-colors ${
    active ? 'border-primary' : 'border-border hover:border-primary/60'
  }`;

  return (
    <div
      ref={rootRef}
      className={`relative min-w-0 ${children ? 'w-full sm:w-auto' : ''}`}
      onBlur={(event) => {
        if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget as Node)) {
          setOpen(false);
        }
      }}
    >
      {children ? (
        <div role="group" aria-label={label} className={`${pillClass} pr-1 pl-4`}>
          <span className="text-text-muted shrink-0" aria-hidden="true">
            {icon}
          </span>
          {children}
          <button
            {...triggerProps}
            aria-label={`Cambiar ${label.toLowerCase()}`}
            className="bg-surface-elevated text-text-soft hover:text-text focus-visible:ring-primary/50 flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-full focus-visible:ring-2 focus-visible:outline-none"
          >
            <ChevronDown size={14} aria-hidden="true" />
          </button>
        </div>
      ) : (
        <button
          {...triggerProps}
          aria-label={selectedLabel ? `${label}: ${selectedLabel}` : label}
          className={`${pillClass} focus-visible:ring-primary/50 max-w-full cursor-pointer px-4 focus-visible:ring-2 focus-visible:outline-none`}
        >
          <span className="text-text-muted shrink-0" aria-hidden="true">
            {icon}
          </span>
          <span className="max-w-40 truncate">{selectedLabel ?? label}</span>
          <ChevronDown size={14} className="text-text-muted shrink-0" aria-hidden="true" />
        </button>
      )}

      {open && (
        <ul
          id={menuId}
          aria-label={label}
          style={{ width: MENU_WIDTH }}
          className={`border-border bg-surface-elevated shadow-background/40 absolute top-full z-20 mt-2 max-h-80 overflow-y-auto rounded-2xl border p-1.5 shadow-xl ${
            alignRight ? 'right-0' : 'left-0'
          }`}
        >
          {options.map((option) => {
            const selected =
              typeof value === 'string' ? option.value === value : value.includes(option.value);
            return (
              <li key={option.value}>
                <button
                  type="button"
                  aria-pressed={selected}
                  onClick={() => {
                    onChange(option.value);
                    if (typeof value === 'string') closeToTrigger();
                  }}
                  className={`hover:bg-surface focus-visible:ring-primary/50 flex min-h-11 w-full cursor-pointer items-center justify-between gap-2 rounded-xl px-3 py-2 text-left text-sm focus-visible:ring-2 focus-visible:outline-none ${
                    selected ? 'text-primary font-medium' : 'text-text'
                  }`}
                >
                  <span className="min-w-0 truncate">{option.label}</span>
                  {selected && <Check size={14} className="shrink-0" aria-hidden="true" />}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
