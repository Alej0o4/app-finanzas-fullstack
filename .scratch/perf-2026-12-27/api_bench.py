"""Latencia secuencial (1 conexión keep-alive) por endpoint: 5 rondas x 30, tras 10 de calentamiento."""
import http.client, json, os, statistics as st, sys, time, uuid
from datetime import date, timedelta
T = os.environ["CLAUDE_JOB_DIR"] + "/tmp/out"
today = date.today(); m0 = today.replace(day=1); y0 = date(today.year, 1, 1)
R = f"start_date={m0}&end_date={today}"; Y = f"start_date={today-timedelta(days=729)}&end_date={today}"
EP = {
 "users/me": "users/me", "users/me/preferences": "users/me/preferences", "notifications/unread-count": "notifications/unread-count",
 "notifications/?limit=1": "notifications/?skip=0&limit=1", "accounts/": "accounts/", "categories/": "categories/", "funds/": "funds/",
 "recurring/pending": "recurring/pending", "recurring/": "recurring/", "recurring/calendar": "recurring/calendar",
 "recurring/suggestions": "recurring/suggestions", "cdts/": "cdts/", "dashboard/summary": "dashboard/summary",
 "dashboard/budgets-progress": "dashboard/budgets-progress", "budgets/?mes": f"budgets/?month={today.month}&year={today.year}",
 "category-distribution (mes)": f"dashboard/category-distribution?{R}", "category-distribution (24 meses)": f"dashboard/category-distribution?{Y}",
 "cashflow-series (mes, día)": f"dashboard/cashflow-series?{R}&period=day", "cashflow-series (24 meses, mes)": f"dashboard/cashflow-series?{Y}&period=month",
 "transactions/?limit=5 (mes)": f"transactions/?limit=5&{R}", "movements/?limit=20": "movements/?skip=0&limit=20",
 "movements/ (búsqueda)": None, "movements/?skip=80": "movements/?skip=80&limit=20",
}
EP.pop("movements/ (búsqueda)")
res = {}
def pct(v, p): v = sorted(v); return v[min(len(v) - 1, int(round(p * (len(v) - 1))))]
for i, n in enumerate((100, 1000, 10000)):
    tok = json.load(open(f"{T}/tok-{n}.json"))["access"]
    c = http.client.HTTPConnection("127.0.0.1", 8101 + i)
    H = {"Authorization": "Bearer " + tok}
    def go(method, path, body=None, h=None):
        t = time.perf_counter(); c.request(method, "/api/v1/" + path, body, {**H, **(h or {})}); r = c.getresponse(); b = r.read()
        return (time.perf_counter() - t) * 1000, r.status, b
    for name, path in EP.items():
        for _ in range(10): d, s, b = go("GET", path)
        assert s == 200, (name, s, b)
        rounds = []
        for _ in range(5):
            v = [go("GET", path)[0] for _ in range(30)]
            rounds.append((pct(v, .5), pct(v, .95), max(v)))
        res.setdefault(name, {})[n] = dict(p50=st.median(r[0] for r in rounds), p95=st.median(r[1] for r in rounds), worst=max(r[2] for r in rounds), bytes=len(b))
    cats = [x for x in json.loads(go("GET", "categories/")[2]) if x["type"] == "expense"]; acc = json.loads(go("GET", "accounts/")[2])[0]
    v = []; ids = []
    for k in range(50):  # < 60/min
        body = json.dumps({"amount": 1000, "type": "expense", "account_id": acc["id"], "category_id": cats[0]["id"], "payment_method": "card"})
        d, s, b = go("POST", "transactions/", body, {"Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())})
        assert s == 200, (s, b); v.append(d); ids.append(json.loads(b)["id"])
    rs = [v[j:j+10] for j in range(0, 50, 10)]
    res.setdefault("POST transactions/ (gasto)", {})[n] = dict(p50=st.median(pct(r, .5) for r in rs), p95=st.median(pct(r, .95) for r in rs), worst=max(v), bytes=len(b))
    dv = [go("DELETE", f"transactions/{x}")[0] for x in ids]
    rs = [dv[j:j+10] for j in range(0, 50, 10)]
    res.setdefault("DELETE transactions/{id}", {})[n] = dict(p50=st.median(pct(r, .5) for r in rs), p95=st.median(pct(r, .95) for r in rs), worst=max(dv), bytes=0)
    lv = []
    for _ in range(5):
        d, s, b = go("POST", "auth/login", "username=test%40test.com&password=testpass123", {"Content-Type": "application/x-www-form-urlencoded"}); assert s == 200, s; lv.append(d)
    res.setdefault("POST auth/login", {})[n] = dict(p50=st.median(lv), p95=max(lv), worst=max(lv), bytes=len(b))
json.dump(res, open(f"{T}/api.json", "w"), indent=1, ensure_ascii=False)
print(f"{'endpoint':36}" + "".join(f"{n:>7}: p50/p95/max   bytes" for n in (100, 1000, 10000)))
for k, r in res.items(): print(f"{k:36}" + "".join(f"  {r[n]['p50']:6.1f}/{r[n]['p95']:6.1f}/{r[n]['worst']:6.1f} {r[n]['bytes']:6}" for n in r))
