'use client';

import Link from 'next/link';
import { BellRing } from 'lucide-react';
import { useCdts } from '@/lib/hooks/useCdts';
import { usePendingRecurring } from '@/lib/hooks/useRecurring';

/**
 * Franja "Por revisar" del dashboard (Fase 45, D45-3): recurrentes por confirmar y CDT por vencer
 * o vencidos. Mientras carga, si falla o si no hay nada, no ocupa lugar (el detalle y el reintento
 * viven en /recurring y /cdts). Los conteos son de lo que devuelve el backend.
 */
export default function ReviewStrip() {
  const { data: pending } = usePendingRecurring();
  const { data: cdts } = useCdts();
  const recurring = pending?.length ?? 0;
  const due = cdts?.items.filter((c) => c.status === 'active' && c.alert !== 'ok').length ?? 0;
  if (recurring === 0 && due === 0) return null;

  const linkClass =
    'text-primary hover:text-primary/80 focus-visible:ring-primary/50 rounded-md py-1 font-medium focus-visible:ring-2 focus-visible:outline-none';

  return (
    <section
      aria-label="Por revisar"
      className="bg-surface-elevated flex flex-wrap items-center gap-x-5 gap-y-1 rounded-2xl px-4 py-3 text-sm"
    >
      <span className="text-text flex items-center gap-2 font-semibold">
        <BellRing size={16} className="text-primary shrink-0" aria-hidden="true" />
        Por revisar
      </span>
      {recurring > 0 && (
        <Link href="/recurring" className={linkClass}>
          {recurring} {recurring === 1 ? 'recurrente' : 'recurrentes'} por confirmar
        </Link>
      )}
      {due > 0 && (
        <Link href="/cdts" className={linkClass}>
          {due} CDT por vencer o {due === 1 ? 'vencido' : 'vencidos'}
        </Link>
      )}
    </section>
  );
}
