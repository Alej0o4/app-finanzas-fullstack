import json
from datetime import timedelta
from app.core.security import create_access_token
from app.core.database import SessionLocal
from app.models import models as M
u = SessionLocal().query(M.User).filter_by(email="test@test.com").one()
print(json.dumps({"access": create_access_token({"sub": str(u.id)}, timedelta(days=2)), "expired": create_access_token({"sub": str(u.id)}, timedelta(seconds=-60))}))
