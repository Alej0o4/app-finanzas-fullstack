"""Usuarios concurrentes: cada VU repite la oleada de GET del dashboard (secuencial por VU) durante 12 s."""
import http.client, json, os, threading, time, sys
T = os.environ["CLAUDE_JOB_DIR"] + "/tmp/out"; tok = json.load(open(f"{T}/tok-10000.json"))["access"]
P = ["users/me", "notifications/unread-count", "categories/", "recurring/pending", "cdts/", "dashboard/summary", "dashboard/budgets-progress", "transactions/?limit=5", "funds/"]
if len(sys.argv) > 1: P = [sys.argv[1]]
def pct(v, p): v = sorted(v); return v[int(p * (len(v) - 1))]
for vu in (1, 5, 10, 20, 40, 80):
    lat, err, stop = [], {}, time.time() + 12
    def w():
        c = http.client.HTTPConnection("127.0.0.1", 8103, timeout=60); i = 0
        while time.time() < stop:
            t = time.perf_counter()
            try:
                c.request("GET", "/api/v1/" + P[i % len(P)], headers={"Authorization": "Bearer " + tok}); r = c.getresponse(); r.read(); s = r.status
            except Exception as e: s = type(e).__name__; c = http.client.HTTPConnection("127.0.0.1", 8103, timeout=60)
            lat.append((time.perf_counter() - t) * 1000)
            if s != 200: err[s] = err.get(s, 0) + 1
            i += 1
    t0 = time.time(); th = [threading.Thread(target=w) for _ in range(vu)]; [t.start() for t in th]; [t.join() for t in th]; el = time.time() - t0
    print(f"VU {vu:3} req/s {len(lat)/el:6.0f} p50 {pct(lat,.5):7.1f} p95 {pct(lat,.95):7.1f} max {max(lat):8.1f} ms errores {err} n {len(lat)}", flush=True)
