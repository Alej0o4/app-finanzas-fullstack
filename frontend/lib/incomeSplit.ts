const toCents = (value: number | string) => Math.round(Number(value) * 100);

/**
 * Resumen de lo que se está escribiendo en "Reparte este ingreso": cuánto se aparta y cuánto queda.
 * Es ayuda visual del formulario; el backend vuelve a validar la suma. Suma en centavos para no
 * arrastrar error de punto flotante. Los textos no numéricos cuentan como 0.
 */
export function splitTotals(
  income: number | string,
  amounts: string[]
): { assigned: number; left: number } {
  const assigned = amounts.reduce((sum, text) => sum + (toCents(text || 0) || 0), 0);
  return { assigned: assigned / 100, left: (toCents(income) - assigned) / 100 };
}
