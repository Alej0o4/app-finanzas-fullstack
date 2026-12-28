// INP y tiempos percibidos por flujo. Red + CPU limitadas. R repeticiones, contexto nuevo cada una.
import { launch, ctx, throttle, settle, med, max, T } from './lib.mjs'; import fs from 'fs';
const n = 10000, R = +(process.argv[2] ?? 5), only = process.argv[3], res = {}, errs = new Set();
const b = await launch(n), U = 'https://oikos.test';
const rec = (k, v) => (res[k] ??= []).push(v);
const flush = async (p, name) => { await p.waitForTimeout(400); const ev = await p.evaluate(() => { const e = window.__m.ev.splice(0); return e; }); const by = {}; for (const e of ev) if (!by[e[0]] || e[2] > by[e[0]][2]) by[e[0]] = e; const top = Object.values(by).sort((a, b) => b[2] - a[2])[0]; rec('INP ' + name, top?.[2] ?? 8); if (top) rec('  proc ' + name, top[4]); };
const open = async (path, o) => { const c = await ctx(b, n, o); const p = await c.newPage(); p.on('console', (m) => m.type() === 'error' && errs.add(path + ' ' + m.text().slice(0, 150))); p.on('pageerror', (e) => errs.add(path + ' PAGEERROR ' + e.message)); await throttle(p); await p.goto(U + path, { timeout: 90000 }); await settle(p, 800); await p.evaluate(() => (window.__m.ev.length = 0)); return [c, p]; };
const time = async (k, act, until) => { const t = Date.now(); await act(); await until(); rec(k, Date.now() - t); };
const flows = {
  async gasto() {
    const [c, p] = await open('/');
    await p.getByLabel('Registrar movimiento').tap(); await flush(p, 'abrir FAB');
    await time('ms gasto rápido: formulario con categorías', () => p.getByText('Gasto rápido').first().tap(), () => p.locator('form label:has(input[name=category])').first().waitFor()); await flush(p, 'abrir gasto rápido');
    await p.getByLabel('Valor').pressSequentially('12500', { delay: 120 }); await flush(p, 'teclear monto');
    await p.locator('form label:has(input[name=category])').nth(2).tap(); await flush(p, 'elegir categoría');
    let post; p.on('response', (r) => { if (r.request().method() === 'POST' && r.url().includes('transactions/')) post = Date.now(); });
    const t = Date.now(); await p.getByRole('button', { name: 'Registrar', exact: true }).tap(); await p.getByText('Gasto registrado').waitFor({ timeout: 30000 });
    rec('ms gasto rápido: Registrar → confirmación', Date.now() - t); rec('ms   de eso, POST', post - t); await flush(p, 'Registrar'); await c.close();
  },
  async mes() {
    const [c, p] = await open('/');
    await time('ms cambiar de mes → datos', () => p.locator('#main-content button[aria-label*="anterior" i]').first().tap(), async () => { await p.waitForResponse((r) => r.url().includes('dashboard/summary')); await p.waitForFunction(() => !document.querySelector('#main-content .animate-pulse')); }); await flush(p, 'cambiar mes');
    await time('ms dashboard → transacciones', async () => { await p.locator('button.fixed[aria-label="Abrir menú"]').tap(); await p.locator('aside a[href="/transactions"]').tap(); }, async () => { await p.waitForResponse((r) => r.url().includes('movements/')); await p.waitForTimeout(50); }); await flush(p, 'menú y navegar'); await c.close();
  },
  async lista() {
    const [c, p] = await open('/transactions'); const more = p.getByRole('button', { name: /Cargar más/ });
    for (let i = 0; i < 5; i++) { await Promise.all([p.waitForResponse((r) => r.url().includes('movements/')), more.tap()]); await p.waitForTimeout(500); }
    await flush(p, 'cargar más (hasta 120 filas)');
    await p.locator('[role=group][aria-label=Filtros] button').first().tap(); await flush(p, 'abrir filtro con 120 filas'); await c.close();
  },
  async analitica() {
    const [c, p] = await open('/analytics');
    await time('ms analítica: Año → datos', () => p.locator('#main-content').getByText('Este año', { exact: true }).first().tap(), async () => { await p.waitForResponse((r) => r.url().includes('category-distribution')); await p.waitForTimeout(200); }); await flush(p, 'analítica: cambiar a Año'); await c.close();
  },
  async presupuesto() {
    const [c, p] = await open('/budgets');
    await p.getByRole('button', { name: /presupuesto/i }).first().tap(); await flush(p, 'abrir modal presupuesto'); await c.close();
  },
  async campana() {
    const [c, p] = await open('/'); await p.locator('button.fixed[aria-label="Abrir menú"]').tap(); await p.waitForTimeout(500); await p.evaluate(() => (window.__m.ev.length = 0));
    await p.locator('aside button[aria-label*="otificaciones" i], aside button[aria-label*="avisos" i]').first().tap(); await flush(p, 'abrir avisos (resumen semanal)'); await c.close();
  },
};
for (const [k, f] of Object.entries(flows)) { if (only && !only.split(',').includes(k)) continue; for (let i = 0; i < R; i++) try { await f(); } catch (e) { console.log('FALLO', k, i, e.message.split('\n').slice(0, 3).join(' | ')); } }
await b.close();
for (const [k, v] of Object.entries(res)) console.log(k.padEnd(48), 'mediana', med(v), 'peor', max(v), 'n', v.length);
console.log('errores consola', [...errs]); const f = `${T}/interact.json`; fs.writeFileSync(f, JSON.stringify({ ...(fs.existsSync(f) ? JSON.parse(fs.readFileSync(f)) : {}), ...res }));
