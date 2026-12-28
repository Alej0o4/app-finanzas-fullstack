'use client';

import { useMemo, useRef, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ChevronDown } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';
import { useAccounts } from '@/lib/hooks/useAccounts';
import { useCategories } from '@/lib/hooks/useCategories';
import { getApiError } from '@/lib/utils';
import { validateAmountText } from '@/lib/validateAmount';
import Button from '@/components/ui/Button';
import AmountInput from '@/components/ui/AmountInput';
import Input from '@/components/ui/Input';
import Select from '@/components/ui/Select';
import Skeleton, { FieldSkeleton } from '@/components/ui/Skeleton';
import PayWithFundSelect from '@/components/funds/PayWithFundSelect';
import { fundSpendNotice } from '@/lib/fundSpendNotice';
import { useIncomeSplitStore } from '@/store/useIncomeSplitStore';
import CategoryIcon from '@/components/ui/CategoryIcon';
import type { Account, CreateTransactionPayload, Transaction } from '@/types/api';

type PaymentMethod = 'cash' | 'card' | 'transfer';

interface TransactionCaptureFormProps {
  onSuccess: () => void;
  defaultType?: 'income' | 'expense';
  /** Opcional: notifica cambios de tipo (el modal lo usa para el título dinámico). */
  onTypeChange?: (type: 'income' | 'expense') => void;
}

// El método de pago se hereda del tipo de cuenta elegida — antes era un selector manual
// independiente que permitía combinaciones sin sentido (ej. cuenta "crédito" + "efectivo").
const accountTypeToPaymentMethod: Record<Account['type'], PaymentMethod> = {
  cash: 'cash',
  debit: 'card',
  credit: 'card',
};

export default function TransactionCaptureForm({
  onSuccess,
  defaultType = 'expense',
  onTypeChange,
}: TransactionCaptureFormProps) {
  const queryClient = useQueryClient();

  const [amount, setAmount] = useState('');
  const [type, setType] = useState<'income' | 'expense'>(defaultType);
  const [accountId, setAccountId] = useState('');
  const [categoryId, setCategoryId] = useState('');
  // Fase 36 (D14): sobre con el que se paga el gasto ('' = Ninguno).
  const [fundId, setFundId] = useState('');
  const [description, setDescription] = useState('');
  const [idempotencyKey, setIdempotencyKey] = useState(() => crypto.randomUUID());

  const amountRef = useRef<HTMLInputElement>(null);
  const categoryFieldsetRef = useRef<HTMLFieldSetElement>(null);
  // Fase 12 §12.8: errores por campo (no globo nativo del navegador) + foco en el primero.
  const [fieldErrors, setFieldErrors] = useState<{ amount?: string; category?: string }>({});

  const { data: accounts, isLoading: loadingAccounts } = useAccounts();

  const {
    data: categories,
    isLoading: loadingCategories,
    isError: categoriesError,
  } = useCategories();

  const filteredCategories = useMemo(
    () => categories?.filter((c) => c.type === type && !c.is_hidden) || [],
    [categories, type]
  );

  const effectiveAccountId = accountId || (accounts?.length ? String(accounts[0].id) : '');

  const createMutation = useMutation({
    mutationFn: async (newTx: CreateTransactionPayload) => {
      const response = await api.post('transactions/', newTx, {
        headers: { 'Idempotency-Key': idempotencyKey },
      });
      return response.data as Transaction;
    },
    // Sin `await`: la confirmación no espera a que se recarguen las cifras (D50-12). Las
    // invalidaciones van primero para que salgan aunque falle algo de lo que sigue, y estos
    // callbacks son los de `useMutation`, que corren aunque el formulario ya se haya desmontado.
    onSuccess: (created, variables) => {
      // Antes de invalidar: el nombre del sobre sale del caché de la lista de sobres.
      const fundNotice = fundSpendNotice(queryClient, created, variables.fund_id);
      for (const queryKey of [
        queryKeys.transactions.all(),
        queryKeys.accounts.all(),
        queryKeys.dashboard.summary(),
        queryKeys.budgets.progress(),
        ['analytics-cashflow'],
        ['analytics-categories'],
        queryKeys.dashboard.categoryBreakdown(),
        queryKeys.accounts.summary(),
        // Fase 36: un gasto enlazado cambia el saldo y los gastos enlazados de algún sobre.
        queryKeys.funds.all(),
        queryKeys.funds.details(),
      ]) {
        void queryClient.invalidateQueries({ queryKey });
      }

      toast.success(type === 'expense' ? 'Gasto registrado' : 'Ingreso registrado', {
        description: fundNotice,
      });

      setAmount('');
      setCategoryId('');
      setFundId('');
      setDescription('');
      setIdempotencyKey(crypto.randomUUID());
      onSuccess();
      if (created.type === 'income') useIncomeSplitStore.getState().offer(created.id);
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();

    const errors: typeof fieldErrors = {};
    // Fase 31 F2 (Q6, QA-013): valida el texto (decimales/dígitos exactos), no solo
    // `Number(amount) <= 0` — antes un monto con 13 dígitos enteros o 3+ decimales pasaba
    // el chequeo del cliente y volvía como un 422 sin campo señalado.
    const amountValidationError = validateAmountText(amount);
    if (amountValidationError) errors.amount = amountValidationError;
    if (!categoryId) errors.category = 'Elige una categoría.';
    setFieldErrors(errors);

    if (errors.amount) return amountRef.current?.focus();
    if (errors.category) return categoryFieldsetRef.current?.focus();

    if (!effectiveAccountId) {
      // Sin cuentas en la app no hay dónde registrar el monto — no es un error de un campo.
      toast.error('No tienes una cuenta disponible');
      return;
    }

    const selectedAccount = accounts?.find((a) => String(a.id) === effectiveAccountId);
    const paymentMethod = selectedAccount
      ? accountTypeToPaymentMethod[selectedAccount.type]
      : 'cash';

    createMutation.mutate({
      description: description.trim() || null,
      amount: Number(amount),
      type,
      account_id: Number(effectiveAccountId),
      category_id: Number(categoryId),
      payment_method: paymentMethod,
      ...(type === 'expense' && fundId ? { fund_id: Number(fundId) } : {}),
    });
  };

  const handleTypeChange = (newType: 'income' | 'expense') => {
    setType(newType);
    setCategoryId('');
    setFundId('');
    setFieldErrors((prev) => ({ ...prev, category: undefined }));
    onTypeChange?.(newType);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => handleTypeChange('expense')}
          className={`flex-1 cursor-pointer rounded-xl border py-2 text-sm font-medium transition-colors ${
            type === 'expense'
              ? 'bg-background border-border text-text'
              : 'text-text-muted hover:text-text border-transparent'
          }`}
        >
          Gasto
        </button>
        <button
          type="button"
          onClick={() => handleTypeChange('income')}
          className={`flex-1 cursor-pointer rounded-xl border py-2 text-sm font-medium transition-colors ${
            type === 'income'
              ? 'bg-primary/10 border-primary/20 text-primary'
              : 'text-text-muted hover:text-text border-transparent'
          }`}
        >
          Ingreso
        </button>
      </div>

      <AmountInput
        ref={amountRef}
        label="Valor"
        autoFocus
        value={amount}
        currency={accounts?.find((a) => String(a.id) === effectiveAccountId)?.currency}
        onChange={setAmount}
        error={fieldErrors.amount}
        className="bg-background"
        placeholder="0"
      />

      {loadingAccounts && <FieldSkeleton />}
      {accounts && accounts.length > 1 && (
        <Select
          label="Cuenta"
          value={effectiveAccountId}
          onChange={(event) => {
            setAccountId(event.target.value);
            setFundId('');
          }}
          className="bg-background"
        >
          <option value="" disabled>
            Selecciona...
          </option>
          {accounts.map((account) => (
            <option key={account.id} value={account.id}>
              {account.name} ({account.currency})
            </option>
          ))}
        </Select>
      )}

      {type === 'expense' && (
        <PayWithFundSelect
          accountId={effectiveAccountId}
          value={fundId}
          onChange={setFundId}
          placeholder={{ accountsLoading: loadingAccounts }}
        />
      )}

      <fieldset ref={categoryFieldsetRef} tabIndex={-1}>
        <legend className="sr-only">Categoría</legend>
        <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
          {loadingCategories &&
            Array.from({ length: 12 }).map((_, i) => (
              <Skeleton key={i} className="h-[62px] sm:h-[70px]" />
            ))}
          {filteredCategories.map((category) => (
            <label key={category.id} className="min-w-0 cursor-pointer">
              <input
                type="radio"
                name="category"
                value={category.id}
                checked={categoryId === String(category.id)}
                onChange={() => setCategoryId(String(category.id))}
                className="peer sr-only"
              />
              <div className="peer-checked:border-primary peer-checked:bg-primary/10 peer-focus-visible:ring-primary/50 border-border/70 flex flex-col items-center gap-1 rounded-xl border p-2 transition-colors peer-focus-visible:ring-2 sm:p-3">
                <CategoryIcon icon={category.icon} size={22} />
                <span className="max-w-full text-center text-xs break-words hyphens-auto">
                  {category.name}
                </span>
              </div>
            </label>
          ))}
        </div>
        {loadingCategories && <p className="sr-only">Cargando categorías…</p>}
        {!loadingCategories && filteredCategories.length === 0 && (
          <p className="text-text-muted mt-2 text-sm">
            {categoriesError && !categories
              ? 'No se pudieron cargar las categorías.'
              : 'No hay categorías para este tipo.'}
          </p>
        )}
        {fieldErrors.category && <p className="text-danger mt-2 text-xs">{fieldErrors.category}</p>}
      </fieldset>

      <details className="group">
        <summary className="text-text-muted hover:text-text flex cursor-pointer list-none items-center gap-1 text-sm font-medium transition-colors [&::-webkit-details-marker]:hidden">
          Más opciones
          <ChevronDown className="h-4 w-4 transition-transform group-open:rotate-180" />
        </summary>
        <div className="mt-4 space-y-4">
          <Input
            label="Descripción"
            type="text"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            className="bg-background"
            placeholder="Opcional"
          />
        </div>
      </details>

      <div className="flex gap-3 pt-2">
        <Button type="button" variant="ghost" onClick={onSuccess} className="flex-1">
          Cancelar
        </Button>
        <Button
          type="submit"
          variant="primary"
          loading={createMutation.isPending}
          className="flex-1"
        >
          Registrar
        </Button>
      </div>
    </form>
  );
}
