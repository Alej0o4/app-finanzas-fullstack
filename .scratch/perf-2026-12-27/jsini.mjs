// JS inicial: scripts del HTML de cada página, en KiB comprimidos, sin el polyfill noModule. node jsini.mjs <base url>
import { gzipSync } from 'node:zlib';
const U = process.argv[2] ?? 'http://localhost:3100';
for (const p of ['/', '/login', '/capture', '/transactions', '/budgets', '/analytics', '/recurring', '/settings']) {
  const h = await (await fetch(U + p)).text(), s = [...new Set([...h.matchAll(/<script[^>]+src="([^"]+)"[^>]*>/g)].filter((m) => !/noModule/i.test(m[0])).map((m) => m[1]))]; let k = 0, r = 0;
  for (const x of s) { const b = Buffer.from(await (await fetch(U + x)).arrayBuffer()); k += gzipSync(b).length; r += b.length; }
  console.log(p.padEnd(14), 'scripts', s.length, 'gzip KiB', (k / 1024).toFixed(0), 'sin comprimir KiB', (r / 1024).toFixed(0), p === '/login' ? 'formulario en HTML: ' + /type="password"/.test(h) : '');
}
