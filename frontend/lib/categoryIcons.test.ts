import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { categoryIcons } from './categoryIcons';

const catalogSource = readFileSync(
  fileURLToPath(new URL('../../backend/app/core/default_categories.py', import.meta.url)),
  'utf8'
);
const catalogIcons = [...catalogSource.matchAll(/"icon":\s*"([^"]+)"/g)].map((m) => m[1]);

describe('categoryIcons', () => {
  it('tiene todos los íconos del catálogo del backend', () => {
    // Si el formato del .py cambia y no se extrae nada, el test no debe pasar en vacío.
    expect(catalogIcons.length).toBeGreaterThanOrEqual(20);
    expect(catalogIcons.filter((name) => !categoryIcons.has(name))).toEqual([]);
  });

  it('no resuelve nombres desconocidos ni claves heredadas de Object', () => {
    for (const name of ['NoExiste', 'constructor', 'toString', '__proto__']) {
      expect(categoryIcons.get(name)).toBeUndefined();
    }
  });
});
