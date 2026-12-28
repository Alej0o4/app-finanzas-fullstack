"""Como push.py, pero por HTTP real (uvicorn propio en :8055): `TestClient` espera a las tareas en segundo plano y ocultaría
la mejora de U5. Mide también una petición seguida en la MISMA conexión y comprueba que el aviso y el push llegan."""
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
import http.client, subprocess
from app.core.database import SessionLocal
from app.models import models as M
db = SessionLocal(); u = db.query(M.User).filter_by(email="test@test.com").one(); acc = db.query(M.Account).filter_by(user_id=u.id, currency="COP").first()
sub = M.PushSubscription(user_id=u.id, endpoint="http://127.0.0.1:9999/p", p256dh_key=pub(ec.generate_private_key(ec.SECP256R1())), auth_key=b64(os.urandom(16))); db.add(sub); db.commit()
srv2 = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8055", "--log-level", "warning"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
H2 = {"Authorization": "Bearer " + json.loads(sys.argv[1])["access"], "Content-Type": "application/json"}; now = datetime.now(UTC)
c = http.client.HTTPConnection("127.0.0.1", 8055, timeout=60)
def go(m, p, b=None):
    t = time.perf_counter(); c.request(m, "/api/v1/" + p, json.dumps(b) if b else None, H2); r = c.getresponse(); r.read(); return (time.perf_counter() - t) * 1000, r.status
for _ in range(100):
    try: go("GET", "users/me"); break
    except OSError: c.close(); time.sleep(.2)
used = {b.category_id for b in db.query(M.Budget).filter_by(user_id=u.id)}; cats = [x for x in db.query(M.Category).filter(M.Category.type == "expense") if x.id not in used][:5]
ids = []; tx0 = db.query(M.Transaction.id).order_by(M.Transaction.id.desc()).first()[0]
go("POST", "transactions/", {"amount": 5, "type": "expense", "account_id": acc.id, "category_id": cats[0].id, "payment_method": "card"})
for on in (False, True):
    v = []; w = []
    for cat in cats:
        if on: b = M.Budget(user_id=u.id, category_id=cat.id, currency="COP", amount_limit=1000, month=now.month, year=now.year); db.add(b); db.commit(); ids.append(b.id)
        d, st_ = go("POST", "transactions/", {"amount": 5000, "type": "expense", "account_id": acc.id, "category_id": cat.id, "payment_method": "card"}); assert st_ == 200, st_
        v.append(d); w.append(go("GET", "accounts/")[0])
    time.sleep(3 if on else 0); db.expire_all()
    av = db.query(M.Notification).filter(M.Notification.budget_id.in_(ids)).count()
    print("cruza umbral con push lento" if on else "gasto normal", "POST mediana %.0f ms peor %.0f ms | GET siguiente mediana %.0f peor %.0f | n=%d push=%d avisos=%d" % (st.median(v), max(v), st.median(w), max(w), len(v), len(hits), av))
db.rollback()
for (i,) in db.query(M.Transaction.id).filter(M.Transaction.id > tx0).all(): go("DELETE", f"transactions/{i}")
db.query(M.Notification).filter(M.Notification.budget_id.in_(ids)).delete(); db.query(M.Budget).filter(M.Budget.id.in_(ids)).delete(); db.query(M.PushSubscription).filter_by(id=sub.id).delete(); db.commit(); srv2.terminate()
