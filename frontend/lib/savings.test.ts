import { describe, expect, it } from 'vitest';
import { savingsCaption } from './savings';

describe('savingsCaption', () => {
  it('dice cuánto se ahorró, con coma decimal', () => {
    expect(savingsCaption(23)).toBe('Ahorraste el 23 % de tus ingresos');
    expect(savingsCaption(66.7)).toBe('Ahorraste el 66,7 % de tus ingresos');
  });

  it('dice cuánto se gastó de más, sin signo', () => {
    expect(savingsCaption(-30)).toBe('Gastaste un 30 % más de lo que ingresaste');
  });

  it('distingue 0 de no tener ingresos', () => {
    expect(savingsCaption(0)).toBe('Gastaste todo lo que ingresaste');
    expect(savingsCaption(null)).toBeUndefined();
    expect(savingsCaption(undefined)).toBeUndefined();
  });
});
