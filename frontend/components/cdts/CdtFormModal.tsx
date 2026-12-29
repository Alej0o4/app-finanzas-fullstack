'use client';

import { useState } from 'react';
import { toast } from 'sonner';
import ModalShell from '@/components/ui/ModalShell';
import Button from '@/components/ui/Button';
import AmountInput from '@/components/ui/AmountInput';
import Input from '@/components/ui/Input';
import Select from '@/components/ui/Select';
import { useAccounts } from '@/lib/hooks/useAccounts';
import { useCreateCdt, useUpdateCdt } from '@/lib/hooks/useCdts';
import { useTimezone } from '@/lib/hooks/useTimezone';
import { todayInZone } from '@/lib/dates';
import { getApiError } from '@/lib/utils';
import { validateAmountText } from '@/lib/validateAmount';
import type { Cdt, CreateCdtPayload, UpdateCdtPayload } from '@/types/api';

const CURRENCY_OPTIONS = ['COP', 'USD', 'EUR'];
const MAX_TERM_YEARS = 10;

/** `YYYY-MM-DD` más N años. Sirve para comparar: un 29 de febrero sin año bisiesto queda después del
 *  28 y antes del 1 de marzo, igual que el tope del servidor. */
const addYears = (day: string, years: number) =>
  `${String(Number(day.slice(0, 4)) + years).padStart(4, '0')}${day.slice(4)}`;

interface CdtFormModalProps {
  /** CDT vigente a editar; sin él el modal crea uno nuevo. */
  cdt?: Cdt;
  onClose: () => void;
}

type Errors = {
  name?: string;
  principal?: string;
  rate?: string;
  opened?: string;
  maturity?: string;
  form?: string;
};

/** Se monta solo mientras está abierto, así el estado arranca siempre desde el CDT actual. */
export default function CdtFormModal({ cdt, onClose }: CdtFormModalProps) {
  const isEdit = cdt !== undefined;
  const isLinked = Boolean(cdt?.source_account_id);
  const { displayTimezone } = useTimezone();
  const today = todayInZone(displayTimezone);

  const createMutation = useCreateCdt();
  const updateMutation = useUpdateCdt(cdt?.id ?? 0);
  const isPending = createMutation.isPending || updateMutation.isPending;

  const [name, setName] = useState(cdt?.name ?? '');
  const [currency, setCurrency] = useState(cdt?.currency ?? 'COP');
  const [principal, setPrincipal] = useState(cdt ? String(Number(cdt.principal)) : '');
  const [rate, setRate] = useState(cdt ? String(Number(cdt.rate_ea)) : '');
  const [openedOn, setOpenedOn] = useState(cdt?.opened_on ?? today);
  const [maturityOn, setMaturityOn] = useState(cdt?.maturity_on ?? '');
  const [sourceId, setSourceId] = useState(
    cdt?.source_account_id ? String(cdt.source_account_id) : ''
  );
  const [errors, setErrors] = useState<Errors>({});
  const { data: accounts } = useAccounts();
  // Mismo filtro de moneda que el backend (presentación; la validación real es del servidor).
  const sourceOptions = accounts?.filter((a) => a.currency === currency) ?? [];
  const sourceValue = sourceOptions.some((a) => String(a.id) === sourceId) ? sourceId : '';

  const currencyOptions = CURRENCY_OPTIONS.includes(currency)
    ? CURRENCY_OPTIONS
    : [currency, ...CURRENCY_OPTIONS];

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (isPending) return;

    const next: Errors = {};
    const trimmed = name.trim();
    if (!trimmed) next.name = 'Ponle un nombre al CDT.';
    const principalError = validateAmountText(principal);
    if (principalError) next.principal = principalError;
    const rateNumber = Number(rate);
    if (!rate.trim() || !Number.isFinite(rateNumber) || rateNumber <= 0 || rateNumber > 100) {
      next.rate = 'Indica una tasa E.A. mayor que 0 y hasta 100 (ej. 11.5).';
    }
    // Mismos topes que el servidor: `rate_ea` con 4 decimales y plazo de hasta 10 años.
    else if (!/^\d*(\.\d{1,4})?$/.test(rate.trim())) next.rate = 'Usa máximo 4 decimales.';
    if (!openedOn) next.opened = 'Indica la fecha de apertura.';
    if (!maturityOn) next.maturity = 'Indica la fecha de vencimiento.';
    else if (openedOn && maturityOn <= openedOn) {
      next.maturity = 'El vencimiento debe ser posterior a la apertura.';
    } else if (openedOn && maturityOn > addYears(openedOn, MAX_TERM_YEARS)) {
      next.maturity = `El plazo no puede superar ${MAX_TERM_YEARS} años.`;
    }
    setErrors(next);
    if (Object.keys(next).length > 0) return;

    const onError = (error: unknown) => setErrors({ form: getApiError(error) });

    if (isEdit) {
      const payload: UpdateCdtPayload = {};
      if (trimmed !== cdt.name) payload.name = trimmed;
      if (currency !== cdt.currency) payload.currency = currency;
      if (Number(principal) !== Number(cdt.principal)) payload.principal = Number(principal);
      if (rateNumber !== Number(cdt.rate_ea)) payload.rate_ea = rateNumber;
      if (openedOn !== cdt.opened_on) payload.opened_on = openedOn;
      if (maturityOn !== cdt.maturity_on) payload.maturity_on = maturityOn;
      // `null` explícito da 422: solo se manda al elegir una cuenta distinta de la actual.
      if (sourceValue && Number(sourceValue) !== cdt.source_account_id) {
        payload.source_account_id = Number(sourceValue);
      }
      if (Object.keys(payload).length === 0) return onClose();
      updateMutation.mutate(payload, {
        onSuccess: () => {
          toast.success('CDT actualizado');
          onClose();
        },
        onError,
      });
      return;
    }

    const payload: CreateCdtPayload = {
      name: trimmed,
      currency,
      principal: Number(principal),
      rate_ea: rateNumber,
      opened_on: openedOn,
      maturity_on: maturityOn,
      ...(sourceValue ? { source_account_id: Number(sourceValue) } : {}),
    };
    createMutation.mutate(payload, {
      onSuccess: () => {
        toast.success('CDT creado');
        onClose();
      },
      onError,
    });
  };

  return (
    <ModalShell isOpen onClose={onClose} title={isEdit ? 'Editar CDT' : 'Nuevo CDT'}>
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <p className="bg-primary/10 text-text rounded-xl p-2.5 text-xs">
          Si eliges la cuenta de la que sale el capital, se registra una transferencia y el saldo de
          esa cuenta baja. Sin cuenta, el CDT no mueve ningún saldo: ajusta la cuenta a mano para no
          contar el dinero dos veces.
        </p>

        <Input
          label="Nombre"
          value={name}
          maxLength={100}
          onChange={(e) => setName(e.target.value)}
          error={errors.name}
          placeholder="Ej. CDT Bancolombia 12 meses"
          className="bg-background"
        />

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Select
            label="Moneda"
            value={currency}
            onChange={(e) => setCurrency(e.target.value)}
            disabled={isLinked}
            className="bg-background"
          >
            {currencyOptions.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </Select>
          <Input
            label="Tasa E.A. (%)"
            type="number"
            inputMode="decimal"
            min={0}
            max={100}
            step="0.0001"
            value={rate}
            onChange={(e) => setRate(e.target.value)}
            error={errors.rate}
            placeholder="11.5"
            className="bg-background"
          />
        </div>

        {isLinked && (
          <p className="text-text-muted -mt-2 text-xs">
            La moneda no se puede cambiar mientras el CDT esté vinculado a una cuenta de origen.
          </p>
        )}

        <AmountInput
          label={`Capital (${currency})`}
          value={principal}
          currency={currency}
          onChange={setPrincipal}
          error={errors.principal}
          className="bg-background"
        />

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Input
            label="Apertura"
            type="date"
            value={openedOn}
            onChange={(e) => setOpenedOn(e.target.value)}
            error={errors.opened}
            className="bg-background"
          />
          <Input
            label="Vencimiento"
            type="date"
            value={maturityOn}
            onChange={(e) => setMaturityOn(e.target.value)}
            error={errors.maturity}
            className="bg-background"
          />
        </div>

        <div>
          <Select
            label="Cuenta de origen del capital (opcional)"
            value={sourceValue}
            onChange={(e) => setSourceId(e.target.value)}
            className="bg-background"
          >
            <option value="">Ninguna (no mover saldos)</option>
            {sourceOptions.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name} ({a.currency})
              </option>
            ))}
          </Select>
          <p className="text-text-muted mt-1 text-xs">
            Solo cuentas en {currency}, la moneda del CDT.
            {isEdit && ' Cambiar la cuenta ajusta la transferencia ya registrada.'}
          </p>
        </div>

        {errors.form && (
          <p role="alert" className="text-danger text-sm">
            {errors.form}
          </p>
        )}

        <div className="mt-6 flex gap-3">
          <Button type="button" variant="ghost" onClick={onClose} className="flex-1">
            Cancelar
          </Button>
          <Button type="submit" loading={isPending} className="flex-1">
            {isEdit ? 'Guardar' : 'Crear CDT'}
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
