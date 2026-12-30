// @vitest-environment jsdom
import { useState } from 'react';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it } from 'vitest';
import AmountInput from './AmountInput';

afterEach(cleanup);

function Campo() {
  const [value, setValue] = useState('');
  return (
    <>
      <AmountInput label="Monto" value={value} onChange={setValue} />
      <output>{value}</output>
      <button onClick={() => setValue('1.5')}>Desde afuera</button>
    </>
  );
}

function montar() {
  render(<Campo />);
  const campo = screen.getByLabelText('Monto') as HTMLInputElement;
  return {
    user: userEvent.setup(),
    campo,
    estado: () => [campo.value, screen.getByRole('status').textContent],
  };
}

describe('AmountInput: recuerda qué separador se tecleó (Fase 55)', () => {
  it('con punto, el tercer dígito lo pasa a miles y el campo lo muestra al instante', async () => {
    const { user, campo, estado } = montar();
    await user.type(campo, '1.50');
    expect(estado()).toEqual(['1,50', '1.50']);
    await user.type(campo, '0');
    expect(estado()).toEqual(['1.500', '1500']);
    await user.type(campo, '.000');
    expect(estado()).toEqual(['1.500.000', '1500000']);
  });

  it('con coma sigue siendo decimal', async () => {
    const { user, campo, estado } = montar();
    await user.type(campo, '1,500');
    expect(estado()).toEqual(['1,50', '1.50']);
  });

  it('al vaciar el campo se olvida del punto', async () => {
    const { user, campo, estado } = montar();
    await user.type(campo, '1.5');
    await user.clear(campo);
    await user.type(campo, '1,500');
    expect(estado()).toEqual(['1,50', '1.50']);
  });

  it('un valor puesto desde afuera no arrastra el punto tecleado antes', async () => {
    const { user, campo, estado } = montar();
    await user.type(campo, '2.7');
    await user.click(screen.getByRole('button'));
    await user.type(campo, '00');
    expect(estado()).toEqual(['1,50', '1.50']);
  });

  it('pegar un monto que cierra una frase no lo multiplica por 100 (QA-059)', async () => {
    const { user, campo, estado } = montar();
    await user.click(campo);
    await user.paste('$50.000,00.');
    expect(estado()).toEqual(['50.000,00', '50000.00']);
  });
});
