import { launch, ctx, throttle, settle, med, max, T } from './lib.mjs'; import fs from 'fs';
const b = await launch(10000), res = {}, rec = (k, v) => (res[k] ??= []).push(v), toks = JSON.parse(fs.readFileSync(T + '/onb.json'));
const inp = async (p) => { await p.waitForTimeout(400); return p.evaluate(() => Math.max(8, ...window.__m.ev.splice(0).map((e) => e[2]))); };
for (let i = 0; i < 5; i++) {
  { const c = await ctx(b, 10000, { session: 'none' }), p = await c.newPage(); await throttle(p); await p.goto('https://oikos.test/login'); await settle(p, 500);
    await p.locator('input[type=email], input[autocomplete=email], input').first().pressSequentially('test@test.com', { delay: 40 }); await p.locator('input[type=password]').pressSequentially('testpass123', { delay: 40 }); rec('INP login: teclear', await inp(p));
    const t = Date.now(); await p.locator('button[type=submit]').tap(); await p.waitForURL('https://oikos.test/'); rec('ms login: enviar → URL dashboard', Date.now() - t);
    await p.waitForResponse((r) => r.url().includes('dashboard/summary')); await p.waitForFunction(() => !document.querySelector('#main-content .animate-pulse') && document.querySelector('#main-content')?.textContent.includes('$')); rec('ms login: enviar → dashboard con datos', Date.now() - t); await c.close(); }
  { const c = await ctx(b, 10000, { tok: toks[i] }), p = await c.newPage(); await throttle(p); await p.goto('https://oikos.test/capture?onboarding=1'); await p.getByText('¿En qué moneda manejas').waitFor({ timeout: 60000 }); rec('ms onboarding: carga → primer paso', await p.evaluate(() => performance.now()));
    let t = Date.now(); await p.getByRole('button', { name: 'Continuar' }).tap(); await p.locator('input').first().waitFor(); rec('ms onboarding: moneda → ingreso', Date.now() - t); rec('INP onboarding: moneda', await inp(p));
    t = Date.now(); await p.getByRole('button', { name: /Omitir/ }).first().tap(); await p.locator('input[name=category]').first().waitFor({ state: 'attached' }); rec('ms onboarding: ingreso → captura', Date.now() - t); rec('INP onboarding: ingreso', await inp(p));
    await p.getByLabel('Valor').pressSequentially('5000', { delay: 60 }); await p.locator('form label:has(input[name=category])').first().tap(); t = Date.now(); await p.getByRole('button', { name: 'Registrar', exact: true }).tap(); await p.waitForURL('**/?onboarding=1', { timeout: 30000 }); rec('ms onboarding: registrar → dashboard (URL)', Date.now() - t); await c.close(); }
}
await b.close(); for (const [k, v] of Object.entries(res)) console.log(k.padEnd(46), 'mediana', Math.round(med(v)), 'peor', Math.round(max(v)), 'n', v.length); fs.writeFileSync(T + '/login.json', JSON.stringify(res));
