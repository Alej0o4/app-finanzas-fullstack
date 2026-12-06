'use client';

import { PieChart, Pie, Cell, Sector, ResponsiveContainer, Tooltip } from 'recharts';
import type { PieSectorDataItem } from 'recharts/types/polar/Pie';
import { formatCurrency } from '@/lib/utils';
import QueryErrorState from '@/components/ui/QueryErrorState';
import { ChevronRight, Loader2 } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import ChartControlsPopover from '@/components/ChartControlsPopover';
import { useAppConfig } from '@/providers/AppConfigProvider';
import type { CategoryDistributionItem } from '@/types/api';

export type CategoryType = 'expense' | 'income';

// Fase 19 §19.3: contra qué denominador se divide el porcentaje de cada categoría de gasto.
export type ReferenceMode = 'expense-total' | 'income-total';

const TYPE_OPTIONS: { value: CategoryType; label: string }[] = [
  { value: 'expense', label: 'Gastos' },
  { value: 'income', label: 'Ingresos' },
];

const CATEGORY_COLORS = [
  'var(--color-chart-1)',
  'var(--color-chart-2)',
  'var(--color-chart-3)',
  'var(--color-chart-4)',
  'var(--color-chart-5)',
  'var(--color-chart-6)',
  'var(--color-chart-7)',
  'var(--color-chart-8)',
  'var(--color-chart-9)',
  'var(--color-chart-10)',
  'var(--color-chart-1)',
  'var(--color-chart-2)',
];

export const getCategoryColor = (index: number) => {
  return CATEGORY_COLORS[index % CATEGORY_COLORS.length];
};

export interface DonutSlice extends CategoryDistributionItem {
  value: number;
  percentage: number;
}

/** Porciones de la dona a partir de la distribución del backend (Fase 42: extraído del componente
 *  para que el panel de detalle de Analítica use el mismo % y el mismo color que la dona, también
 *  al abrir desde una URL sin clic previo).
 *
 *  - `all`: todas las categorías, con su % (Fase 19 §19.3: del ingreso total del período solo en
 *    gastos brutos con esa referencia; si no, del subtotal).
 *  - `visible`: sin las ocultas desde la leyenda. Con referencia al ingreso el % no se
 *    re-normaliza a la suma visible.
 *  - `colorIndex`: índice de color por categoría visible (el mismo de la dona y la leyenda). */
export function computeDonutSlices(
  data: CategoryDistributionItem[] | undefined,
  options: {
    hiddenCategories: Set<string>;
    referenceMode: ReferenceMode;
    categoryType: CategoryType;
    netMode: boolean;
    totalIncomeForPeriod: number;
  }
) {
  const { hiddenCategories, referenceMode, categoryType, netMode, totalIncomeForPeriod } = options;
  const usesIncomeReference =
    referenceMode === 'income-total' && categoryType === 'expense' && !netMode;
  const withPercentage = (items: { value: number }[]) => {
    const denominator = usesIncomeReference
      ? totalIncomeForPeriod
      : items.reduce((sum, item) => sum + item.value, 0);
    return items.map((item) => ({
      ...item,
      percentage: denominator > 0 ? (item.value / denominator) * 100 : 0,
    }));
  };

  const base = (data ?? []).map((item) => ({ ...item, value: Number(item.total) }));
  const all = withPercentage(base) as DonutSlice[];
  const visible = withPercentage(
    all.filter((item) => !hiddenCategories.has(String(item.category_id)))
  ) as DonutSlice[];
  const colorIndex = new Map<string, number>();
  visible.forEach((item, i) => colorIndex.set(String(item.category_id), i));
  return { all, visible, colorIndex };
}

const HOVER_GROW_PX = 8;
const HOVER_MS = 160;

/** Porción de la dona que crece suavemente (tween del radio) al pasar el mouse y se atenúa
 *  cuando es otra la que está activa. El radio se anima en JS porque CSS no transiciona el
 *  atributo `d` del path de forma portable. */
function HoverSector({
  isHovered,
  isDimmed,
  ...props
}: PieSectorDataItem & { isHovered: boolean; isDimmed: boolean }) {
  const [grow, setGrow] = useState(0);
  const growRef = useRef(0);

  useEffect(() => {
    const from = growRef.current;
    const to = isHovered ? HOVER_GROW_PX : 0;
    const start = performance.now();
    let raf = 0;
    const step = (now: number) => {
      const t = Math.min((now - start) / HOVER_MS, 1);
      const eased = 1 - Math.pow(1 - t, 3); // easeOutCubic
      growRef.current = from + (to - from) * eased;
      setGrow(growRef.current);
      if (t < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [isHovered]);

  return (
    <Sector
      {...props}
      outerRadius={(props.outerRadius ?? 110) + grow}
      style={{ opacity: isDimmed ? 0.45 : 1, transition: 'opacity 150ms ease', outline: 'none' }}
    />
  );
}

interface CategoryDonutChartProps {
  data: CategoryDistributionItem[] | undefined;
  isFetching: boolean;
  isError: boolean;
  categoryType: CategoryType;
  onCategoryTypeChange: (type: CategoryType) => void;
  netMode: boolean;
  onNetModeChange: (net: boolean) => void;
  hiddenCategories: Set<string>;
  onHiddenCategoriesChange: (set: Set<string>) => void;
  referenceMode: ReferenceMode;
  onReferenceModeChange: (mode: ReferenceMode) => void;
  /** Fase 19 §19.3.4 — ingreso total del período. Desde Fase 30 F3 es `total_income` de
   *  cashflow-series, calculado por el backend (antes se sumaba en analytics/page.tsx).
   *  Denominador cuando referenceMode === 'income-total'. */
  totalIncomeForPeriod: number;
  /** Fase 29 §F7 (H3): moneda de los montos (tooltip y leyenda). Antes se formateaban con la
   *  preferida, así que elegir una cuenta USD mostraba los totales en formato COP. Si se omite,
   *  cae a la preferida global. */
  currency?: string;
  /** QA-040 (Fase 33): "Reintentar" vuelve a pedir solo la distribución por categoría. */
  onRetry?: () => void;
  /** Se llama al tocar una porción de la dona o el chevron «Ver detalle de X» de la leyenda
   *  (Fase 42: antes `categoryHref` + `router.push`). Si se omite, la dona no es clicable — el
   *  dashboard principal la usa así. El clic en el resto de la fila de la leyenda sigue
   *  ocultando/mostrando la categoría. */
  onCategorySelect?: (categoryId: number) => void;
}

export default function CategoryDonutChart({
  data,
  isFetching,
  isError,
  categoryType,
  onCategoryTypeChange,
  netMode,
  onNetModeChange,
  hiddenCategories,
  onHiddenCategoriesChange,
  referenceMode,
  onReferenceModeChange,
  totalIncomeForPeriod,
  currency,
  onRetry,
  onCategorySelect,
}: CategoryDonutChartProps) {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);
  const { config } = useAppConfig();
  const activeCurrency = currency ?? config.currency;
  const formatAmount = (amount: number) => formatCurrency(amount, activeCurrency);
  const slices = useMemo(
    () =>
      computeDonutSlices(data, {
        hiddenCategories,
        referenceMode,
        categoryType,
        netMode,
        totalIncomeForPeriod,
      }),
    [data, hiddenCategories, referenceMode, categoryType, netMode, totalIncomeForPeriod]
  );
  const originalCategoryData = slices.all;
  const visibleCategoryData = slices.visible;
  const visibleColorIndexMap = slices.colorIndex;

  const toggleCategory = (id: string) => {
    const next = new Set(hiddenCategories);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onHiddenCategoriesChange(next);
  };

  const usesIncomeRef = referenceMode === 'income-total' && categoryType === 'expense' && !netMode;
  const configSummary = [
    netMode ? 'Gastos netos' : categoryType === 'expense' ? 'Gastos' : 'Ingresos',
    netMode ? 'Neto' : 'Bruto',
    usesIncomeRef ? '% de mi ingreso total' : '% del subtotal',
  ].join(' · ');

  return (
    <div className="bg-surface/80 border-border/70 shadow-background/20 rounded-2xl border p-6 shadow-sm backdrop-blur-sm">
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <h2 className="text-text-soft text-lg font-medium">
          {netMode ? 'Distribución Neta por Categoría' : 'Distribución por Categorías'}
        </h2>
        <div className="flex flex-wrap items-center gap-2 self-end sm:self-auto">
          <ChartControlsPopover>
            <div className="flex flex-col gap-3">
              <div className="flex flex-col gap-1">
                <p className="text-text-muted px-2 py-1 text-xs font-medium">Tipo</p>
                {TYPE_OPTIONS.map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    onClick={() => onCategoryTypeChange(option.value)}
                    className={`rounded-md px-2.5 py-1.5 text-left text-xs font-medium transition-colors ${
                      !netMode && categoryType === option.value
                        ? 'bg-surface text-text'
                        : 'text-text-muted hover:text-text hover:bg-surface/50'
                    } ${netMode ? 'pointer-events-none opacity-40' : ''}`}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
              <div className="border-border/50 my-1 border-t" />
              <div className="flex flex-col gap-1">
                <p className="text-text-muted px-2 py-1 text-xs font-medium">Modo</p>
                {(
                  [
                    { value: false, label: 'Bruto' },
                    { value: true, label: 'Neto' },
                  ] as const
                ).map((option) => (
                  <button
                    key={String(option.value)}
                    type="button"
                    onClick={() => {
                      onNetModeChange(option.value);
                      if (!option.value) onHiddenCategoriesChange(new Set());
                    }}
                    className={`rounded-md px-2.5 py-1.5 text-left text-xs font-medium transition-colors ${
                      netMode === option.value
                        ? 'bg-surface text-text'
                        : 'text-text-muted hover:text-text hover:bg-surface/50'
                    }`}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
              <div className="border-border/50 my-1 border-t" />
              <div className="flex flex-col gap-1">
                <p className="text-text-muted px-2 py-1 text-xs font-medium">Referencia</p>
                {[
                  { value: 'expense-total' as const, label: 'Mis gastos' },
                  { value: 'income-total' as const, label: 'Mi ingreso total' },
                ].map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    disabled={categoryType === 'income' || netMode}
                    onClick={() => onReferenceModeChange(option.value)}
                    className={`rounded-md px-2.5 py-1.5 text-left text-xs font-medium transition-colors ${
                      referenceMode === option.value
                        ? 'bg-surface text-text'
                        : 'text-text-muted hover:text-text hover:bg-surface/50'
                    } ${
                      categoryType === 'income' || netMode ? 'pointer-events-none opacity-40' : ''
                    }`}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
            </div>
          </ChartControlsPopover>
        </div>
      </div>
      <p className="text-text-muted -mt-2 mb-4 text-xs" data-testid="donut-config">
        {configSummary}
      </p>
      {isError ? (
        <div className="border-border flex h-72 items-center justify-center rounded-xl border border-dashed">
          <QueryErrorState message="No se pudieron cargar las categorías." onRetry={onRetry} />
        </div>
      ) : isFetching && originalCategoryData.length === 0 ? (
        <div className="flex h-72 items-center justify-center">
          <Loader2 className="text-info h-6 w-6 animate-spin" />
        </div>
      ) : (
        <>
          {/* Sin anillo de foco: Recharts enfoca su contenedor al hacer clic en una porción. */}
          <div className="h-72 w-full [&_.recharts-surface]:outline-none [&_.recharts-wrapper]:outline-none">
            {visibleCategoryData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={visibleCategoryData}
                    cx="50%"
                    cy="50%"
                    innerRadius={80}
                    outerRadius={110}
                    paddingAngle={2}
                    dataKey="value"
                    stroke="none"
                    onMouseEnter={(_data, index: number) => setHoveredIndex(index)}
                    onMouseLeave={() => setHoveredIndex(null)}
                    // Porción bajo el mouse: crece unos px y las demás se atenúan, para que
                    // se vea cuál se va a abrir al hacer clic.
                    shape={(props: PieSectorDataItem & { index?: number }) => (
                      <HoverSector
                        {...props}
                        isHovered={hoveredIndex !== null && props.index === hoveredIndex}
                        isDimmed={hoveredIndex !== null && props.index !== hoveredIndex}
                      />
                    )}
                  >
                    {visibleCategoryData.map((entry, index: number) => (
                      <Cell
                        key={`cell-${index}`}
                        fill={getCategoryColor(index)}
                        style={
                          onCategorySelect ? { cursor: 'pointer', outline: 'none' } : undefined
                        }
                        onClick={
                          onCategorySelect ? () => onCategorySelect(entry.category_id) : undefined
                        }
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    content={({ active, payload }) => {
                      const item = payload?.[0]?.payload;
                      if (!active || !item) return null;
                      const usesIncomeReference =
                        referenceMode === 'income-total' && categoryType === 'expense' && !netMode;
                      return (
                        <div className="border-border bg-surface-elevated shadow-background/30 rounded-lg border px-3 py-2 text-sm shadow-lg">
                          <p className="text-text font-medium">{item.category_name}</p>
                          <p className="text-text-soft mt-1">
                            {netMode ? 'Gasto neto:' : 'Total:'} {formatAmount(Number(item.value))}
                          </p>
                          <p className="text-text-muted">
                            {item.percentage.toFixed(1)}%
                            {usesIncomeReference ? ' del ingreso total' : ' del subtotal'}
                          </p>
                        </div>
                      );
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="border-border text-text-muted flex h-72 items-center justify-center rounded-xl border border-dashed text-sm">
                No hay datos para este período.
              </div>
            )}
          </div>
          {originalCategoryData.length > 0 && (
            <div className="mt-5 space-y-2">
              {originalCategoryData.map((item, index: number) => {
                const isHidden = hiddenCategories.has(String(item.category_id));
                const visibleItem = visibleCategoryData.find(
                  (d) => String(d.category_id) === String(item.category_id)
                );
                const displayPercentage = visibleItem ? visibleItem.percentage : item.percentage;
                const colorIndex = visibleColorIndexMap.get(String(item.category_id)) ?? index;
                return (
                  <div
                    key={`${item.category_id ?? index}-legend`}
                    className={`flex cursor-pointer items-center justify-between gap-3 text-sm transition-opacity hover:opacity-80 ${isHidden ? 'opacity-30' : ''}`}
                    onClick={() => toggleCategory(String(item.category_id))}
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ backgroundColor: getCategoryColor(colorIndex) }}
                      />
                      <span
                        className={`truncate ${isHidden ? 'text-text-muted line-through' : 'text-text-soft'}`}
                      >
                        {item.category_name}
                        {!isHidden && (
                          <span className="text-text-muted">
                            {' '}
                            ({displayPercentage.toFixed(1)}%)
                          </span>
                        )}
                      </span>
                    </div>
                    <span className="text-text-muted flex shrink-0 items-center gap-1">
                      {formatAmount(Number(item.value))}
                      {onCategorySelect && (
                        <button
                          type="button"
                          aria-label={`Ver detalle de ${item.category_name}`}
                          className="hover:text-text rounded p-0.5"
                          onClick={(e) => {
                            e.stopPropagation();
                            onCategorySelect(item.category_id);
                          }}
                        >
                          <ChevronRight className="h-4 w-4" />
                        </button>
                      )}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </>
      )}
    </div>
  );
}
