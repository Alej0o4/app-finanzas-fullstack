import { launch, ctx, throttle, settle, collect, med, max, T } from './lib.mjs'; import fs from 'fs';
const S = JSON.parse(process.argv[2]), R = +(process.argv[3] ?? 5), out = process.argv[4], all = {};
for (const [name, n, path, session, warm] of S) {
  const b = await launch(n), rows = [], errs = [];
  for (let i = 0; i < R; i++) {
    const c = await ctx(b, n, { session }); let p = await c.newPage();
    if (warm) { await p.goto('https://oikos.test' + path); await settle(p, 300); await p.close(); p = await c.newPage(); if (session === 'expired') for (const name of ['access_token', 'access_expires_at']) await c.clearCookies({ name }); }
    p.on('console', (m) => ['error', 'warning'].includes(m.type()) && errs.push(m.text().slice(0, 160))); p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
    await throttle(p); await p.goto('https://oikos.test' + path, { timeout: 90000 }); await settle(p); rows.push(await collect(p)); await c.close();
  }
  await b.close(); all[name] = { rows, errs: [...new Set(errs)] };
  const f = (k, d = 0) => `${med(rows.map((r) => r[k]))?.toFixed(d)}/${max(rows.map((r) => r[k]))?.toFixed(d)}`;
  console.log(`${name.padEnd(26)} ttfb ${f('ttfb')} fcp ${f('fcp')} lcp ${f('lcp')} cls ${f('cls', 3)} tbt ${f('tbt')} long ${f('longest')} ready ${f('ready')} api1 ${f('apiFirst')} apiN ${f('apiN')} jsKB ${f('jsKB')} raw ${f('jsRawKB')} total ${f('totalKB')} req ${f('reqs')} | ${rows[0].lcpEl} ${all[name].errs.length ? JSON.stringify(all[name].errs) : ''}`);
  fs.writeFileSync(`${T}/${out}.json`, JSON.stringify(all));
}
