/** Frase de la tasa de ahorro (Fases 47 y 49). El porcentaje lo calcula el backend; `null` = sin ingresos. */
export function savingsCaption(rate: number | null | undefined): string | undefined {
  if (rate === null || rate === undefined) return undefined;
  const pct = Math.abs(rate).toLocaleString('es-CO', { maximumFractionDigits: 1 });
  if (rate > 0) return `Ahorraste el ${pct} % de tus ingresos`;
  if (rate < 0) return `Gastaste un ${pct} % más de lo que ingresaste`;
  return 'Gastaste todo lo que ingresaste';
}
