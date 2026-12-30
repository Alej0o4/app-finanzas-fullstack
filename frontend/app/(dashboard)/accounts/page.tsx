'use client';

import { useState, useMemo, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Wallet, Edit2, Trash2, Star } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import { formatCurrency, getApiError } from '@/lib/utils';
import { validateAmountText } from '@/lib/validateAmount';
import { useConfirmStore } from '@/store/useConfirmStore';
import { useCurrentUser } from '@/lib/hooks/useCurrentUser';
import { useAccounts, useAccountsAvailability } from '@/lib/hooks/useAccounts';
import { invalidateAfterAccountChange } from '@/lib/invalidateAfterRename';
import { queryKeys } from '@/lib/queryKeys';
import AmountInput from '@/components/ui/AmountInput';
import Input from '@/components/ui/Input';
import Select from '@/components/ui/Select';
import ModalShell from '@/components/ui/ModalShell';
import Button from '@/components/ui/Button';
import AccountAvailability, { hasCommitments } from '@/components/accounts/AccountAvailability';
import NetWorthLine from '@/components/cdts/NetWorthLine';
import SummaryCard from '@/components/ui/SummaryCard';
import Skeleton from '@/components/ui/Skeleton';
import QueryErrorState from '@/components/ui/QueryErrorState';
import Link from 'next/link';
import type {
  Account,
  BalanceByCurrency,
  DashboardSummary,
  CreateAccountPayload,
} from '@/types/api';

const accountTypeTranslations: Record<string, string> = {
  cash: 'Efectivo',
  debit: 'Débito',
  credit: 'Crédito',
};

export default function AccountsPage() {
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();

  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [newAccountName, setNewAccountName] = useState('');
  const [newAccountType, setNewAccountType] = useState('cash');
  const [newAccountCurrency, setNewAccountCurrency] = useState('COP');
  const [initialBalance, setInitialBalance] = useState('');

  const [editingAccount, setEditingAccount] = useState<Account | null>(null);
  const [editAccountName, setEditAccountName] = useState('');
  const [editAccountType, setEditAccountType] = useState('cash');
  // Fase 12 §12.8: errores por campo (no globo nativo del navegador) + foco en el primero.
  const [createErrors, setCreateErrors] = useState<{ name?: string; balance?: string }>({});
  const [editErrors, setEditErrors] = useState<{ name?: string }>({});
  const createNameRef = useRef<HTMLInputElement>(null);
  const createBalanceRef = useRef<HTMLInputElement>(null);
  const editNameRef = useRef<HTMLInputElement>(null);

  const {
    data: accounts,
    isPending,
    isLoadingError: isError,
    refetch: refetchAccounts,
  } = useAccounts();

  // Saldo total por moneda de TODAS las cuentas (Fase 11 §11.5): coincide con
  // la suma de las tarjetas listadas debajo.
  const {
    data: balancesSummary,
    isLoading: loadingBalances,
    isLoadingError: balancesError,
    refetch: refetchBalances,
  } = useQuery<BalanceByCurrency[]>({
    queryKey: queryKeys.accounts.summary(),
    queryFn: async () => (await api.get('accounts/summary')).data,
  });

  // Fase 45 (D45-2): patrimonio total, antes en el dashboard. Misma key que el mes en curso de allá.
  const {
    data: monthSummary,
    isLoadingError: monthSummaryError,
    refetch: refetchMonthSummary,
  } = useQuery<DashboardSummary>({
    queryKey: queryKeys.dashboard.summary(),
    queryFn: async () => (await api.get('dashboard/summary')).data,
  });

  // Fase 60: el desglose de cada tarjeta. Si falla, la tarjeta se queda solo con el saldo (D60-13).
  const { data: availability } = useAccountsAvailability();
  const availabilityOf = (accountId: number) =>
    availability?.find((row) => row.account_id === accountId);

  /** Las mismas cifras por moneda, del resumen del dashboard (D60-11). */
  const totalsOf = (currency: string) => {
    if (!monthSummary) return undefined;
    const of = (list: BalanceByCurrency[]) =>
      list.find((row) => row.currency === currency)?.total ?? 0;
    return {
      currency,
      committed: of(monthSummary.committed),
      free_to_spend: of(monthSummary.free_to_spend),
      pending_recurring: of(monthSummary.pending_recurring),
      free_this_month: of(monthSummary.free_this_month),
    };
  };

  const createAccountMutation = useMutation({
    mutationFn: async (newAccount: CreateAccountPayload) => {
      const response = await api.post('accounts/', newAccount);
      return response.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.all() });
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.summary() });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.summary() });
      toast.success('Cuenta creada correctamente');
      setIsCreateModalOpen(false);
      setNewAccountName('');
      setNewAccountType('cash');
      setNewAccountCurrency('COP');
      setInitialBalance('');
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  const updateAccountMutation = useMutation({
    mutationFn: async ({ id, data }: { id: number; data: { name: string; type: string } }) => {
      const response = await api.put(`accounts/${id}`, data);
      return response.data;
    },
    onSuccess: () => {
      void invalidateAfterAccountChange(queryClient);
      toast.success('Cuenta actualizada');
      setEditingAccount(null);
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  const deleteAccountMutation = useMutation({
    mutationFn: async (id: number) => {
      const response = await api.delete(`accounts/${id}`);
      return response.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.all() });
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.summary() });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.summary() });
      toast.success('Cuenta eliminada');
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  const toggleHighlightMutation = useMutation({
    mutationFn: async (id: number) => {
      const response = await api.patch(`accounts/${id}/highlighted`);
      return response.data;
    },
    onSuccess: () => {
      // La estrella solo ordena la lista: no cambia ningún total.
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts.all() });
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();

    const errors: typeof createErrors = {};
    if (!newAccountName.trim()) errors.name = 'Ingresa un nombre para la cuenta.';
    // Fase 31 F2 (Q6, QA-013): el saldo inicial sigue siendo opcional (vacío = 0, como
    // hoy) — `allowEmpty` conserva ese comportamiento; `allowZero` acepta 0 explícito.
    const balanceError = validateAmountText(initialBalance, { allowZero: true, allowEmpty: true });
    if (balanceError) errors.balance = balanceError;
    setCreateErrors(errors);

    if (errors.name) return createNameRef.current?.focus();
    if (errors.balance) return createBalanceRef.current?.focus();

    createAccountMutation.mutate({
      name: newAccountName,
      type: newAccountType as 'cash' | 'debit' | 'credit',
      balance: initialBalance ? Number(initialBalance) : 0,
      currency: newAccountCurrency,
    });
  };

  const handleUpdate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingAccount) return;

    const errors: typeof editErrors = {};
    if (!editAccountName.trim()) errors.name = 'Ingresa un nombre para la cuenta.';
    setEditErrors(errors);
    if (errors.name) return editNameRef.current?.focus();

    updateAccountMutation.mutate({
      id: editingAccount.id,
      data: { name: editAccountName, type: editAccountType },
    });
  };

  const handleDelete = (id: number, name: string) => {
    useConfirmStore
      .getState()
      .confirm(
        `¿Estás seguro de que deseas eliminar la cuenta "${name}"? Esta acción no se puede deshacer.`,
        () => deleteAccountMutation.mutate(id)
      );
  };

  const openEditModal = (account: Account) => {
    setEditAccountName(account.name);
    setEditAccountType(account.type);
    setEditErrors({});
    setEditingAccount(account);
  };

  const sortedAccounts = useMemo(() => {
    if (!accounts) return [];
    const pref = user?.preferred_currency || 'COP';
    return [...accounts].sort((a, b) => {
      if (a.highlighted !== b.highlighted) return a.highlighted ? -1 : 1;
      const aKey = a.currency === pref ? 0 : 1;
      const bKey = b.currency === pref ? 0 : 1;
      return aKey - bKey || a.currency.localeCompare(b.currency);
    });
  }, [accounts, user]);

  // Solo bloquea en la carga de cuentas: el resumen de saldos (accounts/summary, una
  // request separada desde Fase 11 §11.5) se renderiza con su propio skeleton más abajo
  // en vez de retrasar toda la página — antes esta era la única pantalla que esperaba dos
  // round-trips en serie para mostrar cualquier contenido.
  if (isError && !accounts) {
    return (
      <QueryErrorState
        message="No se pudieron cargar tus cuentas. Intenta de nuevo más tarde."
        onRetry={() => refetchAccounts()}
      />
    );
  }
  if (isPending)
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-32 rounded-2xl" />
        ))}
      </div>
    );

  return (
    <div className="relative space-y-6">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-text font-sans text-xl font-bold sm:text-2xl">Tus Cuentas</h1>
          <p className="text-text-muted text-xs sm:text-sm">Gestiona el origen de tus fondos.</p>
        </div>
        <Button
          variant="primary"
          onClick={() => {
            setIsCreateModalOpen(true);
            setCreateErrors({});
          }}
          className="shrink-0"
        >
          <Plus size={18} />
          <span className="hidden sm:inline">Nueva Cuenta</span>
          <span className="sm:hidden">Nueva</span>
        </Button>
      </div>

      {/* Vista secundaria de saldos (Fase 11 §11.5): una card "Balance Total" por moneda,
          mismo patrón visual que usaba el dashboard antes de §11.3. */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {loadingBalances ? (
          <Skeleton className="h-24 rounded-2xl" />
        ) : balancesError ? (
          <QueryErrorState
            message="No se pudieron cargar los saldos de tus cuentas. Intenta de nuevo más tarde."
            onRetry={() => refetchBalances()}
            className="col-span-full"
          />
        ) : balancesSummary && balancesSummary.length > 0 ? (
          balancesSummary.map((b) => {
            const totals = totalsOf(b.currency);
            return (
              <SummaryCard
                key={b.currency}
                label="Balance Total"
                elevated
                secondaryStats={
                  hasCommitments(totals) ? (
                    <AccountAvailability figures={totals} linked className="w-full" />
                  ) : undefined
                }
              >
                <p>{formatCurrency(b.total, b.currency)}</p>
              </SummaryCard>
            );
          })
        ) : (
          <SummaryCard label="Balance Total" elevated>
            <p>{formatCurrency(0, user?.preferred_currency || 'COP')}</p>
          </SummaryCard>
        )}
      </div>

      {monthSummaryError && (
        <QueryErrorState
          message="No se pudo cargar tu patrimonio total."
          onRetry={() => refetchMonthSummary()}
        />
      )}
      {monthSummary && (
        <NetWorthLine
          summary={monthSummary}
          preferredCurrency={user?.preferred_currency || 'COP'}
        />
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        {sortedAccounts.map((account) => (
          <div
            key={account.id}
            className="bg-surface border-border/70 hover:border-primary/30 group relative rounded-2xl border p-4 transition-colors sm:p-5"
          >
            <Link
              href={`/accounts/${account.id}`}
              className="block cursor-pointer transition-transform duration-200 active:scale-[0.99]"
            >
              {/* `pr-24`: el hueco de los tres botones de la esquina. */}
              <div className="mb-4 flex items-start justify-between pr-24">
                <div className="flex min-w-0 items-center space-x-3">
                  <div className="bg-background text-primary shrink-0 rounded-lg p-2">
                    <Wallet size={20} />
                  </div>
                  <div className="min-w-0">
                    <h3 className="text-text font-medium break-words">{account.name}</h3>
                    <p className="text-text-muted text-xs">
                      {accountTypeTranslations[account.type] || account.type}
                    </p>
                  </div>
                </div>
              </div>

              <div className="border-border/40 mt-4 border-t pt-4">
                <p className="text-text font-sans text-xl font-semibold tabular-nums sm:text-2xl">
                  {formatCurrency(account.balance, account.currency)}
                </p>
                <AccountAvailability figures={availabilityOf(account.id)} className="mt-3" />
              </div>
            </Link>

            <div className="bg-surface absolute top-5 right-5 z-10 flex gap-1 rounded-lg pl-2 opacity-100 sm:opacity-0 sm:transition-opacity sm:group-hover:opacity-100">
              <button
                onClick={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  toggleHighlightMutation.mutate(account.id);
                }}
                className={`p-1 transition-colors active:scale-95 ${
                  account.highlighted
                    ? 'text-yellow-400 hover:text-yellow-300'
                    : 'text-text-muted hover:text-yellow-400'
                }`}
                title={account.highlighted ? 'Quitar de destacadas' : 'Marcar como destacada'}
                aria-label={account.highlighted ? 'Quitar de destacadas' : 'Marcar como destacada'}
              >
                <Star size={16} fill={account.highlighted ? 'currentColor' : 'none'} />
              </button>
              <button
                onClick={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  openEditModal(account);
                }}
                className="text-text-muted hover:text-primary p-1 transition-colors active:scale-95"
                title="Editar cuenta"
                aria-label="Editar cuenta"
              >
                <Edit2 size={16} />
              </button>
              <button
                onClick={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  handleDelete(account.id, account.name);
                }}
                className="text-text-muted hover:text-danger p-1 transition-colors active:scale-95"
                title="Eliminar cuenta"
                aria-label="Eliminar cuenta"
              >
                <Trash2 size={16} />
              </button>
            </div>
          </div>
        ))}
      </div>

      <ModalShell
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        title="Añadir nueva cuenta"
      >
        <form onSubmit={handleCreate} className="space-y-4" noValidate>
          <Input
            ref={createNameRef}
            label="Nombre"
            required
            value={newAccountName}
            onChange={(e) => setNewAccountName(e.target.value)}
            error={createErrors.name}
            className="bg-background"
          />

          <Select
            label="Tipo"
            value={newAccountType}
            onChange={(e) => setNewAccountType(e.target.value)}
            className="bg-background"
          >
            <option value="cash">Efectivo</option>
            <option value="debit">Débito</option>
            <option value="credit">Crédito</option>
          </Select>

          <Select
            label="Moneda"
            value={newAccountCurrency}
            onChange={(e) => setNewAccountCurrency(e.target.value)}
            className="bg-background"
          >
            <option value="COP">COP</option>
            <option value="USD">USD</option>
            <option value="EUR">EUR</option>
          </Select>

          <AmountInput
            ref={createBalanceRef}
            label="Saldo Inicial"
            required
            value={initialBalance}
            currency={newAccountCurrency}
            onChange={setInitialBalance}
            error={createErrors.balance}
            className="bg-background"
            placeholder="0"
          />

          <div className="mt-6 flex gap-3">
            <Button
              type="button"
              variant="ghost"
              onClick={() => setIsCreateModalOpen(false)}
              className="flex-1"
            >
              Cancelar
            </Button>
            <Button
              type="submit"
              variant="primary"
              loading={createAccountMutation.isPending}
              className="flex-1"
            >
              Guardar
            </Button>
          </div>
        </form>
      </ModalShell>

      <ModalShell
        isOpen={!!editingAccount}
        onClose={() => setEditingAccount(null)}
        title="Editar cuenta"
      >
        {editingAccount && (
          <form onSubmit={handleUpdate} className="space-y-4" noValidate>
            <Input
              ref={editNameRef}
              label="Nombre"
              required
              value={editAccountName}
              onChange={(e) => setEditAccountName(e.target.value)}
              error={editErrors.name}
              className="bg-background"
            />

            <Select
              label="Tipo"
              value={editAccountType}
              onChange={(e) => setEditAccountType(e.target.value)}
              className="bg-background"
            >
              <option value="cash">Efectivo</option>
              <option value="debit">Débito</option>
              <option value="credit">Crédito</option>
            </Select>

            <div className="bg-surface-elevated/70 border-border/50 mt-4 rounded-xl border p-3">
              <p className="text-text-muted text-center text-xs">
                El saldo no se puede editar manualmente. Modifícalo a través de las transacciones.
              </p>
            </div>

            <div className="mt-6 flex gap-3">
              <Button
                type="button"
                variant="ghost"
                onClick={() => setEditingAccount(null)}
                className="flex-1"
              >
                Cancelar
              </Button>
              <Button
                type="submit"
                variant="primary"
                loading={updateAccountMutation.isPending}
                className="flex-1"
              >
                Actualizar
              </Button>
            </div>
          </form>
        )}
      </ModalShell>
    </div>
  );
}
