"""Completa la base perf_N hasta N transacciones (24 meses uniformes) sobre el seed del repo."""
import os, random, sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from sqlalchemy import func, text
from app.core.database import SessionLocal
from app.core.seed import run_seed
from app.models import models as M
N = int(sys.argv[1])
assert os.environ["DATABASE_URL"].rsplit("/", 1)[1] == f"perf_{N}"
random.seed(42)
run_seed()
db = SessionLocal()
u = db.query(M.User).filter_by(email="test@test.com").one()
u.created_at = datetime.now(UTC) - timedelta(days=740)
acc = {a.name: a for a in db.query(M.Account).filter_by(user_id=u.id)}
main, usd, card = acc["Cuenta Principal"], acc["Ahorros USD"], acc["Tarjeta Crédito"]
cats = db.query(M.Category).filter((M.Category.user_id.is_(None)) | (M.Category.user_id == u.id)).all()
exp = [c for c in cats if c.type == "expense"]; inc = [c for c in cats if c.type == "income"]
desc = [f"Comercio {i:03d}" for i in range(150)]
now = datetime.now(UTC)
have = db.query(func.count(M.Transaction.id)).scalar()
new, delta = [], {}
for _ in range(N - have):
    a = random.choices([main, card, usd], [75, 18, 7])[0]
    e = random.random() < 0.93
    c = random.choice(exp if e else inc)
    amt = Decimal(random.randint(3, 80)) if a is usd else Decimal(random.randint(3, 180) * 1000)
    t = M.Transaction(user_id=u.id, account_id=a.id, category_id=c.id, currency=a.currency, amount=amt,
        type=c.type, description=random.choice(desc) if random.random() < .8 else None, payment_method="card",
        date=now - timedelta(seconds=random.randint(60, 730 * 86400)))
    new.append(t); delta[a.id] = delta.get(a.id, 0) + (-amt if e else amt)
db.add_all(new); db.flush()
for a in acc.values():
    a.balance += delta.get(a.id, 0)
# ~2 % de los gastos de la cuenta principal pagados con sobre
fund = db.query(M.Fund).filter_by(user_id=u.id, name="Ropa").one()
linked = [t for t in new if t.type == "expense" and t.account_id == main.id][:: 50]
if linked:
    tot = sum(t.amount for t in linked)
    db.add(M.FundEntry(fund_id=fund.id, user_id=u.id, amount=tot, type="contribution", occurred_at=now - timedelta(days=735), period="2024-12"))
for t in linked:
    db.add(M.FundEntry(fund_id=fund.id, user_id=u.id, amount=-t.amount, type="withdrawal", occurred_at=t.date,
        period=t.date.strftime("%Y-%m"), transaction_id=t.id))
# Historial de presupuestos: 24 meses x 6; avisos
cur = db.query(M.Budget).filter_by(user_id=u.id).all()
for b in cur:
    for k in range(1, 25):
        m = b.year * 12 + b.month - 1 - k
        db.add(M.Budget(user_id=u.id, category_id=b.category_id, currency=b.currency, amount_limit=b.amount_limit,
            month=m % 12 + 1, year=m // 12, is_recurring=True))
for i in range(60):
    db.add(M.Notification(user_id=u.id, type="test", title=f"Aviso {i}", body="cuerpo de prueba", created_at=now - timedelta(days=i),
        read_at=None if i < 3 else now))
db.commit()
db.execute(text("ANALYZE")); db.commit()
print("tx", db.query(func.count(M.Transaction.id)).scalar(), "links", len(linked), "budgets", db.query(func.count(M.Budget.id)).scalar())
