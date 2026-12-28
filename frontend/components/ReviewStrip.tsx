'use client';

import { useEffect, useSyncExternalStore } from 'react';
import Link from 'next/link';
import { BellRing } from 'lucide-react';
import Skeleton from '@/components/ui/Skeleton';
import { readHadPending, writeHadPending } from '@/lib/deviceMemory';
import { useCdts } from '@/lib/hooks/useCdts';
import { usePendingRecurring } from '@/lib/hooks/useRecurring';

// Solo cuenta mientras carga, así que no hay cambios que escuchar.
const sinSuscripcion = () => () => {};

const stripClass =
  'bg-surface-elevated flex flex-wrap items-center gap-x-5 gap-y-1 rounded-2xl px-4 py-3 text-sm';

const title = (
  <span className="text-text flex items-center gap-2 font-semibold">
    <BellRing size={16} className="text-primary shrink-0" aria-hidden="true" />
    Por revisar
  </span>
);

/**
 * Franja "Por revisar" del dashboard (Fase 45, D45-3): recurrentes por confirmar y CDT por vencer
 * o vencidos. Si falla o si no hay nada, no ocupa lugar (el detalle y el reintento viven en
 * /recurring y /cdts). Mientras carga solo reserva su alto si la última vez había pendientes
 * (Fase 50, D50-13). Los conteos son de lo que devuelve el backend.
 */
export default function ReviewStrip() {
  const { data: pending, isLoading: loadingPending } = usePendingRecurring();
  const { data: cdts, isLoading: loadingCdts } = useCdts();
  const hadPending = useSyncExternalStore(sinSuscripcion, readHadPending, () => false);
  const recurring = pending?.length ?? 0;
  const due = cdts?.items.filter((c) => c.status === 'active' && c.alert !== 'ok').length ?? 0;
  const loaded = pending !== undefined && cdts !== undefined;

  useEffect(() => {
    if (loaded) writeHadPending(recurring > 0 || due > 0);
  }, [loaded, recurring, due]);

  if (recurring === 0 && due === 0) {
    if (!hadPending || !(loadingPending || loadingCdts)) return null;
    return (
      <div className={stripClass} aria-hidden="true">
        {title}
        <Skeleton className="bg-surface! my-1 h-5 w-48" />
      </div>
    );
  }

  const linkClass =
    'text-primary hover:text-primary/80 focus-visible:ring-primary/50 rounded-md py-1 font-medium focus-visible:ring-2 focus-visible:outline-none';

  return (
    <section aria-label="Por revisar" className={stripClass}>
      {title}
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
