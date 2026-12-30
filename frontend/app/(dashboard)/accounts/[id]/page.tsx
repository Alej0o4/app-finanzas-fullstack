'use client';

import { useParams, useRouter } from 'next/navigation';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Wallet, PieChart, Tags } from 'lucide-react';
import { toast } from 'sonner';
import Link from 'next/link';
import { api } from '@/lib/api';
import { categoryDetailHref, monthOfDay, monthRange } from '@/lib/dateRanges';
import { todayInZone } from '@/lib/dates';
import { useTimezone } from '@/lib/hooks/useTimezone';
import { formatCurrency, getApiError } from '@/lib/utils';
import { queryKeys } from '@/lib/queryKeys';
import QueryErrorState from '@/components/ui/QueryErrorState';
import { useCategories } from '@/lib/hooks/useCategories';
import {
  useDeleteTransaction,
  useMovementPages,
  useUpdateTransaction,
} from '@/lib/hooks/useTransactions';
import { useDeleteTransferWithToast } from '@/lib/hooks/useTransfers';
import { useAccounts, useAccountsAvailability } from '@/lib/hooks/useAccounts';
import EditTransactionModal from '@/components/modals/EditTransactionModal';
import Skeleton from '@/components/ui/Skeleton';
import Button from '@/components/ui/Button';
import TransferModal from '@/components/modals/TransferModal';
import TransactionList from '@/components/transactions/TransactionList';
import EmptyState from '@/components/ui/EmptyState';
import ShowMoreButton from '@/components/ui/ShowMoreButton';
import AccountAvailability from '@/components/accounts/AccountAvailability';
import BudgetRing from '@/components/charts/BudgetRing';
import CategoryBreakdownBars from '@/components/charts/CategoryBreakdownBars';
import AccountMonthlyBalanceCard from '@/components/charts/AccountMonthlyBalanceCard';
import { useMemo, useState } from 'react';
import type {
  Account,
  Transaction,
  Transfer,
  BudgetProgress,
  CategoryDistributionItem,
  AccountMonthlySummary,
} from '@/types/api';
import type { components } from '@/types/generated/api';

type AccountReconcileResponse = components['schemas']['AccountReconcileResponse'];

/** Movimientos a la vista antes de «Ver más» (Fase 60, D60-4). */
const VISIBLE_MOVEMENTS = 5;

export default function AccountDetailPage() {
  const { id } = useParams();
  const router = useRouter();
  const queryClient = useQueryClient();

  // Rango del mes en curso como días `YYYY-MM-DD` (Fase 34 F2/F3): "hoy" en la zona del usuario y
  // `monthRange` de `lib/dateRanges.ts`; el backend interpreta los días en esa misma zona. Hasta
  // que `/users/me` carga (`timezoneReady`) la query que depende del rango no se dispara.
  const { displayTimezone, ready: timezoneReady } = useTimezone();
  const today = todayInZone(displayTimezone);
  const { year, month } = monthOfDay(today);
  const { start_date: monthStartDay, end_date: todayDay } = monthRange(year, month, today);

  const [selectedTransaction, setSelectedTransaction] = useState<Transaction | null>(null);
  // Remonta el modal en cada apertura para que el formulario arranque de la transacción actual.
  const [editSessionKey, setEditSessionKey] = useState(0);

  const {
    data: account,
    isLoading: loadingAccount,
    isLoadingError: accountError,
    refetch: refetchAccount,
  } = useQuery<Account>({
    queryKey: queryKeys.accounts.byId(id as string),
    queryFn: async () => (await api.get(`accounts/${id}`)).data,
  });

  // Los últimos 20 (Fase 31 F10), con las transferencias: también cambian el saldo (QA-062). Mismo feed que
  // `/transactions?account=`, así que el total del enlace de abajo coincide con esa lista.
  const movementsParams = useMemo(() => ({ account_id: Number(id) }), [id]);
  const {
    items: movements,
    total: movementsTotal,
    isLoading: loadingMovements,
    error: movementsError,
    retry: retryMovements,
  } = useMovementPages(movementsParams, { pageCount: 1, pageSize: 20, enabled: true });
  const [editingTransfer, setEditingTransfer] = useState<Transfer | null>(null);

  const [showAllMovements, setShowAllMovements] = useState(false);

  const { data: categories } = useCategories();
  const { data: allAccounts } = useAccounts();
  const {
    data: availability,
    isLoadingError: availabilityError,
    refetch: refetchAvailability,
  } = useAccountsAvailability();

  // ── Fase 17 §17.1: analítica por cuenta ──────────────────────────────────────────────
  // Balance del mes de esta cuenta (GET /accounts/{id}/monthly-summary, Decisión 17.1.4).
  // El valor siempre se calcula del lado del backend — sin estado "sin definir".
  const { data: monthlySummary, isLoading: loadingMonthlySummary } =
    useQuery<AccountMonthlySummary>({
      queryKey: queryKeys.accounts.monthlySummary(id as string),
      queryFn: async () => (await api.get(`accounts/${id}/monthly-summary`)).data,
    });

  // Gastos del mes por categoría restringidos a esta cuenta (Fase 17 §17.1.3). `currency`
  // se pasa EXPLÍCITO junto con `account_id` — el backend no deriva la moneda de la cuenta
  // (son ortogonales); la moneda de una cuenta no tiene por qué coincidir con la preferida.
  const {
    data: categoryBreakdown,
    isLoading: loadingCategoryBreakdown,
    isLoadingError: categoryBreakdownError,
    refetch: refetchCategoryBreakdown,
  } = useQuery<CategoryDistributionItem[]>({
    queryKey: queryKeys.accounts.categoryBreakdown(id as string),
    queryFn: async () =>
      (
        await api.get('dashboard/category-distribution', {
          params: {
            start_date: monthStartDay,
            end_date: todayDay,
            type: 'expense',
            account_id: Number(id),
            currency: account?.currency,
          },
        })
      ).data,
    enabled: !!account && timezoneReady, // necesita account.currency y la zona del usuario
  });

  // Progreso de presupuestos filtrado a la moneda de la cuenta (Decisión 17.1.3/P4: Budget no
  // tiene account_id — "presupuestos de esta cuenta" significa "presupuestos en la moneda de
  // esta cuenta"; el spend de cada fila no se recalcula por cuenta).
  const { data: budgetsProgress, isLoading: loadingBudgets } = useQuery<BudgetProgress[]>({
    queryKey: queryKeys.accounts.budgetsProgress(id as string),
    queryFn: async () =>
      (
        await api.get('dashboard/budgets-progress', {
          params: { currency: account?.currency },
        })
      ).data,
    enabled: !!account,
  });

  const accountOptions: Account[] = allAccounts || (account ? [account] : []);

  const updateMutation = useUpdateTransaction();
  const deleteMutation = useDeleteTransaction();
  const deleteTransfer = useDeleteTransferWithToast();

  // Fase 16 §16.4: recalcula `balance` desde opening_balance + historial de transacciones
  // (POST accounts/{id}/reconcile). El backend aplica la corrección de inmediato y devuelve
  // la discrepancia encontrada — el frontend solo la muestra (Decisión 16.4.2, sin preview).
  const reconcileMutation = useMutation({
    mutationFn: async () => {
      const response = await api.post(`accounts/${id}/reconcile`);
      return response.data as AccountReconcileResponse;
    },
    onSuccess: (data) => {
      const discrepancy = Number(data.discrepancy);
      toast.success(
        discrepancy === 0
          ? 'El saldo está correcto'
          : `Se corrigió una diferencia de ${formatCurrency(discrepancy, account?.currency || 'COP')}`
      );
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.byId(id as string) });
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.all() });
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.summary() });
      // Fase 36: un gasto enlazado cambia el saldo y los gastos enlazados de algún sobre.
      queryClient.invalidateQueries({ queryKey: queryKeys.funds.all() });
      queryClient.invalidateQueries({ queryKey: queryKeys.funds.details() });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.summary() });
      // Fase 17 §17.1: por coherencia se invalidan también las claves propias de la cuenta;
      // el recálculo cambia el saldo, no el balance del mes, pero la invalidación es barata.
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.monthlySummary(id as string) });
      queryClient.invalidateQueries({
        queryKey: queryKeys.accounts.categoryBreakdown(id as string),
      });
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.budgetsProgress(id as string) });
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  const openEditModal = (tx: Transaction) => {
    setSelectedTransaction(tx);
    setEditSessionKey((prev) => prev + 1);
  };

  if (loadingAccount || loadingMovements)
    return (
      <div className="space-y-6">
        <Skeleton className="h-10 w-64 rounded-xl" />
        <Skeleton className="h-40 rounded-2xl" />
        <Skeleton className="h-96 rounded-3xl" />
      </div>
    );
  if (accountError && !account) {
    return (
      <QueryErrorState
        message="No se pudieron cargar tus cuentas. Intenta de nuevo más tarde."
        onRetry={() => refetchAccount()}
        className="col-span-full"
      />
    );
  }
  if (!account)
    return <div className="text-text-muted p-8">No se encontró la cuenta especificada.</div>;

  return (
    <div className="space-y-8">
      <div className="flex items-center space-x-4">
        <button
          onClick={() => router.back()}
          className="bg-surface hover:bg-surface-elevated border-border/70 text-text-muted hover:text-text cursor-pointer rounded-xl border p-2 transition-colors active:scale-95"
          aria-label="Volver"
        >
          <ArrowLeft size={18} />
        </button>
        <div className="min-w-0">
          <div className="text-text-muted flex items-center space-x-2 text-xs tracking-wider uppercase">
            <Wallet size={12} />
            <span>Detalle de cuenta</span>
          </div>
          <h1 className="text-text mt-0.5 font-sans text-2xl font-bold break-words">
            {account.name}
          </h1>
        </div>
      </div>

      <div className="bg-surface border-border/70 max-w-sm rounded-3xl border p-6">
        <p className="text-text-muted text-xs font-medium tracking-wider uppercase">
          Saldo en cuenta
        </p>
        <p className="text-text mt-2 font-sans text-4xl font-bold tabular-nums">
          {formatCurrency(account.balance, account.currency)}
        </p>
        {/* Saldo de apertura (Fase 16 §16.4): ancla para el recálculo, inmutable tras la
            creación de la cuenta — el backend lo entrega y acá solo se muestra. */}
        <p className="text-text-muted mt-1 text-xs">
          Saldo inicial: {formatCurrency(account.opening_balance, account.currency)}
        </p>
        {/* Fase 60 (D60-2): qué parte del saldo está comprometida, con las reglas del dashboard. */}
        <AccountAvailability
          figures={availability?.find((row) => row.account_id === account.id)}
          linked
          className="border-border/50 mt-4 border-t pt-4"
        />
        {availabilityError && (
          <QueryErrorState
            message="No se pudo cargar lo apartado y pendiente de esta cuenta."
            onRetry={() => refetchAvailability()}
          />
        )}
        <Button
          variant="secondary"
          size="sm"
          onClick={() => reconcileMutation.mutate()}
          loading={reconcileMutation.isPending}
          className="mt-4"
        >
          Recalcular saldo
        </Button>
      </div>

      {/* ── Fase 17 §17.1: analítica por cuenta (solo lectura, sin controles de filtro) ── */}

      {/* Balance del mes de esta cuenta (Decisión 17.1.2). El cálculo vive en el backend
          (GET /accounts/{id}/monthly-summary, campo monthly_flow_balance); acá solo se pinta,
          y los Decimal→string se normalizan con Number(...) (Decisión 15.6). Fase 19 §19.2.3:
          ya no se restan income/expense en el cliente. */}
      <AccountMonthlyBalanceCard
        label="Balance del mes"
        balance={Number(monthlySummary?.monthly_flow_balance ?? 0)}
        currency={account.currency}
        isLoading={loadingMonthlySummary}
      />

      {/* Ejecución de Presupuestos — mismo mapeo y estados que dashboard/page.tsx:244-281,
          filtrado a la moneda de esta cuenta (Decisión 17.1.3/P4). `Budget` no tiene
          account_id — el spent de cada fila es el agregado de TODAS las cuentas del
          usuario en esta moneda, no solo el de esta cuenta. El título y la aclaración de
          abajo lo hacen explícito (verificación manual 2026-09-13: sin esto, dos cuentas
          en la misma moneda hacían parecer que el gasto de una "se filtraba" a la otra). */}
      <div>
        <div className="mb-1 flex items-center space-x-2">
          <PieChart className="text-primary" size={20} />
          <h2 className="text-text font-sans text-xl font-bold">
            Presupuestos en {account.currency}
          </h2>
        </div>
        <p className="text-text-muted mb-6 text-xs">
          Suma el gasto de todas tus cuentas en {account.currency}, no solo el de esta cuenta — los
          presupuestos no están atados a una cuenta puntual.
        </p>

        {loadingBudgets ? (
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="flex flex-col items-center gap-3 p-6">
                <Skeleton className="h-24 w-24 rounded-full" />
                <Skeleton className="h-4 w-20" />
                <Skeleton className="h-3 w-16" />
              </div>
            ))}
          </div>
        ) : !budgetsProgress || budgetsProgress.length === 0 ? (
          <EmptyState
            icon={<PieChart size={48} className="opacity-20" />}
            message="Aún no hay datos de progreso."
            description="Asegúrate de tener presupuestos definidos y gastos registrados en este mes."
          />
        ) : (
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
            {budgetsProgress.map((budget, index) => (
              <Link
                key={budget.budget_id || `budget-ring-${index}`}
                href={categoryDetailHref(budget.category_id, { year, month }, budget.currency)}
                className="focus-visible:ring-primary block rounded-2xl transition-transform focus-visible:ring-2 focus-visible:outline-none active:scale-[0.99]"
              >
                <BudgetRing
                  categoryName={budget.category_name}
                  categoryIcon={budget.category_icon}
                  budgetAmount={Number(budget.amount_limit)}
                  spentAmount={Number(budget.spent)}
                  percentage={Number(budget.percentage)}
                  fundCovered={Number(budget.fund_covered)}
                  currency={budget.currency}
                />
              </Link>
            ))}
          </div>
        )}
      </div>

      {/* Gastos por Categoría de esta cuenta (Fase 17 §17.1.3) — la moneda de la cuenta se
          pasa explícita; el dashboard sigue formateando con la preferida global. */}
      <div>
        <div className="mb-6 flex items-center space-x-2">
          <Tags className="text-primary" size={20} />
          <h2 className="text-text font-sans text-xl font-bold">
            Gastos por Categoría de esta cuenta
          </h2>
        </div>

        <CategoryBreakdownBars
          data={categoryBreakdown || []}
          isLoading={loadingCategoryBreakdown}
          currency={account?.currency}
          isError={categoryBreakdownError}
          onRetry={() => refetchCategoryBreakdown()}
        />
      </div>

      <div className="space-y-4">
        <h2 className="text-text font-sans text-lg font-bold">Historial de movimientos</h2>

        <TransactionList
          items={showAllMovements ? movements : movements.slice(0, VISIBLE_MOVEMENTS)}
          accounts={allAccounts}
          categories={categories}
          total={movementsTotal}
          hasMore={false}
          loadingMore={false}
          onEdit={openEditModal}
          onDelete={deleteMutation.mutate}
          onEditTransfer={setEditingTransfer}
          onDeleteTransfer={deleteTransfer}
          onLoadMore={() => {}}
          isError={!!movementsError && movements.length === 0}
          onRetry={retryMovements}
          footer={
            <div className="border-border/40 border-t text-center">
              <ShowMoreButton
                hiddenCount={movements.length - VISIBLE_MOVEMENTS}
                expanded={showAllMovements}
                onToggle={() => setShowAllMovements((prev) => !prev)}
              />
              <Link
                href={`/transactions?account=${id}`}
                className="text-primary hover:text-primary-dark block py-4 text-sm font-medium transition-colors"
              >
                Ver todos los movimientos ({movementsTotal})
              </Link>
            </div>
          }
        />
      </div>

      {editingTransfer && (
        <TransferModal
          key={editingTransfer.id}
          isOpen
          transfer={editingTransfer}
          onClose={() => setEditingTransfer(null)}
        />
      )}

      {selectedTransaction && (
        <EditTransactionModal
          key={editSessionKey}
          isOpen
          transaction={selectedTransaction}
          accounts={accountOptions}
          categories={categories}
          isSaving={updateMutation.isPending}
          onClose={() => setSelectedTransaction(null)}
          onSave={(payload, previous) =>
            updateMutation.mutate(
              { payload, previous },
              { onSuccess: () => setSelectedTransaction(null) }
            )
          }
        />
      )}
    </div>
  );
}
