// Correcciones de la revisión: login antes de hidratar y zona entre pestañas.
import { launch, ctx, settle } from './lib.mjs';
const U = 'https://oikos.test', b = await launch(1000);
{ const c = await ctx(b, 1000, { session: 'none' }), p = await c.newPage(); let soltar; const espera = new Promise((r) => (soltar = r)); await p.route('**/_next/static/chunks/*.js', async (r) => { await espera; await r.continue(); });
  await p.goto(U + '/login?registered=true', { waitUntil: 'commit' }); await p.locator('input[type=password]').waitFor(); await p.locator('input[type=email]').fill('test@test.com'); await p.locator('input[type=password]').fill('testpass123');
  const btn = p.locator('button[type=submit]'); const antes = await btn.isDisabled(); await p.keyboard.press('Enter'); await btn.tap({ force: true }); await p.waitForTimeout(300); const url = p.url(); soltar(); await p.waitForFunction(() => !document.querySelector('button[type=submit]').disabled);
  const val = await p.locator('input[type=email]').inputValue(); const aviso = await p.getByText('Cuenta creada').isVisible(); await btn.tap(); await p.waitForURL(U + '/'); console.log('login temprano', JSON.stringify({ deshabilitado: antes, url, conserva: val, aviso, entra: p.url() })); await c.close(); }
{ const c = await ctx(b, 1000, { session: 'fresh' }), p = await c.newPage(); await c.addInitScript(() => { if (!sessionStorage.x) { sessionStorage.x = 1; localStorage.setItem('oikos.timezone', 'Pacific/Kiritimati'); } });
  let n = 0; p.on('request', (r) => r.url().includes('category-distribution') && n++); await p.route('**/users/me', async (r) => { await p.waitForTimeout(700); await p.evaluate(() => localStorage.setItem('oikos.timezone', 'America/Bogota')); await r.continue(); });
  const s = []; p.on('request', (r) => r.url().includes('dashboard/summary') && s.push(1)); await p.goto(U + '/'); await settle(p, 1200); console.log('otra pestaña ya escribió la zona nueva: summary pedido', s.length, 'veces (2 = se corrigió)'); await c.close(); }
await b.close();
