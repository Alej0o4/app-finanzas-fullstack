'use client';

import { memo, useMemo, type ReactNode } from 'react';
import {
  ArrowRightLeft,
  ArrowDownRight,
  ArrowUpRight,
  ArrowRight,
  Trash2,
  Pencil,
  Circle,
} from 'lucide-react';
import { formatCurrency, formatDateLabel } from '@/lib/utils';
import { useAppConfig } from '@/providers/AppConfigProvider';
import { useTimezone } from '@/lib/hooks/useTimezone';
import TransactionActions from '@/components/transactions/TransactionActions';
import EmptyState from '@/components/ui/EmptyState';
import QueryErrorState from '@/components/ui/QueryErrorState';
import { useConfirmStore } from '@/store/useConfirmStore';
import CategoryIcon from '@/components/ui/CategoryIcon';
import Button from '@/components/ui/Button';
import PlannedBadge from '@/components/funds/PlannedBadge';
import type { Account, Category, Transaction, Transfer, Movement } from '@/types/api';

interface TransactionListProps {
  items: Movement[];
  accounts?: Account[];
  categories?: Category[];
  total: number;
  hasMore: boolean;
  loadingMore: boolean;
  onEdit: (transaction: Transaction) => void;
  onDelete: (id: number) => void;
  onEditTransfer: (transfer: Transfer) => void;
  onDeleteTransfer: (id: number) => void;
  onLoadMore: () => void;
  /** Reemplaza el pie ("Cargar más" o "Mostrando todos"), para una lista recortada (QA-062). */
  footer?: ReactNode;
  /** Fase 31 F6 (Q7, QA-010): la consulta inicial falló y no hay ítems cargados — se
   *  muestra "No se pudieron cargar los movimientos." con "Reintentar" en vez del vacío de
   *  "Aún no tienes movimientos", que mentiría (la app no sabe si hay movimientos o no). */
  isError?: boolean;
  /** Hay filtros puestos: una lista vacía significa "nada coincide", no "no hay movimientos". */
  filtered?: boolean;
  onRetry?: () => void;
}

// Fase 50 (D50-18): filas con `memo` para que "Cargar más" solo pinte las nuevas. Todas sus props
// tienen que ser primitivas o referencias estables entre renders.
interface RowFormatProps {
  locale: string;
  timezone: string;
}

interface TransactionRowProps extends RowFormatProps {
  tx: Extract<Movement, { kind: 'transaction' }>;
  accountName?: string;
  categoryName?: string;
  categoryIcon?: string | null;
  onEdit: (transaction: Transaction) => void;
  onDelete: (id: number) => void;
}

const TransactionRow = memo(function TransactionRow({
  tx,
  accountName,
  categoryName,
  categoryIcon,
  locale,
  timezone,
  onEdit,
  onDelete,
}: TransactionRowProps) {
  const isExpense = tx.type === 'expense';

  return (
    <div className="hover:bg-surface-elevated group flex items-center justify-between gap-3 p-3 transition-colors sm:gap-4 sm:p-4 sm:px-6">
      <div className="flex min-w-0 items-center space-x-3 sm:space-x-4">
        <div
          className={`bg-background border-border/60 hidden shrink-0 rounded-full border p-2.5 sm:block ${isExpense ? 'text-text-muted' : 'text-primary'}`}
        >
          {isExpense ? <ArrowDownRight size={18} /> : <ArrowUpRight size={18} />}
        </div>
        <div className="min-w-0">
          <div className="flex min-w-0 items-center gap-2">
            <p className="text-text truncate text-sm font-medium">
              {tx.description || categoryName || 'Sin categoría'}
            </p>
            {tx.fund_id != null && <PlannedBadge className="hidden sm:inline-flex" />}
          </div>
          <div className="text-text-muted mt-0.5 flex items-center space-x-2 text-xs">
            <span className="truncate">{accountName || 'Cuenta eliminada'}</span>
            {tx.fund_id != null && <PlannedBadge className="inline-flex sm:hidden" />}
            <span className="hidden sm:inline">•</span>
            <span className="hidden min-w-0 items-center gap-1 sm:inline-flex">
              <CategoryIcon
                icon={categoryIcon}
                size={12}
                fallback={<Circle size={12} className="opacity-30" />}
              />
              <span className="truncate">{categoryName || 'Sin categoría'}</span>
            </span>
          </div>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-2 sm:gap-6">
        <div className="text-right">
          <p
            className={`font-sans text-sm font-semibold tabular-nums sm:text-base ${isExpense ? 'text-text' : 'text-primary'}`}
          >
            {isExpense ? '-' : '+'}
            {formatCurrency(tx.amount, tx.currency)}
          </p>
          <p className="text-text-muted text-[11px]">
            {formatDateLabel(tx.date, locale, timezone)}
          </p>
        </div>
        <TransactionActions tx={tx} onEdit={onEdit} onDelete={onDelete} />
      </div>
    </div>
  );
});

interface TransferRowProps extends RowFormatProps {
  tx: Extract<Movement, { kind: 'transfer' }>;
  fromName?: string;
  toName?: string;
  onEdit: (transfer: Transfer) => void;
  onDelete: (id: number) => void;
}

const TransferRow = memo(function TransferRow({
  tx,
  fromName,
  toName,
  locale,
  timezone,
  onEdit,
  onDelete,
}: TransferRowProps) {
  const crossCurrency = tx.currency_out !== tx.currency_in;
  const linkedToCdt = tx.cdt_id != null;
  // En la constitución o la redención de un CDT, el extremo sin cuenta es el CDT (QA-061).
  const endpoint = (accountId: number | null, name?: string) =>
    linkedToCdt && accountId === null
      ? `CDT ${tx.cdt_name ?? ''}`.trim()
      : name || 'Cuenta eliminada';

  return (
    <div className="hover:bg-surface-elevated group flex flex-wrap items-center justify-between gap-x-3 gap-y-1 p-3 transition-colors sm:flex-nowrap sm:gap-4 sm:p-4 sm:px-6">
      <div className="flex min-w-0 flex-1 items-center space-x-3 sm:space-x-4">
        <div className="bg-background border-border/60 text-text-muted hidden shrink-0 rounded-full border p-2.5 sm:block">
          <ArrowRightLeft size={18} />
        </div>
        <div className="min-w-0">
          <p className="text-text text-sm font-medium break-words sm:truncate">
            {tx.description || (linkedToCdt ? `CDT ${tx.cdt_name ?? ''}`.trim() : 'Transferencia')}
          </p>
          <div className="text-text-muted mt-0.5 flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5 text-xs">
            <span className="break-words sm:truncate">
              {endpoint(tx.from_account_id, fromName)}
            </span>
            <ArrowRight size={12} className="shrink-0" aria-label="hacia" />
            <span className="break-words sm:truncate">{endpoint(tx.to_account_id, toName)}</span>
          </div>
          {linkedToCdt && (
            <p className="text-text-muted mt-0.5 text-[11px]">
              Vinculada al CDT{tx.cdt_name ? ` ${tx.cdt_name}` : ''}: se administra desde el CDT.
            </p>
          )}
        </div>
      </div>

      <div className="shrink-0 text-right">
        <div className="text-right">
          <p className="text-text-soft font-sans text-sm font-semibold tabular-nums sm:text-base">
            {formatCurrency(Number(tx.amount_out), tx.currency_out)}
          </p>
          {crossCurrency && (
            <p className="text-text-muted text-[11px] tabular-nums">
              → {formatCurrency(Number(tx.amount_in), tx.currency_in)}
            </p>
          )}
          <p className="text-text-muted text-[11px]">
            {formatDateLabel(tx.date, locale, timezone)}
          </p>
        </div>
      </div>
      {!linkedToCdt && (
        <div className="flex w-full items-center justify-end gap-1 opacity-100 sm:w-auto sm:opacity-0 sm:transition-opacity sm:group-hover:opacity-100">
          <button
            onClick={() => onEdit(tx)}
            className="text-text-muted hover:text-text hover:bg-surface-elevated rounded-lg p-2 transition-colors active:scale-95"
            aria-label="Editar transferencia"
          >
            <Pencil size={16} />
          </button>
          <button
            onClick={() =>
              useConfirmStore
                .getState()
                .confirm(
                  '¿Borrar esta transferencia? Los saldos de ambas cuentas se revierten.',
                  () => onDelete(tx.id)
                )
            }
            className="text-text-muted hover:text-danger hover:bg-surface-elevated rounded-lg p-2 transition-colors active:scale-95"
            aria-label="Eliminar transferencia"
          >
            <Trash2 size={16} />
          </button>
        </div>
      )}
    </div>
  );
});

export default function TransactionList({
  items,
  accounts,
  categories,
  total,
  hasMore,
  loadingMore,
  onEdit,
  onDelete,
  onEditTransfer,
  onDeleteTransfer,
  onLoadMore,
  footer,
  isError,
  filtered = false,
  onRetry,
}: TransactionListProps) {
  const { config } = useAppConfig();
  const { displayTimezone } = useTimezone();
  const accountNames = useMemo(() => new Map(accounts?.map((a) => [a.id, a.name])), [accounts]);
  /** Con las cuentas aún sin cargar no se sabe si está eliminada. */
  const accountName = (id: number | null) =>
    accounts ? (id === null ? undefined : accountNames.get(id)) : '…';
  const categoriesById = useMemo(() => new Map(categories?.map((c) => [c.id, c])), [categories]);

  return (
    <div className="pb-24 sm:pb-0">
      <div className="bg-surface border-border/70 shadow-background/20 overflow-hidden rounded-3xl border shadow-sm">
        {isError ? (
          <QueryErrorState message="No se pudieron cargar los movimientos." onRetry={onRetry} />
        ) : items.length === 0 ? (
          <EmptyState
            icon={<ArrowRightLeft size={48} className="opacity-20" />}
            message={
              filtered
                ? 'Ningún movimiento coincide con los filtros.'
                : 'Aún no tienes movimientos registrados.'
            }
          />
        ) : (
          <>
            <div className="divide-border/40 divide-y">
              {items.map((tx) => {
                if (tx.kind === 'transfer') {
                  return (
                    <TransferRow
                      key={`transfer-${tx.id}`}
                      tx={tx}
                      fromName={accountName(tx.from_account_id)}
                      toName={accountName(tx.to_account_id)}
                      locale={config.locale}
                      timezone={displayTimezone}
                      onEdit={onEditTransfer}
                      onDelete={onDeleteTransfer}
                    />
                  );
                }
                const category = categoriesById.get(tx.category_id);

                return (
                  <TransactionRow
                    key={`transaction-${tx.id}`}
                    tx={tx}
                    accountName={accountName(tx.account_id)}
                    categoryName={category?.name}
                    categoryIcon={category?.icon}
                    locale={config.locale}
                    timezone={displayTimezone}
                    onEdit={onEdit}
                    onDelete={onDelete}
                  />
                );
              })}
            </div>

            {footer}

            {!footer && hasMore && (
              <div className="border-border/40 flex justify-center border-t py-6">
                <Button
                  variant="secondary"
                  onClick={onLoadMore}
                  disabled={loadingMore}
                  loading={loadingMore}
                >
                  {loadingMore ? 'Cargando...' : `Cargar más (${items.length} de ${total})`}
                </Button>
              </div>
            )}

            {!footer && !hasMore && items.length > 0 && (
              <p className="text-text-muted border-border/40 border-t py-4 text-center text-sm">
                Mostrando todos los {total} movimientos
              </p>
            )}
          </>
        )}
      </div>
    </div>
  );
}
