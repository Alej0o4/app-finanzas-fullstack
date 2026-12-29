"""QA periféricos: alertas de presupuesto, resumen semanal, captura por API key y borrado de usuario."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from freezegun import freeze_time

from app.core.weekly_summary import run_weekly_summary_for_user, semana_pendiente
from app.models import models

API = "/api/v1"


@pytest.fixture
def base(client, auth_headers, make_account, make_category):
    cuenta = make_account(auth_headers, balance="100000.00")
    cat = make_category(auth_headers, name="Comida")

    class B:
        h = auth_headers

        def presupuesto(self, limite="1000", month=10, year=2026, category_id=None):
            r = client.post(
                f"{API}/budgets/",
                json={
                    "amount_limit": limite,
                    "currency": "COP",
                    "month": month,
                    "year": year,
                    "category_id": category_id or cat["id"],
                },
                headers=auth_headers,
            )
            assert r.status_code == 200, r.text
            return r.json()

        def gasto(self, monto, date, category_id=None, headers=None, **extra):
            r = client.post(
                f"{API}/transactions/",
                json={
                    "amount": monto,
                    "type": "expense",
                    "account_id": cuenta["id"],
                    "category_id": category_id or cat["id"],
                    "date": date,
                    **extra,
                },
                headers=headers or auth_headers,
            )
            assert r.status_code == 200, r.text
            return r.json()

        def avisos(self):
            return client.get(f"{API}/notifications/", headers=auth_headers).json()["items"]

    b = B()
    b.cuenta, b.cat = cuenta, cat
    return b


# --- Alertas ---
@freeze_time("2026-10-15 15:00:00")
def test_aviso_borrado_de_la_bandeja_no_reaparece(client, base):
    base.presupuesto()
    base.gasto("1100", "2026-10-10")
    assert len(base.avisos()) == 1
    client.patch(f"{API}/notifications/read-all", headers=base.h)
    assert client.delete(f"{API}/notifications/read", headers=base.h).status_code == 200
    base.gasto("1", "2026-10-11")
    assert base.avisos() == [], [a["title"] + " | " + a["body"] for a in base.avisos()]


@freeze_time("2026-10-15 15:00:00")
def test_subir_el_limite_y_volver_a_pasarlo_avisa(client, base):
    p = base.presupuesto()
    base.gasto("1100", "2026-10-10")
    r = client.put(
        f"{API}/budgets/{p['id']}",
        json={"amount_limit": "2000", "currency": "COP", "month": 10, "year": 2026, "category_id": base.cat["id"]},
        headers=base.h,
    )
    assert r.status_code == 200, r.text
    base.gasto("1500", "2026-10-11")  # 2600 de 2000
    assert any("2,000.00" in a["body"] for a in base.avisos()), [a["body"] for a in base.avisos()]


@freeze_time("2026-10-15 15:00:00")
def test_presupuesto_movido_a_otra_categoria_avisa(client, base, make_category):
    p = base.presupuesto()
    base.gasto("1100", "2026-10-10")
    otra = make_category(base.h, name="Transporte")
    r = client.put(
        f"{API}/budgets/{p['id']}",
        json={"amount_limit": "1000", "currency": "COP", "month": 10, "year": 2026, "category_id": otra["id"]},
        headers=base.h,
    )
    assert r.status_code == 200, r.text
    base.gasto("1200", "2026-10-11", category_id=otra["id"])
    assert any("Transporte" in a["title"] for a in base.avisos()), [a["title"] for a in base.avisos()]


@freeze_time("2026-10-15 15:00:00")
def test_aviso_de_un_mes_cerrado_dice_que_mes_es(base):
    base.presupuesto(month=9)
    base.gasto("1100", "2026-09-20")
    (aviso,) = base.avisos()
    texto = (aviso["title"] + " " + aviso["body"]).lower()
    assert "septiembre" in texto or "09/2026" in texto or "2026-09" in texto, texto


@freeze_time("2026-10-15 15:00:00")
def test_el_aviso_del_80_no_dice_100_por_ciento(base):
    base.presupuesto(limite="1000000")
    base.gasto("996000", "2026-10-10")
    (aviso,) = base.avisos()
    assert aviso["type"] == "budget_threshold_80"
    assert "100%" not in aviso["body"], aviso["title"] + " | " + aviso["body"]


def test_gasto_con_fecha_futura_avisa_cuando_llega(client, base):
    with freeze_time("2026-10-15 15:00:00"):
        base.presupuesto()
        base.gasto("1500", "2026-10-20")
    with freeze_time("2026-10-25 15:00:00"):
        h = base.h
        h = {"Authorization": "Bearer " + _token(client)}
        prog = client.get(f"{API}/dashboard/budgets-progress", headers=h).json()
        assert Decimal(prog[0]["spent"]) == Decimal("1500")
        avisos = client.get(f"{API}/notifications/", headers=h).json()["items"]
        assert avisos, f"progreso {prog[0]['percentage']}% y cero avisos"


def _token(client):
    r = client.post(f"{API}/auth/login", data={"username": "owner@example.com", "password": "Contrasena10"})
    return r.json()["access_token"]


# --- Resumen semanal ---
def test_semana_53_y_cambio_de_anio(db_session, base, test_user):
    """W53 2026 (28 dic - 3 ene) se manda el 4 de enero y la W01 el 11."""
    user = db_session.get(models.User, test_user["id"])
    user.created_at = datetime(2026, 1, 1, tzinfo=UTC)
    db_session.commit()
    base.gasto("10", "2026-12-28")
    base.gasto("20", "2027-01-03")
    base.gasto("40", "2027-01-04")
    for ahora, clave, total in [("2027-01-04", "2026-W53", "30.00"), ("2027-01-11", "2027-W01", "40.00")]:
        pendiente = semana_pendiente(user, datetime.fromisoformat(ahora + "T15:00:00+00:00"))
        assert pendiente and pendiente[0] == clave
        run_weekly_summary_for_user(db_session, user, pendiente[1])
        aviso = db_session.query(models.Notification).filter_by(period_key=clave).one()
        assert total in aviso.body, aviso.body


# --- Captura por API key ---
@freeze_time("2026-10-15 15:00:00")
def test_api_key_nombre_de_categoria_idempotencia_y_cuenta_borrada(client, base, make_account, db_session):
    extra = make_account(base.h, name="Vieja", balance="0")
    assert client.delete(f"{API}/accounts/{extra['id']}", headers=base.h).status_code == 200
    for a in client.get(f"{API}/accounts/", headers=base.h).json():
        if a["id"] not in (base.cuenta["id"], extra["id"]):
            assert client.delete(f"{API}/accounts/{a['id']}", headers=base.h).status_code == 200
    key = client.post(f"{API}/api-keys/", json={"name": "atajo"}, headers=base.h).json()["key"]
    h = {"Authorization": f"Bearer {key}", "Idempotency-Key": "k1"}
    body = {"amount": "5", "type": "expense", "category": "  comida ", "date": "2026-10-15"}
    a = client.post(f"{API}/transactions/", json=body, headers=h)
    b = client.post(f"{API}/transactions/", json=body, headers=h)
    assert a.status_code == b.status_code == 200, (a.text, b.text)
    assert a.json()["id"] == b.json()["id"] and a.json()["account_id"] == base.cuenta["id"]
    cuenta = client.post(f"{API}/accounts/{base.cuenta['id']}/reconcile", headers=base.h).json()
    assert Decimal(cuenta["discrepancy"]) == 0, cuenta


# --- Borrado de usuario con datos cruzados ---
@freeze_time("2026-10-15 15:00:00")
def test_borrar_usuario_con_recurrente_confirmado(client, base, db_session, test_user):
    regla = client.post(
        f"{API}/recurring/",
        json={
            "name": "Arriendo",
            "type": "expense",
            "amount": "10",
            "frequency": "monthly",
            "start_date": "2026-10-01",
            "account_id": base.cuenta["id"],
            "category_id": base.cat["id"],
        },
        headers=base.h,
    )
    assert regla.status_code in (200, 201), regla.text
    r = client.post(
        f"{API}/recurring/{regla.json()['id']}/confirm",
        json={"occurrence_date": "2026-10-01", "amount": "10"},
        headers=base.h,
    )
    assert r.status_code == 200, r.text
    base.presupuesto(limite="5")
    base.gasto("10", "2026-10-10", headers={**base.h, "Idempotency-Key": "z"})
    from app.core.user_deletion import delete_user_by_email

    assert delete_user_by_email(db_session, test_user["email"])
    assert db_session.query(models.Transaction).count() == 0
