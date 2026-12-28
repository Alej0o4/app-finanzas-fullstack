import { createRequire } from 'module'; import fs from 'fs';
const require = createRequire('/home/alejo/.npm/_npx/86170c4cd1c5da32/node_modules/');
export const { chromium } = require('playwright');
export const T = process.env.CLAUDE_JOB_DIR + '/tmp/out';
export const PORT = { 100: 8441, 1000: 8442, 10000: 8443 };
export const med = (v) => { v = v.filter((x) => x != null).sort((a, b) => a - b); return v.length ? v[Math.floor((v.length - 1) / 2)] : null; };
export const max = (v) => { v = v.filter((x) => x != null); return v.length ? Math.max(...v) : null; };
export async function launch(n) {
  return chromium.launch({ args: [`--ignore-certificate-errors-spki-list=${process.env.SPKI}`, `--host-resolver-rules=MAP oikos.test:443 127.0.0.1:${PORT[n]}`] });
}
const refs = {};
export async function ctx(b, n, { session = 'fresh', sw = 'block', tok } = {}) {
  const c = await b.newContext({ viewport: { width: 412, height: 823 }, deviceScaleFactor: 1.75, isMobile: true, hasTouch: true, serviceWorkers: sw, timezoneId: 'America/Bogota', locale: 'es-CO' });
  if (session !== 'none') {
    const t = tok ?? JSON.parse(fs.readFileSync(`${T}/tok-${n}.json`)).access; const base = { domain: 'oikos.test', secure: true, sameSite: 'Lax' };
    const cs = [{ ...base, name: 'csrf_token', value: 'perfcsrf', path: '/' }];
    // Fase 50 (D50-27): el backend acompaña el token con `access_expires_at`; sin ella se mediría una renovación falsa.
    if (session === 'fresh') cs.push({ ...base, name: 'access_token', value: t, path: '/', httpOnly: true }, { ...base, name: 'access_expires_at', value: String(Math.floor(Date.now() / 1000) + 172800), path: '/' });
    else { refs[n] ??= JSON.parse(fs.readFileSync(`${T}/ref-${n}.json`)); refs[n].i = refs[n].i ?? Math.floor(Math.random() * 55); cs.push({ ...base, name: 'refresh_token', value: refs[n].splice(0, 1)[0], path: '/api/v1/auth', httpOnly: true }); fs.writeFileSync(`${T}/ref-${n}.json`, JSON.stringify([...refs[n]])); }
    await c.addCookies(cs);
  }
  await c.addInitScript(() => {
    const m = (window.__m = { lcp: 0, lcpEl: '', cls: 0, shifts: [], lt: [], ev: [], ready: null, apiStart: null });
    new PerformanceObserver((l) => { for (const e of l.getEntries()) { m.lcp = e.startTime; m.lcpEl = (e.element?.tagName ?? '?') + ':' + (e.element?.textContent ?? '').slice(0, 40); } }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) { m.cls += e.value; m.shifts.push([Math.round(e.startTime), +e.value.toFixed(4), e.sources.slice(0, 3).map((s) => (s.node?.className?.toString?.() ?? s.node?.nodeName ?? '').slice(0, 60))]); } }).observe({ type: 'layout-shift', buffered: true });
    new PerformanceObserver((l) => { for (const e of l.getEntries()) m.lt.push([e.startTime, e.duration]); }).observe({ type: 'longtask', buffered: true });
    new PerformanceObserver((l) => { for (const e of l.getEntries()) if (e.interactionId) m.ev.push([e.interactionId, e.name, e.duration, Math.round(e.processingStart - e.startTime), Math.round(e.processingEnd - e.processingStart)]); }).observe({ type: 'event', durationThreshold: 16, buffered: true });
    const iv = setInterval(() => {
      const root = document.querySelector('#main-content') ?? document.querySelector('form');
      if (!root) return;
      const busy = root.querySelector('.animate-pulse, .animate-spin') || /Cargando/.test(root.textContent);
      if (!busy && root.textContent.length > 20) { m.stable = (m.stable ?? 0) + 1; if (m.stable === 1) m.cand = performance.now(); if (m.stable === 8) { m.ready = m.cand; clearInterval(iv); } } else m.stable = 0;
    }, 50);
  });
  return c;
}
export async function throttle(p, on = true) {
  const s = await p.context().newCDPSession(p);
  if (on) { await s.send('Network.enable'); await s.send('Network.emulateNetworkConditions', { offline: false, latency: 562.5, downloadThroughput: (1474.56 * 1024) / 8, uploadThroughput: (675 * 1024) / 8 }); await s.send('Emulation.setCPUThrottlingRate', { rate: 4 }); }
  return s;
}
export async function settle(p, ms = 1500, maxMs = 45000) {
  const t0 = Date.now(); await p.waitForFunction(() => window.__m?.ready != null, null, { timeout: maxMs, polling: 200 }).catch(() => {});
  await p.waitForLoadState('networkidle', { timeout: maxMs - (Date.now() - t0) > 0 ? maxMs - (Date.now() - t0) : 1 }).catch(() => {});
  await p.waitForTimeout(ms);
}
export async function collect(p) {
  return p.evaluate(() => {
    const m = window.__m, nav = performance.getEntriesByType('navigation')[0], fcp = performance.getEntriesByName('first-contentful-paint')[0]?.startTime ?? 0;
    const rs = performance.getEntriesByType('resource'), api = rs.filter((r) => r.name.includes('/api/v1/')), js = rs.filter((r) => /\.js(\?|$)/.test(r.name));
    return { ttfb: nav.responseStart, fcp, lcp: m.lcp, lcpEl: m.lcpEl, cls: m.cls, shifts: m.shifts, tbt: m.lt.filter(([s, d]) => s + d > fcp).reduce((a, [, d]) => a + Math.max(0, d - 50), 0), longest: Math.max(0, ...m.lt.map((x) => x[1])), ready: m.ready,
      apiN: api.length, apiFirst: api.length ? Math.min(...api.map((r) => r.startTime)) : null, apiLast: api.length ? Math.max(...api.map((r) => r.responseEnd)) : null, api: api.map((r) => [r.name.split('/api/v1/')[1].split('?')[0], Math.round(r.startTime), Math.round(r.responseEnd)]),
      jsKB: js.reduce((a, r) => a + r.transferSize, 0) / 1024, jsRawKB: js.reduce((a, r) => a + r.decodedBodySize, 0) / 1024, totalKB: (rs.reduce((a, r) => a + r.transferSize, 0) + nav.transferSize) / 1024, reqs: rs.length + 1 };
  });
}
