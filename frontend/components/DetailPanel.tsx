'use client';

import { X } from 'lucide-react';
import {
  useEffect,
  useId,
  useRef,
  useSyncExternalStore,
  type ReactNode,
  type RefObject,
} from 'react';
import { useDialogCounter } from '@/lib/hooks/useDialogCounter';
import { useDialogFocus } from '@/lib/hooks/useDialogFocus';
import { useEscapeToClose } from '@/lib/hooks/useEscapeToClose';

/** Corte entre drawer y bottom sheet. Coincide con el breakpoint `md` de Tailwind (768 px), que es
 *  el que aplica el layout por CSS; el `matchMedia` de abajo solo decide el foco y el rol. */
const SHEET_QUERY = '(max-width: 767px)';

const subscribeToViewport = (onChange: () => void) => {
  const media = window.matchMedia(SHEET_QUERY);
  media.addEventListener('change', onChange);
  return () => media.removeEventListener('change', onChange);
};
const readIsSheet = () => window.matchMedia(SHEET_QUERY).matches;
// En el servidor no hay viewport: se asume escritorio (el panel solo se pinta abierto, ya en cliente).
const readIsSheetOnServer = () => false;

interface DetailPanelProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  /** Línea secundaria del encabezado (p. ej. el % del período). */
  subtitle?: string;
  /** Color del punto del encabezado (cualquier valor CSS, incluidas `var(--color-*)`). */
  accent?: string;
  /** Las cifras destacadas, bajo el encabezado. */
  stats?: ReactNode;
  /** Pie fijo (p. ej. el enlace «Ver en Transacciones →»). */
  footer?: ReactNode;
  /** Dónde devolver el foco al cerrar si el elemento que abrió el panel ya no existe. */
  fallbackFocusRef?: RefObject<HTMLElement | null>;
  /** Contenido que hace scroll (la lista). */
  children: ReactNode;
}

/**
 * Panel de detalle genérico (Fase 42, D42-3/D42-4): drawer lateral en ≥768 px y bottom sheet debajo.
 * No sabe de Analítica: recibe encabezado, cifras, contenido y `onClose`.
 *
 * - **Drawer** (≥768 px): no modal. Sin velo ni trampa de foco, el resto de la página sigue activo
 *   (`role="complementary"`). Esc y ✕ cierran; el foco va al panel al abrir y vuelve a quien lo
 *   abrió al cerrar.
 * - **Sheet** (<768 px): modal. Velo (tocarlo cierra), `role="dialog"`, foco atrapado y restaurado
 *   con `useDialogFocus`, y registro en `useDialogCounter` (el banner de instalación se esconde).
 *
 * El layout cambia por CSS; solo la modalidad (foco y rol) lee el viewport. Sin arrastre para
 * cerrar (D42-10).
 */
export default function DetailPanel({
  isOpen,
  onClose,
  title,
  subtitle,
  accent,
  stats,
  footer,
  fallbackFocusRef,
  children,
}: DetailPanelProps) {
  const titleId = useId();
  const panelRef = useRef<HTMLDivElement>(null);
  const isSheet = useSyncExternalStore(subscribeToViewport, readIsSheet, readIsSheetOnServer);

  // Sheet: modal completo (foco inicial, trampa de Tab, restauración y Esc) y contador de diálogos.
  useDialogCounter(isOpen && isSheet);
  useDialogFocus({ isOpen: isOpen && isSheet, dialogRef: panelRef, onClose });

  // Drawer: no modal. Esc cierra, el foco entra al abrir y vuelve al cerrar, sin trampa de Tab.
  useEscapeToClose(isOpen && !isSheet, onClose);
  useEffect(() => {
    if (!isOpen || isSheet) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    panelRef.current?.focus({ preventScroll: true });
    return () => {
      // Se lee el ref al cerrar a propósito: el fallback es el contenedor del gráfico, que puede
      // haberse remontado mientras el panel estaba abierto.
      // eslint-disable-next-line react-hooks/exhaustive-deps
      const fallback = fallbackFocusRef?.current;
      const target = opener && opener !== document.body && opener.isConnected ? opener : fallback;
      target?.focus({ preventScroll: true });
    };
  }, [isOpen, isSheet, fallbackFocusRef]);

  if (!isOpen) return null;

  return (
    <>
      {/* Velo solo del sheet: en ≥768 px no existe y la página sigue activa. */}
      <div
        aria-hidden="true"
        onClick={onClose}
        className="bg-background/80 animate-fade-in fixed inset-0 z-40 backdrop-blur-sm md:hidden"
      />
      <div
        ref={panelRef}
        role={isSheet ? 'dialog' : 'complementary'}
        aria-modal={isSheet ? true : undefined}
        aria-label={isSheet ? undefined : title}
        aria-labelledby={isSheet ? titleId : undefined}
        tabIndex={-1}
        className="bg-surface border-border/70 shadow-background/40 animate-slide-in-bottom md:animate-fade-in fixed inset-x-0 bottom-0 z-50 flex max-h-[85vh] flex-col overflow-hidden rounded-t-3xl border-t shadow-2xl outline-none md:inset-x-auto md:top-0 md:right-0 md:z-40 md:max-h-none md:w-[24rem] md:rounded-t-none md:rounded-l-3xl md:border-t-0 md:border-l"
      >
        <div className="flex items-start gap-3 px-5 pt-5 pb-3">
          {accent && (
            <span
              className="mt-1.5 h-3 w-3 shrink-0 rounded-full"
              style={{ backgroundColor: accent }}
              aria-hidden="true"
            />
          )}
          <div className="min-w-0 flex-1">
            <h2 id={titleId} className="text-text truncate text-lg font-semibold">
              {title}
            </h2>
            {subtitle && <p className="text-text-muted text-xs">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-text-muted hover:text-text hover:bg-surface-elevated cursor-pointer rounded-lg p-1.5 transition-colors active:scale-95"
            aria-label="Cerrar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        {stats && <div className="px-5 pb-3">{stats}</div>}
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-5">{children}</div>
        {footer && <div className="border-border/60 border-t px-5 py-4">{footer}</div>}
      </div>
    </>
  );
}
