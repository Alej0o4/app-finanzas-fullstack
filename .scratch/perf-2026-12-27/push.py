"""POST de un gasto que cruza el 100 % de un presupuesto, con 1 suscripción push cuyo servicio (local, falso) tarda 2 s."""
import base64, json, os, statistics as st, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization as s
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
k = ec.generate_private_key(ec.SECP256R1()); pub = lambda k: b64(k.public_key().public_bytes(s.Encoding.X962, s.PublicFormat.UncompressedPoint))
os.environ.update(VAPID_PUBLIC_KEY=pub(k), VAPID_PRIVATE_KEY=b64(k.private_numbers().private_value.to_bytes(32, "big")), VAPID_SUBJECT="mailto:x@test.com")
D = 2.0; hits = []
class H(BaseHTTPRequestHandler):
    def do_POST(self): self.rfile.read(int(self.headers["content-length"])); hits.append(1); time.sleep(D); self.send_response(201); self.end_headers()
    def log_message(self, *a): pass
srv = ThreadingHTTPServer(("127.0.0.1", 9999), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
from datetime import datetime, UTC
from fastapi.testclient import TestClient
from app.core.database import SessionLocal
from app.main import app
from app.models import models as M
db = SessionLocal(); u = db.query(M.User).filter_by(email="test@test.com").one(); acc = db.query(M.Account).filter_by(user_id=u.id, currency="COP").first()
sub = M.PushSubscription(user_id=u.id, endpoint="http://127.0.0.1:9999/p", p256dh_key=pub(ec.generate_private_key(ec.SECP256R1())), auth_key=b64(os.urandom(16))); db.add(sub); db.commit()
c = TestClient(app, headers={"Authorization": "Bearer " + json.loads(sys.argv[1])["access"]}); now = datetime.now(UTC)
used = {b.category_id for b in db.query(M.Budget).filter_by(user_id=u.id)}; cats = [x for x in db.query(M.Category).filter(M.Category.type == "expense") if x.id not in used][:5]
ids = []
for on in (False, True):
    v = []
    for cat in cats:
        if on: b = M.Budget(user_id=u.id, category_id=cat.id, currency="COP", amount_limit=1000, month=now.month, year=now.year); db.add(b); db.commit(); ids.append(b.id)
        t = time.perf_counter(); r = c.post("/api/v1/transactions/", json={"amount": 5000, "type": "expense", "account_id": acc.id, "category_id": cat.id, "payment_method": "card"}); v.append((time.perf_counter() - t) * 1000); assert r.status_code == 200, r.text
    print("cruza umbral con push lento" if on else "gasto normal", "mediana %.0f ms peor %.0f ms n=%d push=%d" % (st.median(v), max(v), len(v), len(hits)))
db.query(M.Notification).filter(M.Notification.budget_id.in_(ids)).delete(); db.query(M.Budget).filter(M.Budget.id.in_(ids)).delete(); db.delete(sub); db.commit()
