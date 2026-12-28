import json, sys
from datetime import timedelta
from app.core.database import SessionLocal
from app.core.security import create_access_token, get_password_hash
from app.models import models as M
db = SessionLocal(); out = []
for i in range(6):
    e = f"onb{i}@test.com"; u = db.query(M.User).filter_by(email=e).first()
    if not u:
        u = M.User(email=e, full_name="Nuevo Usuario", password_hash=get_password_hash("testpass123"), email_verified=True); db.add(u); db.flush()
        db.add(M.Account(name="Efectivo", type="cash", currency="COP", balance=0, opening_balance=0, user_id=u.id)); db.commit()
    out.append(create_access_token({"sub": str(u.id)}, timedelta(days=2)))
print(json.dumps(out))
