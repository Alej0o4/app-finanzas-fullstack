import { describe, expect, it } from 'vitest';
import { normalizeCategoryParam, selectedCategoryIds, toggleCategoryParam } from './categoryFilter';

describe('normalizeCategoryParam', () => {
  it.each([
    ['all', 'all'],
    ['', 'all'],
    ['3', '3'],
    ['3,7', '3,7'],
    ['3,abc,7,3,', '3,7'],
    ['abc', 'all'],
  ])('%s -> %s', (raw, expected) => expect(normalizeCategoryParam(raw)).toBe(expected));
});

describe('toggleCategoryParam', () => {
  it('agrega, quita y vuelve a todas', () => {
    expect(toggleCategoryParam('all', '3')).toBe('3');
    expect(toggleCategoryParam('3', '7')).toBe('3,7');
    expect(toggleCategoryParam('3,7', '3')).toBe('7');
    expect(toggleCategoryParam('7', '7')).toBe('all');
    expect(toggleCategoryParam('3,7', 'all')).toBe('all');
  });
});

it('selectedCategoryIds', () => {
  expect(selectedCategoryIds('all')).toEqual([]);
  expect(selectedCategoryIds('3,7')).toEqual(['3', '7']);
});
