/**
 * `?category=` de `/transactions` (Fase 46, D46-13): ids separados por coma. Los valores que no son
 * ids se descartan; sin ninguno válido es `'all'`. Un enlace viejo con un solo id sigue sirviendo.
 */
export const normalizeCategoryParam = (raw: string): string => {
  const ids = [...new Set(raw.split(',').filter((part) => /^\d+$/.test(part)))];
  return ids.length > 0 ? ids.join(',') : 'all';
};

export const selectedCategoryIds = (param: string): string[] =>
  param === 'all' ? [] : param.split(',');

/** Marca o desmarca una opción del menú; `'all'` borra la selección. */
export const toggleCategoryParam = (param: string, option: string): string => {
  if (option === 'all') return 'all';
  const ids = selectedCategoryIds(param);
  const next = ids.includes(option) ? ids.filter((id) => id !== option) : [...ids, option];
  return next.length > 0 ? next.join(',') : 'all';
};
