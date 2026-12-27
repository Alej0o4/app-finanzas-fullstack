import collections, json, re, statistics as st, sys, time
from datetime import UTC, datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import event
from app.core.database import SessionLocal, engine
from app.core.weekly_summary import build_weekly_summary
from app.main import app
from app.models import models as M
now = lambda: time.clock_gettime(time.CLOCK_MONOTONIC_RAW)
log = []
event.listen(engine, "before_cursor_execute", lambda c, cu, s, p, x, m: log.append(re.sub(r"SELECT .*? FROM", "SELECT … FROM", " ".join(s.split()))[:105]))
db = SessionLocal(); u = db.query(M.User).filter_by(email="test@test.com").one(); v = []
for _ in range(50):
    t = now(); build_weekly_summary(db, u, datetime.now(UTC) - timedelta(days=7)); v.append((now() - t) * 1000)
print("resumen semanal ms mediana %.2f peor %.2f" % (st.median(v), max(v)))
c = TestClient(app, headers={"Authorization": "Bearer " + json.loads(sys.argv[1])["access"]})
for e in ("transactions/?limit=5", "movements/?limit=20", "movements/?limit=100"):
    log.clear(); r = c.get("/api/v1/" + e); print("==", e, r.status_code, len(log)); [print("  x%d %s" % (n, q)) for q, n in collections.Counter(log).most_common()]
