# ruff: noqa: B023, E731  (las lambdas del barrido se usan dentro de su propia vuelta)
"""Las cifras de un mismo período coinciden en todas las pantallas (QA-057, QA-068)."""

import random
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from freezegun import freeze_time

from app.core.rate_limit import limiter
from app.core.security import get_current_user
from app.core.weekly_summary import build_weekly_summary
from app.main import app
from app.models import models

API = "/api/v1"
D = Decimal


@pytest.fixture
def qa(client, db_session, register_and_login):
    """Usuario COP/Bogotá; la autenticación se reemplaza para poder mover el reloj sin que venza el token."""
    u = register_and_login(email="qa-cifras@example.com")
    user = db_session.get(models.User, u["id"])
    app.dependency_overrides[get_current_user] = lambda: db_session.get(models.User, u["id"])
    cuenta = db_session.query(models.Account).filter_by(user_id=user.id).one()

    class Q:
        uid = user.id
        acc = cuenta.id

        def cat(self, name, type="expense"):
            r = client.post(f"{API}/categories/", json={"name": name, "type": type})
            assert r.status_code == 200, r.text
            return r.json()["id"]

        def tx(self, amount, category_id, when, type="expense", account_id=None, **extra):
            limiter.reset()
            r = client.post(
                f"{API}/transactions/",
                json={
                    "amount": str(amount),
                    "type": type,
                    "category_id": category_id,
                    "account_id": account_id or self.acc,
                    "date": when,
                    **extra,
                },
            )
            assert r.status_code == 200, r.text
            return r.json()

        def budget(self, cat, month, year, limit="100.00", recurring=False, currency="COP"):
            r = client.post(
                f"{API}/budgets/",
                json={
                    "category_id": cat,
                    "month": month,
                    "year": year,
                    "amount_limit": limit,
                    "is_recurring": recurring,
                    "currency": currency,
                },
            )
            assert r.status_code == 200, r.text
            return r.json()

        def get(self, path, **params):
            r = client.get(f"{API}/{path}", params=params)
            assert r.status_code == 200, f"{path} {r.status_code} {r.text}"
            return r.json()

        def put(self, path, body, status=200):
            r = client.put(f"{API}/{path}", json=body)
            assert r.status_code == status, r.text
            return r.json()

        def patch_prefs(self, **body):
            r = client.patch(f"{API}/users/me/preferences", json=body)
            assert r.status_code == 200, r.text

        def delete(self, path):
            r = client.delete(f"{API}/{path}")
            assert r.status_code in (200, 204), r.text

        def notifs(self):
            return db_session.query(models.Notification).filter_by(user_id=self.uid).all()

    return Q()


def _cop(lista):
    return next((D(x["total"]) for x in lista if x["currency"] == "COP"), D(0))


def test_gasto_fechado_hoy_coincide_en_summary_categorias_y_presupuesto(qa):
    """I7: gasto anotado ayer con fecha de mañana (queda a las 12:00 locales); hoy a las 09:00."""
    cat = qa.cat("Arriendo QA")
    with freeze_time("2026-12-14 15:00:00"):  # 10:00 en Bogotá
        qa.budget(cat, 12, 2026, "100.00")
        qa.tx("90.00", cat, "2026-12-15")
    with freeze_time("2026-12-15 14:00:00"):  # 09:00 del 15 en Bogotá
        s = qa.get("dashboard/summary")
        dona = qa.get("dashboard/category-distribution", start_date="2026-12-01", end_date="2026-12-15")
        serie = qa.get("dashboard/cashflow-series", start_date="2026-12-01", end_date="2026-12-15")
        [p] = qa.get("dashboard/budgets-progress")
        mensual = qa.get(f"accounts/{qa.acc}/monthly-summary")
    cifras = {
        "summary": _cop(s["monthly_expense_by_currency"]),
        "dona": sum((D(x["total"]) for x in dona), D(0)),
        "serie": D(serie["total_expense"]),
        "presupuesto": D(p["spent"]),
        "cuenta": D(mensual["monthly_expense"]),
    }
    assert len(set(cifras.values())) == 1, cifras


def test_un_gasto_de_manana_sigue_sin_contar(qa):
    cat = qa.cat("Mañana QA")
    with freeze_time("2026-12-14 15:00:00"):
        qa.budget(cat, 12, 2026, "100.00")
        qa.tx("90.00", cat, "2026-12-15")
    with freeze_time("2026-12-15 04:59:00"):  # 23:59 del 14 en Bogotá
        assert _cop(qa.get("dashboard/summary")["monthly_expense_by_currency"]) == 0
        assert D(qa.get("dashboard/budgets-progress")[0]["spent"]) == 0
        assert D(qa.get(f"accounts/{qa.acc}/monthly-summary")["monthly_expense"]) == 0


def test_serie_y_summary_usan_el_mismo_dia_local_en_havana(qa):
    """Depende de las tzdata instaladas: Python (app) y Postgres discrepan para diciembre de 2026."""
    qa.patch_prefs(timezone="America/Havana")
    cat = qa.cat("X QA")
    with freeze_time("2027-01-10 15:00:00"):
        qa.tx("50.00", cat, "2026-12-01T04:30:00+00:00")
        s = qa.get("dashboard/summary", year=2026, month=12)
        serie = qa.get("dashboard/cashflow-series", start_date="2026-12-01", end_date="2026-12-31")
    assert _cop(s["monthly_expense_by_currency"]) == D("50.00")
    assert [b["date_label"][:7] for b in serie["buckets"]] == ["2026-12"], serie["buckets"]


ZONAS = [
    "America/Bogota",
    "America/Santiago",
    # America/Havana aparte (H6: tzdata de Python y de Postgres difieren desde nov-2026)
    "Africa/Cairo",
    "Asia/Kathmandu",
    "Australia/Lord_Howe",
    "America/St_Johns",
    "Pacific/Kiritimati",
    "Pacific/Pago_Pago",
]


def _instantes(rng):
    """Instantes pegados a medianoches, cambios de hora, fin de mes/año, más aleatorios."""
    bases = [
        datetime(2025, 12, 31),
        datetime(2026, 1, 1),
        datetime(2026, 3, 1),
        datetime(2026, 4, 5),
        datetime(2026, 4, 24),
        datetime(2026, 9, 6),
        datetime(2026, 10, 30),
        datetime(2026, 11, 1),
        datetime(2026, 12, 1),
    ]
    for _ in range(130):
        base = rng.choice(bases).replace(tzinfo=UTC)
        yield base + timedelta(
            minutes=rng.choice([-1, 0, 1, 15, 30, 45]) + 15 * rng.randrange(-96, 96), seconds=rng.choice([0, 59])
        )
    for _ in range(70):
        yield datetime(2025, 10, 1, tzinfo=UTC) + timedelta(minutes=rng.randrange(0, 60 * 24 * 450))


@pytest.mark.parametrize("semilla", [1, 2])
def test_barrido_agregados_contra_python_puro_y_entre_si(qa, db_session, semilla):
    if db_session.bind.dialect.name == "sqlite":
        pytest.skip("en SQLite la serie de flujo agrupa por día UTC")
    rng = random.Random(semilla)
    cats = [qa.cat(f"c{i}") for i in range(3)]
    inc = qa.cat("inc", "income")
    filas = []
    with freeze_time("2027-01-20 15:00:00"):
        for t in _instantes(rng):
            tipo = rng.choice(["expense", "expense", "income"])
            cat = rng.choice([*cats, inc])
            monto = D(rng.randrange(1, 100000)) / 100
            qa.tx(monto, cat, t.isoformat(), type=tipo)
            filas.append((t, tipo, cat, monto))
        for c in cats:
            for y, m in [(2025, 12), (2026, 9), (2026, 12)]:
                qa.budget(c, m, y, "1000.00")

        for zona in ZONAS:
            qa.patch_prefs(timezone=zona)
            tz = ZoneInfo(zona)
            local = [(t.astimezone(tz).date(), tipo, cat, m) for t, tipo, cat, m in filas]

            def suma(pred, tipo):
                return sum((m for d, tp, c, m in local if tp == tipo and pred(d, c)), D(0))

            for y, m in [(2025, 12), (2026, 3), (2026, 4), (2026, 9), (2026, 10), (2026, 11), (2026, 12)]:
                ini = date(y, m, 1)
                fin = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
                en_mes = lambda d, c: (d.year, d.month) == (y, m)
                gasto, ingreso = suma(en_mes, "expense"), suma(en_mes, "income")
                s = qa.get("dashboard/summary", year=y, month=m)
                assert _cop(s["monthly_expense_by_currency"]) == gasto, (zona, y, m)
                assert _cop(s["monthly_income_by_currency"]) == ingreso, (zona, y, m)
                serie = qa.get("dashboard/cashflow-series", start_date=str(ini), end_date=str(fin))
                esperado = {}
                for d, tp, _c, mt in local:
                    if (d.year, d.month) == (y, m):
                        esperado.setdefault(str(d), {"income": D(0), "expense": D(0)})[tp] += mt
                obtenido = {
                    b["date_label"]: {"income": D(b["income"]), "expense": D(b["expense"])} for b in serie["buckets"]
                }
                assert obtenido == esperado, (zona, y, m)
                assert D(serie["total_expense"]) == gasto and D(serie["net"]) == ingreso - gasto
                dona = qa.get("dashboard/category-distribution", start_date=str(ini), end_date=str(fin))
                assert sum((D(x["total"]) for x in dona), D(0)) == gasto
                neto = qa.get("dashboard/category-distribution", start_date=str(ini), end_date=str(fin), neto=True)
                for x in neto:
                    cid = x["category_id"]
                    f = lambda d, c: en_mes(d, c) and c == cid
                    assert D(x["total"]) == suma(f, "expense") - suma(f, "income")
                mov = qa.get("movements/", start_date=str(ini), end_date=str(fin), limit=1000)
                assert sum((D(i["amount"]) for i in mov["items"] if i["type"] == "expense"), D(0)) == gasto
                for p in qa.get("dashboard/budgets-progress", year=y, month=m):
                    cid = p["category_id"]
                    assert D(p["spent"]) == suma(lambda d, c: en_mes(d, c) and c == cid, "expense"), (zona, y, m)
                    assert D(p["remaining"]) == D(p["amount_limit"]) - D(p["spent"])

            anual = qa.get("dashboard/cashflow-series", start_date="2026-01-01", end_date="2026-12-31", period="month")
            assert D(anual["total_expense"]) == suma(lambda d, c: d.year == 2026, "expense"), zona
            for b in anual["buckets"]:
                assert D(b["expense"]) == suma(lambda d, c: d.strftime("%Y-%m") == b["date_label"], "expense")
            for cid in cats:
                prom = qa.get("dashboard/category-monthly-average", category_id=cid, period_start="2026-12-15")
                v = suma(lambda d, c: c == cid and date(2026, 6, 1) <= d < date(2026, 12, 1), "expense")
                assert D(prom["average"]) == (v / prom["months"]).quantize(D("0.01"), rounding="ROUND_HALF_UP")
            user = db_session.get(models.User, qa.uid)
            for lunes in [date(2025, 12, 29), date(2026, 3, 30), date(2026, 8, 31), date(2026, 10, 26)]:
                ref = datetime.combine(lunes + timedelta(days=3), datetime.min.time().replace(hour=12), tzinfo=tz)
                r = build_weekly_summary(db_session, user, ref)
                assert r["total"] == suma(lambda d, c: lunes <= d < lunes + timedelta(days=7), "expense"), (zona, lunes)
