'use client';

import { useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import ModalShell from '@/components/ui/ModalShell';
import Button from '@/components/ui/Button';
import AmountInput from '@/components/ui/AmountInput';
import Input from '@/components/ui/Input';
import QueryErrorState from '@/components/ui/QueryErrorState';
import Select from '@/components/ui/Select';
import Skeleton from '@/components/ui/Skeleton';
import PayWithFundSelect from '@/components/funds/PayWithFundSelect';
import { validateAmountText } from '@/lib/validateAmount';
import { getVisibleCategories } from '@/lib/categoryVisibility';
import { dayInZone, todayInZone } from '@/lib/dates';
import { fundUnlinkWarning } from '@/lib/fundUnlinkWarning';
import { useFunds } from '@/lib/hooks/useFunds';
import { useTimezone } from '@/lib/hooks/useTimezone';
import { useTransaction } from '@/lib/hooks/useTransactions';
import { getApiError } from '@/lib/utils';
import { useConfirmStore } from '@/store/useConfirmStore';
import type { Account, Category, Transaction, UpdateTransactionPayload } from '@/types/api';

interface EditTransactionModalProps {
  isOpen: boolean;
  /** Fila de la lista. Solo dice cuál abrir: el formulario arranca de la que se relee. */
  transaction: Transaction;
  accounts?: Account[];
  categories?: Category[];
  isSaving: boolean;
  onClose: () => void;
  /** `previous` es la transacción releída, para el aviso del sobre. */
  onSave: (payload: UpdateTransactionPayload, previous: Transaction) => void;
}

/** La lista puede estar vieja: guardar desde ella pisaría un cambio hecho en otro dispositivo (QA-052). */
export default function EditTransactionModal({
  isOpen,
  transaction,
  ...form
}: EditTransactionModalProps) {
  const { data, isLoadingError, error, refetch } = useTransaction(transaction.id, isOpen);

  return (
    <ModalShell isOpen={isOpen} onClose={form.onClose} title="Editar movimiento">
      {data ? (
        <EditForm transaction={data} {...form} />
      ) : isLoadingError ? (
        <QueryErrorState
          message={getApiError(error, 'No se pudo cargar el movimiento.')}
          onRetry={() => refetch()}
        />
      ) : (
        <Skeleton className="h-96" />
      )}
    </ModalShell>
  );
}

function EditForm({
  transaction,
  accounts,
  categories,
  isSaving,
  onClose,
  onSave,
}: Omit<EditTransactionModalProps, 'isOpen'>) {
  // Fase 54 (D54-3): el rendimiento de un CDT solo admite cambiar descripción y categoría.
  const lockedByCdt = transaction.cdt_id != null;
  const [editDescription, setEditDescription] = useState(transaction.description || '');
  const [editAmount, setEditAmount] = useState(String(transaction.amount));
  const [editType, setEditType] = useState(transaction.type);
  // Fase 34 F4: el campo muestra el día del instante **en la zona del usuario** (`Intl`, nunca
  // `split('T')[0]`, que daría el día UTC). `initialDate` queda fijo para detectar si el usuario
  // cambió la fecha: solo entonces se manda (B9).
  const { displayTimezone } = useTimezone();
  const [initialDate] = useState(
    () =>
      (transaction.date && dayInZone(transaction.date, displayTimezone)) ||
      todayInZone(displayTimezone)
  );
  const [editDate, setEditDate] = useState(initialDate);
  const [editAccountId, setEditAccountId] = useState(String(transaction.account_id));
  const [editCategoryId, setEditCategoryId] = useState(String(transaction.category_id));
  // Fase 36 (D14): sobre enlazado precargado ('' = Ninguno).
  const originalFundId = transaction.fund_id ?? null;
  const [editFundId, setEditFundId] = useState(
    originalFundId === null ? '' : String(originalFundId)
  );
  // Cambiar la cuenta o pasar a ingreso obliga a soltar el sobre (el backend responde 409 si no):
  // se avisa en el formulario y se confirma al guardar. Elegir "Ninguno" a mano no avisa.
  const originalAccountId = String(transaction.account_id);
  const { data: funds } = useFunds({ includeArchived: originalFundId !== null });
  const originalFund = funds?.find((f) => f.id === originalFundId);
  const unlinkWarning =
    originalFundId !== null && (editType === 'income' || editAccountId !== originalAccountId)
      ? fundUnlinkWarning({
          fund: originalFund,
          appliedAmount: Number(transaction.fund_applied_amount ?? 0),
          currency: transaction.currency,
          becomesIncome: editType === 'income',
          nextFundName: funds?.find((f) => String(f.id) === editFundId)?.name,
        })
      : null;

  // Al volver al gasto y la cuenta originales se restaura lo que tenía elegido ahí: el sobre
  // original o, si el usuario lo cambió a mano, su elección.
  const [fundOnOriginalAccount, setFundOnOriginalAccount] = useState(editFundId);
  const syncFund = (nextType: string, nextAccountId: string) =>
    setEditFundId(
      nextType === 'expense' && nextAccountId === originalAccountId ? fundOnOriginalAccount : ''
    );
  const handleFundChange = (fundId: string) => {
    setEditFundId(fundId);
    if (editAccountId === originalAccountId) setFundOnOriginalAccount(fundId);
  };
  // Fase 31 F3 (Q10, QA-009, H13): el toggle arranca activado si la categoría original de
  // la transacción es de la otra naturaleza que su tipo (un reembolso) — así el selector no
  // arranca en "Selecciona…" perdiendo la categoría real. `categories` puede llegar
  // `undefined` en el primer render; el toggle arranca apagado en ese caso, igual que hoy.
  const [showAllCategories, setShowAllCategories] = useState(() => {
    const originalCategory = categories?.find((c) => c.id === transaction.category_id);
    return originalCategory !== undefined && originalCategory.type !== transaction.type;
  });
  // Fase 12 §12.8.3: errores por campo (no globo nativo del navegador) + foco en el primero.
  const [editErrors, setEditErrors] = useState<{
    amount?: string;
    accountId?: string;
    categoryId?: string;
    date?: string;
  }>({});
  const editAmountRef = useRef<HTMLInputElement>(null);
  const editAccountRef = useRef<HTMLSelectElement>(null);
  const editCategoryRef = useRef<HTMLSelectElement>(null);
  const editDateRef = useRef<HTMLInputElement>(null);

  // Fase 31 F3: lo que se ve en el <select> es lo que se envía — regla compartida con
  // TransactionModal. La categoría original de la transacción (`transaction.category_id`)
  // siempre aparece aunque esté oculta, para no arrancar el selector en blanco.
  const displayedCategories = useMemo(
    () => getVisibleCategories(categories, editType, showAllCategories, transaction.category_id),
    [categories, editType, showAllCategories, transaction.category_id]
  );

  // Fase 31 F3 (H13): si al cambiar el tipo o al apagar el toggle la categoría elegida deja
  // de estar entre las opciones visibles, se resetea a "Selecciona…" — mismo mecanismo que
  // TransactionModal, para que el <select> nunca quede con un valor fuera de sus <option>.
  const resetCategoryIfNotVisible = (nextType: 'income' | 'expense', nextShowAll: boolean) => {
    const nextVisible = getVisibleCategories(
      categories,
      nextType,
      nextShowAll,
      transaction.category_id
    );
    setEditCategoryId((current) =>
      current && !nextVisible.some((c) => String(c.id) === current) ? '' : current
    );
  };

  const handleTypeChange = (newType: 'income' | 'expense') => {
    setEditType(newType);
    if (newType !== editType) syncFund(newType, editAccountId);
    resetCategoryIfNotVisible(newType, showAllCategories);
  };

  const handleToggleShowAll = () => {
    const nextShowAll = !showAllCategories;
    setShowAllCategories(nextShowAll);
    resetCategoryIfNotVisible(editType, nextShowAll);
  };

  const handleUpdate = (e: React.FormEvent) => {
    e.preventDefault();

    const errors: typeof editErrors = {};
    const amountError = validateAmountText(editAmount);
    if (amountError) errors.amount = amountError;
    if (!editAccountId) errors.accountId = 'Elige una cuenta.';
    if (!editCategoryId) errors.categoryId = 'Elige una categoría.';
    if (!editDate) errors.date = 'Ingresa una fecha válida.';
    setEditErrors(errors);

    if (errors.amount) return editAmountRef.current?.focus();
    if (errors.accountId) return editAccountRef.current?.focus();
    if (errors.categoryId) return editCategoryRef.current?.focus();
    if (errors.date) return editDateRef.current?.focus();

    // Fase 36 (D6): ausente conserva el enlace, `null` lo quita. Un gasto enlazado que pasa a
    // ingreso, o al que se le quita el sobre, manda `null` explícito; sin enlace previo y sin
    // sobre elegido no se manda la clave.
    const selectedFundId = editType === 'expense' && editFundId ? Number(editFundId) : null;
    const fundPayload =
      selectedFundId !== null
        ? { fund_id: selectedFundId }
        : originalFundId !== null
          ? { fund_id: null }
          : {};

    const payload: UpdateTransactionPayload = {
      id: transaction.id,
      description: editDescription.trim() || null,
      amount: Number(editAmount),
      type: editType as 'income' | 'expense',
      date: editDate !== initialDate ? editDate : undefined,
      account_id: Number(editAccountId),
      category_id: Number(editCategoryId),
      ...fundPayload,
    };
    // Con el sobre archivado no hay nada que confirmar: el backend rechaza el cambio y lo explica.
    if (unlinkWarning && originalFund?.status !== 'archived') {
      useConfirmStore
        .getState()
        .confirm(
          `${unlinkWarning} ¿Guardar el cambio?`,
          () => onSave(payload, transaction),
          'Guardar'
        );
      return;
    }
    onSave(payload, transaction);
  };

  return (
    <form onSubmit={handleUpdate} className="space-y-4" noValidate>
      {lockedByCdt && (
        <p className="bg-primary/10 text-text rounded-xl p-3 text-sm">
          Es el rendimiento de un CDT: solo puedes cambiar la descripción y la categoría. Para lo
          demás, deshaz la redención en{' '}
          <Link
            href="/cdts?redimidos=1"
            replace // ver `useDialogBack`
            className="text-primary font-medium underline underline-offset-2"
          >
            tus CDT
          </Link>
          .
        </p>
      )}
      <div className="flex gap-4">
        <button
          type="button"
          disabled={lockedByCdt}
          onClick={() => handleTypeChange('expense')}
          className={`flex-1 cursor-pointer rounded-xl border py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${editType === 'expense' ? 'bg-background border-border text-text' : 'text-text-muted hover:text-text border-transparent'}`}
        >
          Gasto
        </button>
        <button
          type="button"
          disabled={lockedByCdt}
          onClick={() => handleTypeChange('income')}
          className={`flex-1 cursor-pointer rounded-xl border py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${editType === 'income' ? 'bg-primary/10 border-primary/20 text-primary' : 'text-text-muted hover:text-text border-transparent'}`}
        >
          Ingreso
        </button>
      </div>

      <AmountInput
        ref={editAmountRef}
        label="Valor"
        required
        value={editAmount}
        disabled={lockedByCdt}
        currency={accounts?.find((a) => String(a.id) === editAccountId)?.currency}
        onChange={setEditAmount}
        error={editErrors.amount}
        className="bg-background"
      />

      <Input
        label="Descripción"
        type="text"
        value={editDescription}
        onChange={(e) => setEditDescription(e.target.value)}
        className="bg-background"
        placeholder="Opcional"
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Select
          ref={editAccountRef}
          label="Cuenta"
          required
          value={editAccountId}
          disabled={lockedByCdt}
          onChange={(e) => {
            setEditAccountId(e.target.value);
            syncFund(editType, e.target.value);
          }}
          error={editErrors.accountId}
          className="bg-background appearance-none"
        >
          <option value="" disabled>
            Selecciona...
          </option>
          {accounts?.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </Select>
        <div>
          <Select
            ref={editCategoryRef}
            label="Categoría"
            required
            value={editCategoryId}
            onChange={(e) => setEditCategoryId(e.target.value)}
            error={editErrors.categoryId}
            className="bg-background appearance-none"
          >
            <option value="" disabled>
              Selecciona...
            </option>
            {displayedCategories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
                {showAllCategories ? ` (${c.type === 'income' ? 'Ingreso' : 'Gasto'})` : ''}
              </option>
            ))}
          </Select>
          <button
            type="button"
            onClick={handleToggleShowAll}
            className="text-primary/70 hover:text-primary mt-1 text-xs transition-colors"
          >
            {showAllCategories ? '← Solo del tipo' : '+ Mostrar todas las categorías'}
          </button>
        </div>
      </div>

      {editType === 'expense' && (
        <PayWithFundSelect
          accountId={editAccountId}
          value={editFundId}
          onChange={handleFundChange}
          linkedFundId={originalFundId}
        />
      )}

      {/* Región viva siempre montada: si se monta ya con texto, el lector no la anuncia. */}
      <div role="status" className="mb-0!">
        {unlinkWarning && (
          <p className="border-warning/30 bg-warning/10 text-text mb-4 rounded-xl border p-3 text-sm">
            {unlinkWarning}
          </p>
        )}
      </div>

      <Input
        ref={editDateRef}
        label="Fecha"
        type="date"
        required
        value={editDate}
        disabled={lockedByCdt}
        onChange={(e) => setEditDate(e.target.value)}
        error={editErrors.date}
        className="bg-background"
      />

      <div className="mt-6 flex gap-3">
        <Button type="button" variant="ghost" onClick={onClose} className="flex-1">
          Cancelar
        </Button>
        <Button type="submit" variant="primary" loading={isSaving} className="flex-1">
          Guardar
        </Button>
      </div>
    </form>
  );
}
