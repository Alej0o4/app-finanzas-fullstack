import cProfile, pstats, gc, time, statistics as st
from datetime import datetime, UTC
from app.core.database import SessionLocal, engine
from app.models import models as M
from app.services import recurring as R
u = SessionLocal().query(M.User).filter_by(email="test@test.com").one()
def corre():
    db = SessionLocal(); t = time.perf_counter(); R.sugerencias(db, u, datetime.now(UTC)); d = time.perf_counter() - t; db.close(); return d * 1000
for modo in ("gc", "sin gc"):
    (gc.enable if modo == "gc" else gc.disable)(); corre(); v = sorted(corre() for _ in range(60)); print(modo, "med %.1f p95 %.1f max %.1f" % (st.median(v), v[56], v[-1]))
from sqlalchemy import text
with engine.connect() as c:
    print(c.execute(text("select count(*), count(distinct description), count(distinct (account_id,description,currency)), count(distinct (account_id,description,currency,date_trunc('month',date))) from transactions where user_id=1 and type='expense' and description is not null and date>now()-interval '26 months'")).all())
p = cProfile.Profile(); db = SessionLocal(); p.enable(); R.sugerencias(db, u, datetime.now(UTC)); p.disable(); pstats.Stats(p).sort_stats("tottime").print_stats(12)
