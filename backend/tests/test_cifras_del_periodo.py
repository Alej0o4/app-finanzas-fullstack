"""Las cifras de un mismo período coinciden en todas las pantallas (QA-057, QA-068)."""

from decimal import Decimal

import pytest
from freezegun import freeze_time

from app.core.rate_limit import limiter
from app.core.security import get_current_user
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
