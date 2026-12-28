'use client';

import { createElement } from 'react';
import { categoryIcons } from '@/lib/categoryIcons';

interface CategoryIconProps {
  icon?: string | null;
  size?: number;
  className?: string;
  fallback?: React.ReactNode;
}

export default function CategoryIcon({ icon, size = 18, className, fallback }: CategoryIconProps) {
  const LucideIcon = icon ? categoryIcons.get(icon) : undefined;
  if (!LucideIcon) return fallback ?? null;
  // `createElement` y no JSX: el componente viene de un mapa fijo del módulo, no se crea en cada
  // render, pero `react-hooks/static-components` no lo distingue.
  return createElement(LucideIcon, { size, className });
}
