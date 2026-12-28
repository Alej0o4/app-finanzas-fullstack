interface SkeletonProps {
  className?: string;
}

export default function Skeleton({ className = '' }: SkeletonProps) {
  return <div className={`bg-surface-elevated animate-pulse rounded-xl ${className}`} />;
}

/** Hueco de un `Select` o `Input` con etiqueta, con sus mismas medidas. */
export function FieldSkeleton() {
  return (
    <div className="flex flex-col gap-1.5">
      <Skeleton className="h-5 w-24" />
      <Skeleton className="h-[42px] w-full" />
    </div>
  );
}
