interface HiddenCategoriesNoticeProps {
  /** Nombres de las categorías ocultas en la dona, también las que no salen en la vista actual. */
  names: string[];
  /** Las cifras a la vista todavía son las anteriores al cambio. */
  updating: boolean;
  onShowAll: () => void;
}

/** Fase 61 (D61-8): las cifras de la página no cuentan estas categorías. Sin ninguna, no se muestra. */
export default function HiddenCategoriesNotice({
  names,
  updating,
  onShowAll,
}: HiddenCategoriesNoticeProps) {
  if (names.length === 0 && !updating) return null;
  return (
    <div
      role="status"
      className="bg-info/10 text-text flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl px-4 py-2.5 text-sm"
    >
      <p className="min-w-0 break-words">
        {updating ? 'Actualizando las cifras…' : `Sin contar: ${names.join(', ')}`}
      </p>
      {names.length > 0 && (
        <button
          type="button"
          onClick={onShowAll}
          className="text-primary focus-visible:ring-primary/50 cursor-pointer rounded font-semibold hover:underline focus-visible:ring-2 focus-visible:outline-none"
        >
          Mostrar todas
        </button>
      )}
    </div>
  );
}
