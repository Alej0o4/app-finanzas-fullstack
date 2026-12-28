'use client';

import { useState, useEffect, useMemo, useRef, useCallback, Suspense } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import { getApiError } from '@/lib/utils';
import { useQueryParamState, useQueryParamsBatch } from '@/hooks/useQueryParamState';
import { queryKeys } from '@/lib/queryKeys';
import { fundSpendNotice } from '@/lib/fundSpendNotice';
import { useMovements } from '@/lib/hooks/useTransactions';
import { useAccounts } from '@/lib/hooks/useAccounts';
import { useCategories } from '@/lib/hooks/useCategories';
import TransactionFilters, {
  type DatePreset,
  type TypeFilter,
} from '@/components/transactions/TransactionFilters';
import TransactionList from '@/components/transactions/TransactionList';
import EditTransactionModal from '@/components/modals/EditTransactionModal';
import Skeleton from '@/components/ui/Skeleton';
import TransferModal from '@/components/modals/TransferModal';
import { useDeleteTransfer } from '@/lib/hooks/useTransfers';
import { Repeat } from 'lucide-react';
import Button from '@/components/ui/Button';
import type { Movement, Transaction, Transfer, UpdateTransactionPayload } from '@/types/api';
import {
  normalizeCategoryParam,
  selectedCategoryIds,
  toggleCategoryParam,
} from '@/lib/categoryFilter';
import { currentCalendarPeriodRange } from '@/lib/dateRanges';
import { todayInZone } from '@/lib/dates';
import { useTimezone } from '@/lib/hooks/useTimezone';

const PAGE_SIZE = 50;

const getPresetDates = (preset: Exclude<DatePreset, 'custom'>, today: string) => {
  if (preset === 'all') {
    return { startDate: '', endDate: '' };
  }

  // Usa currentCalendarPeriodRange (F1) para week/month/year — misma lógica que Analítica
  // y el dashboard. El fin es "hoy" en la zona del usuario, no el domingo ni fin de mes calendario.
  const range = currentCalendarPeriodRange(preset, today);
  return { startDate: range.start_date, endDate: range.end_date };
};

// Fase 13 §13.6: whitelist read-time de los query params. Un link inválido
// (?category=abc, ?start=1-2-3) devolvía strings crudos que luego se casteaban a ciegas
// (Number(NaN)→422) o entraban directo al cast silencioso. Se valida a lectura y la URL
// no se reescribe con el valor corregido (el re-normalizado en cada render alcanza).
// 'custom' está en la whitelist de preset porque la propia página lo escribe cuando el
// usuario edita fechas a mano (setDatePreset('custom')) — sin él, el chip "Todo el
// histórico" se encendería por error con un rango custom activo.
// '7d' ya no está en la whitelist: un link viejo con ?preset=7d cae a 'all' (Q2), o a
// 'custom' si trae start/end (ver datePreset en el componente).
const validatePreset = (raw: string): DatePreset =>
  (['all', 'week', 'month', 'year', 'custom'] as const).includes(raw as DatePreset)
    ? (raw as DatePreset)
    : 'all';

const validateIdOrAll = (raw: string) => (raw === 'all' || /^\d+$/.test(raw) ? raw : 'all');

const validateType = (raw: string): TypeFilter =>
  raw === 'income' || raw === 'expense' ? raw : 'all';

const validateFlag = (raw: string) => (raw === '1' ? '1' : '');

const validateDateParam = (raw: string) => (/^\d{4}-\d{2}-\d{2}$/.test(raw) ? raw : '');

function TransactionsPageContent() {
  const queryClient = useQueryClient();
  // Fase 12 §12.1: filtros sincronizados con la URL (start/end/category/account/preset).
  // El estado por defecto nunca aparece en el query string; un link copiado con filtros
  // activos reproduce la vista exacta en cualquier navegador/sesión. Fase 13 §13.6: cada
  // valor pasa por su validator a lectura (whitelist / formato), los seeds quedan normalizados.
  const [startDate] = useQueryParamState('start', '', validateDateParam);
  const [endDate] = useQueryParamState('end', '', validateDateParam);
  const [categoryFilter] = useQueryParamState('category', 'all', normalizeCategoryParam);
  const [typeFilter, setTypeFilter] = useQueryParamState('type', 'all', validateType);
  const [accountFilter, setAccountFilter] = useQueryParamState('account', 'all', validateIdOrAll);
  // Fase 39: `?notransfers=1` oculta las transferencias (include_transfers=false).
  const [hideTransfersParam, setHideTransfersParam] = useQueryParamState(
    'notransfers',
    '',
    validateFlag
  );
  const hideTransfers = hideTransfersParam === '1';
  const [rawDatePreset] = useQueryParamState('preset', 'all', validatePreset);
  // Un link viejo (?preset=7d&start=…&end=…) normaliza el preset a 'all' pero conserva las
  // fechas: con un rango activo el chip correcto es 'custom', no "Todo el histórico".
  const datePreset: DatePreset =
    rawDatePreset === 'all' && (startDate || endDate) ? 'custom' : rawDatePreset;
  const setFilterParams = useQueryParamsBatch();
  // Fase 34 F1/F3: "hoy" en la zona del usuario para los presets; la lista no se pide hasta que
  // se conoce la zona (los días del rango se interpretan en ella).
  const { displayTimezone, ready: timezoneReady } = useTimezone();
  const today = todayInZone(displayTimezone);

  // Un link compartido puede traer solo `preset` explícito (ej. ?preset=month&category=3):
  // se derivan las fechas del preset una sola vez al montar, para que la vista reproducida
  // sea exactamente la misma que generó el link. Cuando la URL trae start/end, mandan ellos.
  // Fase 34: se espera a conocer la zona del usuario (`timezoneReady`) para no sembrar "hoy" del
  // dispositivo, y se siembra una sola vez (`seededRef`).
  const seededRef = useRef(false);
  // Fase 50 (D50-7): fechas que esta pantalla escribió desde un preset, y con qué zona. Si la zona
  // resulta ser otra, se recalculan; las que no coinciden las puso el usuario o el link.
  const presetDatesRef = useRef<{
    preset: Parameters<typeof getPresetDates>[0];
    start: string;
    end: string;
    zone: string;
  } | null>(null);
  const rememberPresetDates = (
    preset: Parameters<typeof getPresetDates>[0],
    dates: ReturnType<typeof getPresetDates>
  ) => {
    presetDatesRef.current = {
      preset,
      start: dates.startDate,
      end: dates.endDate,
      zone: displayTimezone,
    };
  };
  useEffect(() => {
    if (!timezoneReady || seededRef.current) return;
    seededRef.current = true;
    if (
      !startDate &&
      !endDate &&
      (datePreset === 'week' || datePreset === 'month' || datePreset === 'year')
    ) {
      const nextDates = getPresetDates(datePreset, today);
      rememberPresetDates(datePreset, nextDates);
      setFilterParams({ start: nextDates.startDate || null, end: nextDates.endDate || null });
    }
    // Seed de montaje: refleja intencionalmente el preset de la URL inicial, no los cambios
    // posteriores de filtros (que ya pasan por applyPreset/inputs y escriben start/end).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [timezoneReady]);

  useEffect(() => {
    const written = presetDatesRef.current;
    if (!written || written.zone === displayTimezone) return;
    if (written.preset !== datePreset || written.start !== startDate || written.end !== endDate) {
      return;
    }
    const nextDates = getPresetDates(written.preset, today);
    rememberPresetDates(written.preset, nextDates);
    setFilterParams({ start: nextDates.startDate || null, end: nextDates.endDate || null });
    // `today` y los helpers cambian con `displayTimezone`, que es lo que dispara la corrección.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [displayTimezone, datePreset, startDate, endDate]);

  // Edit modal state
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [editingTransaction, setEditingTransaction] = useState<Transaction | null>(null);
  // Cada apertura del modal incrementa esta key para forzar un remount de
  // EditTransactionModal: garantiza que el formulario siempre arranque desde los valores
  // actuales de la transacción, incluso si se reabre la misma fila tras cancelar una edición
  // sin guardar (mismo comportamiento que el openEditModal original, que reseteaba todos los
  // campos explícitamente en cada click).
  const [editSessionKey, setEditSessionKey] = useState(0);

  // Paginación
  const [skip, setSkip] = useState(0);
  const [allItems, setAllItems] = useState<Movement[]>([]);
  const [total, setTotal] = useState(0);

  // La lista se reinicia cuando un filtro cambia de verdad, no en cada clic: elegir la opción que ya
  // estaba no cambia la consulta, y vaciar la lista ahí la dejaba en blanco (Fase 46).
  const filterKey = [
    startDate,
    endDate,
    accountFilter,
    typeFilter,
    categoryFilter,
    hideTransfers,
  ].join('|');
  const [listKey, setListKey] = useState(filterKey);
  if (listKey !== filterKey) {
    setListKey(filterKey);
    setSkip(0);
    setAllItems([]);
    setTotal(0);
  }

  // Fase 34 F3: los límites viajan como días `YYYY-MM-DD` (el valor del `<input type="date">` /
  // del preset), sin sufijo de hora ni conversión: el backend los resuelve en la zona del usuario.
  const startDateParam = startDate || null;
  const endDateParam = endDate || null;

  // Fase 31 F6 (Q7, QA-010): rango invertido — comparación lexicográfica alcanza porque
  // las dos fechas son 'YYYY-MM-DD'. Con el rango invertido la consulta no se ejecuta
  // (`enabled: false` abajo) y no se ofrece ningún resultado de una consulta anterior.
  const dateRangeInverted = Boolean(startDate && endDate && startDate > endDate);

  const params = useMemo(() => {
    const p: Record<string, string | number | boolean | number[]> = { skip, limit: PAGE_SIZE };

    if (startDateParam) p.start_date = startDateParam;
    if (endDateParam) p.end_date = endDateParam;
    if (categoryFilter !== 'all') p.category_id = selectedCategoryIds(categoryFilter).map(Number);
    if (typeFilter !== 'all') p.type = typeFilter;
    if (accountFilter !== 'all') p.account_id = Number(accountFilter);
    if (hideTransfers) p.include_transfers = false;

    return p;
  }, [
    skip,
    startDateParam,
    endDateParam,
    categoryFilter,
    typeFilter,
    accountFilter,
    hideTransfers,
  ]);

  const { data, isFetching, isError, error, refetch } = useMovements(params, {
    enabled: !dateRangeInverted && timezoneReady,
  });

  const { data: accounts } = useAccounts();

  const { data: categories } = useCategories();

  // Acumula páginas conforme llegan — sincroniza React Query con estado local
  /* eslint-disable react-hooks/set-state-in-effect, react-hooks/exhaustive-deps */
  useEffect(() => {
    if (!data) return;
    setTotal(data.total);
    // Sin repetir ids: la misma página puede llegar dos veces (reintento automático de
    // React Query + "Cargar más" reintentando esa página tras un error, QA Fase 31).
    setAllItems((prev) => {
      if (skip === 0) return data.items;
      // Los ids se repiten entre transacciones y transferencias: la identidad es `kind-id`.
      const cargados = new Set(prev.map((t) => `${t.kind}-${t.id}`));
      return [...prev, ...data.items.filter((t) => !cargados.has(`${t.kind}-${t.id}`))];
    });
  }, [data]);

  // Fase 31 F6: un rango invertido limpia lo que hubiera cargado antes (como
  // al cambiar de filtro) — el área de la lista no debe mostrar ítems de un filtro previo ni
  // el mensaje de "Aún no tienes movimientos", solo el error de campo bajo "Fecha final".
  useEffect(() => {
    if (dateRangeInverted) {
      setSkip(0);
      setAllItems([]);
      setTotal(0);
    }
  }, [dateRangeInverted]);

  // Fase 31 F6 (QA-010): un error al pedir otra página ("Cargar más") no debe borrar lo
  // ya cargado ni tapar los filtros — se avisa con un toast y el botón vuelve a quedar
  // disponible para reintentar. Se dedupe con un ref para no repetir el toast mientras
  // React Query siga reportando el mismo error entre renders.
  const lastLoadMoreErrorRef = useRef<unknown>(null);
  useEffect(() => {
    if (isError && skip > 0 && error !== lastLoadMoreErrorRef.current) {
      lastLoadMoreErrorRef.current = error;
      toast.error(getApiError(error));
    }
    if (!isError) {
      lastLoadMoreErrorRef.current = null;
    }
  }, [isError, error, skip]);

  /* eslint-enable react-hooks/set-state-in-effect, react-hooks/exhaustive-deps */

  const hasMore = total > allItems.length;
  const loadingInitial =
    allItems.length === 0 && (isFetching || !timezoneReady) && !dateRangeInverted;
  const loadingMore = isFetching && allItems.length > 0;
  const initialLoadFailed = isError && allItems.length === 0 && !dateRangeInverted;

  const changePeriod = (preset: DatePreset) => {
    // "Personalizado" parte de las fechas que ya estaban puestas: la lista no cambia hasta editarlas.
    if (preset === 'custom') {
      setFilterParams({ preset: 'custom' });
      return;
    }
    const nextDates = getPresetDates(preset, today);
    rememberPresetDates(preset, nextDates);
    setFilterParams({
      start: nextDates.startDate || null,
      end: nextDates.endDate || null,
      preset: preset === 'all' ? null : preset,
    });
  };

  // El menú queda abierto y se marcan varias seguidas: la selección parte de la URL real y no de
  // `useSearchParams`, que se actualiza después y perdería la anterior. `replaceState` es síncrono
  // y Next lo sincroniza con `useSearchParams`.
  const toggleCategory = (option: string) => {
    const url = new URL(window.location.href);
    const current = normalizeCategoryParam(url.searchParams.get('category') ?? 'all');
    const next = toggleCategoryParam(current, option);
    if (next === 'all') url.searchParams.delete('category');
    else url.searchParams.set('category', next);
    window.history.replaceState(null, '', url);
  };

  const clearFilters = () => {
    setFilterParams({
      start: null,
      end: null,
      category: null,
      type: null,
      account: null,
      preset: null,
      notransfers: null,
    });
  };

  const deleteTransferMutation = useDeleteTransfer();
  const [editingTransfer, setEditingTransfer] = useState<Transfer | null>(null);
  const [isTransferOpen, setIsTransferOpen] = useState(false);

  const deleteMutation = useMutation({
    mutationFn: async (id: number) => {
      await api.delete(`transactions/${id}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.transactions.all() });
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.all() });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.summary() });
      queryClient.invalidateQueries({ queryKey: queryKeys.budgets.progress() });
      queryClient.invalidateQueries({ queryKey: ['analytics-cashflow'] });
      queryClient.invalidateQueries({ queryKey: ['analytics-categories'] });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.categoryBreakdown() });
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.summary() });
      // Fase 36: un gasto enlazado cambia el saldo y los gastos enlazados de algún sobre.
      queryClient.invalidateQueries({ queryKey: queryKeys.funds.all() });
      queryClient.invalidateQueries({ queryKey: queryKeys.funds.details() });
      toast.success('Transacción eliminada');
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  const updateMutation = useMutation({
    mutationFn: async (payload: UpdateTransactionPayload) => {
      const response = await api.put(`transactions/${payload.id}`, payload);
      return response.data as Transaction;
    },
    onSuccess: (updated, variables) => {
      // Antes de invalidar: el nombre del sobre sale del caché de la lista de sobres.
      const fundNotice = fundSpendNotice(
        queryClient,
        updated,
        variables.fund_id,
        editingTransaction
      );
      queryClient.invalidateQueries({ queryKey: queryKeys.transactions.all() });
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.all() });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.summary() });
      queryClient.invalidateQueries({ queryKey: queryKeys.budgets.progress() });
      queryClient.invalidateQueries({ queryKey: ['analytics-cashflow'] });
      queryClient.invalidateQueries({ queryKey: ['analytics-categories'] });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.categoryBreakdown() });
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.summary() });
      // Fase 36: un gasto enlazado cambia el saldo y los gastos enlazados de algún sobre.
      queryClient.invalidateQueries({ queryKey: queryKeys.funds.all() });
      queryClient.invalidateQueries({ queryKey: queryKeys.funds.details() });
      toast.success('Transacción actualizada', { description: fundNotice });
      setIsEditModalOpen(false);
      setEditingTransaction(null);
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  // Fase 50 (D50-18): las filas están memorizadas, así que estos cuatro callbacks tienen que ser
  // estables. `mutate` lo es; el objeto que devuelve `useMutation` cambia en cada render.
  const openEditModal = useCallback((tx: Transaction) => {
    setEditingTransaction(tx);
    setEditSessionKey((prev) => prev + 1);
    setIsEditModalOpen(true);
  }, []);

  const { mutate: deleteTransaction } = deleteMutation;
  const handleDelete = useCallback((id: number) => deleteTransaction(id), [deleteTransaction]);

  const openEditTransfer = useCallback((transfer: Transfer) => {
    setEditingTransfer(transfer);
    setIsTransferOpen(true);
  }, []);

  const { mutate: deleteTransfer } = deleteTransferMutation;
  const handleDeleteTransfer = useCallback(
    (id: number) =>
      deleteTransfer(id, {
        onSuccess: () => toast.success('Transferencia eliminada'),
        onError: (e) => toast.error(getApiError(e)),
      }),
    [deleteTransfer]
  );

  const handleLoadMore = () => {
    // Si falló la página pedida, reintentar esa misma en vez de avanzar `skip`: avanzar
    // saltaría una página entera de movimientos (review de Fase 31, F6).
    if (isError) {
      refetch();
      return;
    }
    setSkip((prev) => prev + PAGE_SIZE);
  };

  // Fase 31 F6 (Q7, QA-010): los filtros se renderizan siempre — solo el área de la lista
  // cambia entre skeleton, error con "Reintentar" y la lista, para que los filtros sigan
  // visibles y usables mientras la app reintenta o mientras el rango está invertido.
  return (
    <div className="relative min-w-0 space-y-6">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-text font-sans text-xl font-bold sm:text-2xl">Transacciones</h1>
          <p className="text-text-muted text-xs sm:text-sm">
            El registro histórico de tus movimientos.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => setIsTransferOpen(true)}>
          <Repeat size={14} aria-hidden="true" />
          Transferir
        </Button>
      </div>

      <TransactionFilters
        datePreset={datePreset}
        startDate={startDate}
        endDate={endDate}
        accountFilter={accountFilter}
        typeFilter={typeFilter}
        categoryFilter={categoryFilter}
        accounts={accounts}
        categories={categories}
        onPeriodChange={changePeriod}
        onStartDateChange={(value) => {
          setFilterParams({ start: value || null, preset: 'custom' });
        }}
        onEndDateChange={(value) => {
          setFilterParams({ end: value || null, preset: 'custom' });
        }}
        onAccountFilterChange={(value) => {
          setAccountFilter(value);
        }}
        onTypeFilterChange={(value) => {
          setTypeFilter(value);
        }}
        onCategoryToggle={(option) => {
          toggleCategory(option);
        }}
        onClearFilters={clearFilters}
        hideTransfers={hideTransfers}
        onHideTransfersChange={(value) => {
          setHideTransfersParam(value ? '1' : '');
        }}
        endDateError={dateRangeInverted ? 'La fecha final es anterior a la inicial' : undefined}
      />

      {dateRangeInverted ? null : loadingInitial ? (
        <Skeleton className="h-96 rounded-3xl" />
      ) : (
        <TransactionList
          items={allItems}
          filtered={
            typeFilter !== 'all' ||
            categoryFilter !== 'all' ||
            accountFilter !== 'all' ||
            datePreset !== 'all' ||
            hideTransfers
          }
          accounts={accounts}
          categories={categories}
          total={total}
          hasMore={hasMore}
          loadingMore={loadingMore}
          onEdit={openEditModal}
          onDelete={handleDelete}
          onEditTransfer={openEditTransfer}
          onDeleteTransfer={handleDeleteTransfer}
          onLoadMore={handleLoadMore}
          isError={initialLoadFailed}
          onRetry={() => refetch()}
        />
      )}

      {isTransferOpen && (
        <TransferModal
          key={editingTransfer?.id ?? 'new'}
          isOpen
          transfer={editingTransfer ?? undefined}
          onClose={() => {
            setIsTransferOpen(false);
            setEditingTransfer(null);
          }}
        />
      )}

      {editingTransaction && (
        <EditTransactionModal
          key={editSessionKey}
          isOpen={isEditModalOpen}
          transaction={editingTransaction}
          accounts={accounts}
          categories={categories}
          isSaving={updateMutation.isPending}
          onClose={() => setIsEditModalOpen(false)}
          onSave={(payload) => updateMutation.mutate(payload)}
        />
      )}
    </div>
  );
}

// Fase 12 §12.1: useSearchParams requiere Suspense (mismo patrón que login/reset-password).
export default function TransactionsPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96 rounded-2xl" />}>
      <TransactionsPageContent />
    </Suspense>
  );
}
