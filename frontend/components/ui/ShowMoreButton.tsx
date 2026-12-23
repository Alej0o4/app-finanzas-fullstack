interface ShowMoreButtonProps {
  /** Filas ocultas cuando la lista está plegada. */
  hiddenCount: number;
  expanded: boolean;
  onToggle: () => void;
}

/** Despliega o pliega el resto de una lista resumida. Sin filas ocultas no se renderiza. */
export default function ShowMoreButton({ hiddenCount, expanded, onToggle }: ShowMoreButtonProps) {
  if (hiddenCount <= 0) return null;
  return (
    <button
      type="button"
      aria-expanded={expanded}
      onClick={onToggle}
      className="text-text-muted hover:text-text focus-visible:ring-primary/50 mt-3 min-h-11 cursor-pointer rounded-lg text-sm font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none"
    >
      {expanded ? 'Ver menos' : `Ver ${hiddenCount} más`}
    </button>
  );
}
