'use client';

import { useId } from 'react';
import { ArrowUpDown, CalendarDays, Tag, Wallet } from 'lucide-react';
import Button from '@/components/ui/Button';
import FilterPill, { type FilterPillOption } from '@/components/ui/FilterPill';
import { selectedCategoryIds } from '@/lib/categoryFilter';
import type { Account, Category } from '@/types/api';

export type DatePreset = 'all' | 'week' | 'month' | 'year' | 'custom';
export type TypeFilter = 'all' | 'income' | 'expense';

const TYPE_OPTIONS: readonly (FilterPillOption & { value: TypeFilter })[] = [
  { value: 'all', label: 'Ingresos y gastos' },
  { value: 'income', label: 'Ingresos' },
  { value: 'expense', label: 'Gastos' },
];

const PERIOD_OPTIONS: readonly (FilterPillOption & { value: DatePreset })[] = [
  { value: 'all', label: 'Todo el histórico' },
  { value: 'week', label: 'Esta semana' },
  { value: 'month', label: 'Este mes' },
  { value: 'year', label: 'Este año' },
  { value: 'custom', label: 'Personalizado' },
];

interface TransactionFiltersProps {
  datePreset: DatePreset;
  startDate: string;
  endDate: string;
  accountFilter: string;
  typeFilter: TypeFilter;
  /** `'all'` o ids separados por coma (`lib/categoryFilter.ts`). */
  categoryFilter: string;
  accounts?: Account[];
  categories?: Category[];
  onPeriodChange: (preset: DatePreset) => void;
  onStartDateChange: (value: string) => void;
  onEndDateChange: (value: string) => void;
  onAccountFilterChange: (value: string) => void;
  onTypeFilterChange: (value: TypeFilter) => void;
  /** Recibe la opción tocada, no la selección completa. */
  onCategoryToggle: (option: string) => void;
  onClearFilters: () => void;
  /** Fase 31 F6 (Q7, QA-010): error de campo cuando el rango de fechas está invertido
   *  (fecha final anterior a la inicial). Se muestra bajo la fila; la consulta no
   *  se ejecuta mientras este error está presente (ver `enabled: false` en la página). */
  endDateError?: string;
  /** Fase 39: ocultar transferencias del feed (`include_transfers=false`). */
  hideTransfers: boolean;
  onHideTransfersChange: (value: boolean) => void;
}

/** Una fecha dentro de la pastilla. El ancho lo da el contenedor: `globals.css` fuerza
 *  `width: 100%` en todo `<input type="date">`. */
function PillDate({
  label,
  invalid,
  ...rest
}: React.InputHTMLAttributes<HTMLInputElement> & { label: string; invalid?: boolean }) {
  return (
    <span className="min-w-0 flex-1 sm:w-27 sm:flex-none">
      <input
        type="date"
        aria-label={label}
        aria-invalid={invalid || undefined}
        className={`focus-visible:ring-primary/50 h-9 rounded-md bg-transparent text-sm focus-visible:ring-2 focus-visible:outline-none dark:[color-scheme:dark] ${
          invalid ? 'text-danger' : 'text-text'
        }`}
        {...rest}
      />
    </span>
  );
}

/** Filtros de `/transactions`: una pastilla con menú por filtro. Con "Personalizado", las dos
 *  fechas se editan dentro de la misma pastilla del período. */
export default function TransactionFilters({
  datePreset,
  startDate,
  endDate,
  accountFilter,
  typeFilter,
  categoryFilter,
  accounts,
  categories,
  onPeriodChange,
  onStartDateChange,
  onEndDateChange,
  onAccountFilterChange,
  onTypeFilterChange,
  onCategoryToggle,
  onClearFilters,
  endDateError,
  hideTransfers,
  onHideTransfersChange,
}: TransactionFiltersProps) {
  const errorId = useId();
  const accountOptions = [
    { value: 'all', label: 'Todas las cuentas' },
    ...(accounts ?? []).map((a) => ({ value: String(a.id), label: a.name })),
  ];
  const categoryOptions = [
    { value: 'all', label: 'Todas las categorías' },
    ...(categories ?? []).map((c) => ({ value: String(c.id), label: c.name })),
  ];
  // Con un id de la URL que aún no carga o ya no existe, el filtro sigue activo: que se note.
  const selectedLabel = (options: FilterPillOption[], value: string) =>
    value === 'all'
      ? undefined
      : (options.find((o) => o.value === value)?.label ?? 'No disponible');

  const categoryIds = selectedCategoryIds(categoryFilter);
  // Fase 46 (D46-17): con tipo o categoría el backend ya excluye las transferencias.
  const transfersExcluded = typeFilter !== 'all' || categoryIds.length > 0;

  const hasFilters =
    datePreset !== 'all' || accountFilter !== 'all' || transfersExcluded || hideTransfers;

  return (
    <div role="group" aria-label="Filtros" className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <FilterPill
          label="Período"
          icon={<CalendarDays size={16} />}
          options={PERIOD_OPTIONS}
          value={datePreset}
          onChange={(value) => onPeriodChange(value as DatePreset)}
          selectedLabel={PERIOD_OPTIONS.find((o) => o.value === datePreset)?.label}
          active={datePreset !== 'all'}
        >
          {datePreset === 'custom' ? (
            <>
              <PillDate
                label="Fecha inicial"
                value={startDate}
                max={endDate || undefined}
                onChange={(event) => onStartDateChange(event.target.value)}
              />
              <span className="text-text-muted shrink-0">a</span>
              <PillDate
                label="Fecha final"
                value={endDate}
                min={startDate || undefined}
                invalid={!!endDateError}
                aria-describedby={endDateError ? errorId : undefined}
                onChange={(event) => onEndDateChange(event.target.value)}
              />
            </>
          ) : undefined}
        </FilterPill>

        <FilterPill
          label="Cuenta"
          icon={<Wallet size={16} />}
          options={accountOptions}
          value={accountFilter}
          onChange={onAccountFilterChange}
          selectedLabel={selectedLabel(accountOptions, accountFilter)}
          active={accountFilter !== 'all'}
        />

        <FilterPill
          label="Tipo"
          icon={<ArrowUpDown size={16} />}
          options={TYPE_OPTIONS}
          value={typeFilter}
          onChange={(value) => onTypeFilterChange(value as TypeFilter)}
          selectedLabel={
            typeFilter === 'all'
              ? undefined
              : TYPE_OPTIONS.find((o) => o.value === typeFilter)?.label
          }
          active={typeFilter !== 'all'}
        />

        <FilterPill
          label="Categoría"
          icon={<Tag size={16} />}
          options={categoryOptions}
          value={categoryIds.length > 0 ? categoryIds : ['all']}
          onChange={onCategoryToggle}
          selectedLabel={
            categoryIds.length > 1
              ? `${categoryIds.length} categorías`
              : selectedLabel(categoryOptions, categoryFilter)
          }
          active={categoryIds.length > 0}
        />

        {!transfersExcluded && (
          <button
            type="button"
            aria-pressed={hideTransfers}
            onClick={() => onHideTransfersChange(!hideTransfers)}
            className={`bg-surface text-text focus-visible:ring-primary/50 h-11 cursor-pointer rounded-full border px-4 text-sm font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none ${
              hideTransfers ? 'border-primary' : 'border-border hover:border-primary/60'
            }`}
          >
            Sin transferencias
          </button>
        )}

        {hasFilters && (
          <Button variant="ghost" size="sm" onClick={onClearFilters}>
            Limpiar
          </Button>
        )}
      </div>

      {endDateError && (
        <p id={errorId} role="alert" className="text-danger text-xs">
          {endDateError}
        </p>
      )}
    </div>
  );
}
