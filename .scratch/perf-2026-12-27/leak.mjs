// Fugas: 40 ciclos de navegación entre 5 rutas y 60 aperturas de modal; heap tras GC forzado, nodos y listeners. Sin limitar red/CPU.
import { launch, ctx, settle } from './lib.mjs';
const b = await launch(10000), c = await ctx(b, 10000), p = await c.newPage(), s = await c.newCDPSession(p); const errs = new Set(); p.on('console', (m) => ['error', 'warning'].includes(m.type()) && errs.add(m.text().slice(0, 200))); p.on('pageerror', (e) => errs.add('PAGEERROR ' + e.message));
await p.goto('https://oikos.test/'); await settle(p, 500); await s.send('Performance.enable'); await s.send('HeapProfiler.enable');
const snap = async (l) => { for (let i = 0; i < 3; i++) await s.send('HeapProfiler.collectGarbage'); await p.waitForTimeout(200); const m = Object.fromEntries((await s.send('Performance.getMetrics')).metrics.map((x) => [x.name, x.value])); console.log(l.padEnd(24), (m.JSHeapUsedSize / 1048576).toFixed(1) + ' MB', 'nodos', m.Nodes, 'listeners', m.JSEventListeners); };
await snap('inicio');
for (let i = 1; i <= 40; i++) { for (const h of ['/transactions', '/budgets', '/analytics', '/recurring', '/']) { await p.evaluate((h) => document.querySelector(`aside a[href="${h}"]`).click(), h); await p.waitForURL('https://oikos.test' + h); await p.waitForTimeout(120); } if (i % 10 === 0) await snap(`navegación x${i * 5}`); }
await settle(p, 500);
for (let i = 1; i <= 60; i++) { await p.getByLabel('Registrar movimiento').click(); await p.getByText('Gasto rápido').first().click(); await p.getByRole('button', { name: 'Cancelar' }).click(); if (i % 30 === 0) await snap(`modal x${i}`); }
console.log('consola', [...errs]); await b.close();
