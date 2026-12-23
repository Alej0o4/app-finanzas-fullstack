import type { ReactNode } from 'react';

interface SectionCardProps {
  title: string;
  /** Enlace o control a la derecha del título. */
  action?: ReactNode;
  children: ReactNode;
}

/** Tarjeta con título propio para las secciones del dashboard (Fase 45). */
export default function SectionCard({ title, action, children }: SectionCardProps) {
  return (
    <section className="bg-surface border-border h-full min-w-0 rounded-2xl border p-5 sm:p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2 className="text-text font-sans text-base font-bold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
