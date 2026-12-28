// U6: ms entre el fin del POST (Resource Timing) y el aviso, medidos dentro de la página.
import { launch, ctx, throttle, settle, med, max } from './lib.mjs';
const b = await launch(10000), v = [];
for (let i = 0; i < 5; i++) {
  const c = await ctx(b, 10000, { session: 'fresh' }), p = await c.newPage(); await throttle(p); await p.goto('https://oikos.test/', { timeout: 90000 }); await settle(p, 800);
  await p.getByLabel('Registrar movimiento').tap(); await p.getByText('Gasto rápido').first().tap(); const cat = p.locator('form label:has(input[name=category])'); await cat.first().waitFor();
  await p.getByLabel('Valor').pressSequentially('12500', { delay: 120 }); await cat.nth(2).tap();
  await p.evaluate(() => { performance.setResourceTimingBufferSize(2000); new MutationObserver((_, o) => { if (document.body.innerText.includes('Gasto registrado')) { window.__toast = performance.now(); o.disconnect(); } }).observe(document.body, { childList: true, subtree: true, characterData: true }); });
  await p.getByRole('button', { name: 'Registrar', exact: true }).tap(); await p.waitForFunction(() => window.__toast);
  v.push(await p.evaluate(() => { const r = performance.getEntriesByType('resource').filter((e) => /\/transactions\/$/.test(e.name)).pop(); return [window.__toast - r.responseEnd, r.responseEnd - r.startTime]; })); await c.close();
}
await b.close(); for (const [k, i] of [['fin del POST → aviso', 0], ['POST', 1]]) console.log(k, 'mediana', med(v.map((x) => x[i])).toFixed(0), 'peor', max(v.map((x) => x[i])).toFixed(0), 'n 5');
