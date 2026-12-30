// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Fund } from '@/types/api';

import { FundStatusChip } from './fundPresentation';
import FundProgress from './FundProgress';

vi.mock('@/lib/hooks/useTimezone', () => ({
  useTimezone: () => ({ displayTimezone: 'America/Bogota' }),
}));

afterEach(cleanup);

/** Sobre en 0 con gastos: que esté pagado lo dice solo `is_paid` (Fase 56, D56-12). */
const fund = {
  id: 1,
  status: 'active',
  kind: 'goal',
  currency: 'COP',
  balance: '0.00',
  target_amount: '1200000.00',
  progress_pct: 0,
  remaining: '1200000.00',
  months_remaining: 4,
  required_contribution: '300000.00',
  next_month_contribution: '400000.00',
  pace: 'behind',
  backing_shortfall: '0.00',
  linked_expenses_count: 1,
  linked_expenses_total: '100000.00',
} as unknown as Fund;

describe('estado "Pagado" de un sobre', () => {
  it('con is_paid muestra "Pagado" y no pide aporte', () => {
    render(
      <>
        <FundStatusChip fund={{ ...fund, is_paid: true }} />
        <FundProgress fund={{ ...fund, is_paid: true }} />
      </>
    );
    expect(screen.queryByText('Pagado')).not.toBeNull();
    expect(screen.queryByText(/Aporta/)).toBeNull();
  });

  it('tras un anticipo sigue pendiente y pide la cuota', () => {
    render(
      <>
        <FundStatusChip fund={{ ...fund, is_paid: false }} />
        <FundProgress fund={{ ...fund, is_paid: false }} />
      </>
    );
    expect(screen.queryByText('Pagado')).toBeNull();
    expect(screen.queryByText(/Aporta/)).not.toBeNull();
  });
});
