"""Consultas SQL, tiempo de BD y EXPLAIN por endpoint, dentro del contenedor."""
import json, sys, time
from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import event
from app.core.database import engine
from app.main import app
tok = json.loads(sys.argv[1])["access"]
log = []
@event.listens_for(engine, "before_cursor_execute")
def b(conn, cur, st, pa, ctx, many): ctx._t = time.perf_counter()
@event.listens_for(engine, "after_cursor_execute")
def a(conn, cur, st, pa, ctx, many): log.append((st, pa, (time.perf_counter() - ctx._t) * 1000))
t = date.today(); R = f"start_date={t.replace(day=1)}&end_date={t}"; Y = f"start_date={t-timedelta(days=729)}&end_date={t}"
eps = ["users/me", "users/me/preferences", "notifications/unread-count", "notifications/?skip=0&limit=1", "accounts/", "categories/", "funds/", "recurring/pending", "recurring/suggestions", "cdts/", "dashboard/summary", "dashboard/budgets-progress",
 f"dashboard/category-distribution?{R}", f"dashboard/category-distribution?{Y}", f"dashboard/cashflow-series?{Y}&period=month", f"transactions/?limit=5&{R}", "movements/?skip=0&limit=20"]
c = TestClient(app, headers={"Authorization": "Bearer " + tok})
from sqlalchemy.engine import Engine
plans = {}
for e in eps:
    for _ in range(5): c.get("/api/v1/" + e)
    log.clear(); t0 = time.perf_counter(); r = c.get("/api/v1/" + e); el = (time.perf_counter() - t0) * 1000
    q = list(log); assert r.status_code == 200, e
    print(f"{e.split('?')[0]:34} consultas={len(q):2} bd={sum(x[2] for x in q):6.1f}ms total={el:6.1f}ms")
    raw = engine.raw_connection(); cur = raw.cursor()
    for st, pa, d in q:
        if st.lstrip().upper().startswith(("SELECT", "WITH")) and "transactions" in st:
            cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + st, pa); plans.setdefault(e, []).append((d, "\n".join(r[0] for r in cur.fetchall())))
    raw.rollback(); raw.close()
if len(sys.argv) > 2:
    for e, ps in plans.items():
        for d, p in ps:
            print("\n##", e, f"{d:.1f}ms"); print(p)
