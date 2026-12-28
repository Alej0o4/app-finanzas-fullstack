import cProfile, pstats, json, sys
from datetime import UTC, datetime
from app.core.database import SessionLocal
from app.services import recurring
from app.models import models as M
db = SessionLocal(); u = db.query(M.User).filter_by(email="test@test.com").one()
recurring.sugerencias(db, u, datetime.now(UTC)); db.expunge_all(); u = db.query(M.User).filter_by(email="test@test.com").one()
p = cProfile.Profile(); p.enable(); recurring.sugerencias(db, u, datetime.now(UTC)); p.disable(); pstats.Stats(p).sort_stats("cumulative").print_stats(22)
