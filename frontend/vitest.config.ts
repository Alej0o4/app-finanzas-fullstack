import { defineConfig } from 'vitest/config';
import path from 'node:path';

export default defineConfig({
  test: {
    // Los tests de componentes piden jsdom con `// @vitest-environment jsdom` en su primera línea.
    environment: 'node',
    include: ['lib/**/*.test.{ts,tsx}', 'components/**/*.test.tsx'],
  },
  // `tsconfig.json` deja el JSX sin compilar (lo hace Next); aquí sí hay que compilarlo.
  oxc: { jsx: { runtime: 'automatic' } },
  resolve: { alias: { '@': path.resolve(__dirname) } },
});
