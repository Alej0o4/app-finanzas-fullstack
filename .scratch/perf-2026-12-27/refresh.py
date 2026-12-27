import json, sys
from datetime import UTC, datetime, timedelta
from app.core import security as S
from app.core.database import SessionLocal
from app.models import models as M
db = SessionLocal(); u = db.query(M.User).filter_by(email="test@test.com").one(); out = []
for _ in range(60):
    r = S.generate_refresh_token(); out.append(r)
    db.add(M.RefreshToken(token_hash=S.hash_token(r), user_id=u.id, expires_at=datetime.now(UTC) + timedelta(days=30)))
db.commit(); print(json.dumps(out))
