// U2: las categorías del sistema muestran su ícono en /categories (no el fallback).
import { launch, ctx, settle } from './lib.mjs';
const b = await launch(10000), c = await ctx(b, 10000, { session: 'fresh' }), p = await c.newPage(); await p.goto('https://oikos.test/capture'); await settle(p, 800);
const leer = () => p.$$eval('form label:has(input[name=category])', (l) => l.map((x) => [x.textContent.trim(), x.querySelector('svg')?.getAttribute('class') ?? 'SIN ÍCONO']));
const f = Object.fromEntries(await leer()); await p.getByText('Ingreso', { exact: true }).first().click(); await p.waitForTimeout(500); Object.assign(f, Object.fromEntries(await leer()));
console.log(Object.keys(f).length, JSON.stringify(f, null, 0)); await p.screenshot({ path: '../out/iconos.png' }); await b.close();
