"""Fase 52: recurrentes pagados a mano (docs/specs/fase_52_spec.md).

"Hoy" = 2026-03-15 10:00 en Bogotá. Seam: `TestClient`.
"""

from decimal import Decimal

import pytest
from freezegun import freeze_time

from app.core.user_deletion import delete_user_cascade
from app.models import models

D = Decimal
URL = "/api/v1/recurring/"
TXS = "/api/v1/transactions/"

pytestmark = pytest.mark.usefixtures("_congelar")


@pytest.fixture
def _congelar():
    with freeze_time("2026-03-15T15:00:00Z"):
        yield


@pytest.fixture
def cuenta(make_account, auth_headers):
    return make_account(auth_headers, balance="5000000.00")


@pytest.fixture
def cat(make_category, auth_headers):
    return make_category(auth_headers, name="Vivienda", type="expense")


@pytest.fixture
def regla(client, auth_headers, cuenta, cat):
    def _crear(**extra) -> dict:
        body = {
            "name": "Arriendo",
            "type": "expense",
            "amount": "1000000.00",
            "account_id": cuenta["id"],
            "category_id": cat["id"],
            "frequency": "monthly",
            "start_date": "2026-03-20",
        }
        r = client.post(URL, json=body | extra, headers=auth_headers)
        assert r.status_code == 200, r.text
        return r.json()

    return _crear


@pytest.fixture
def gasto(client, auth_headers, cuenta, cat):
    def _crear(monto="1000000.00", fecha="2026-03-15", **extra) -> dict:
        body = {
            "amount": monto,
            "type": "expense",
            "date": fecha,
            "account_id": cuenta["id"],
            "category_id": cat["id"],
        }
        r = client.post(TXS, json=body | extra, headers=auth_headers)
        assert r.status_code == 200, r.text
        return r.json()

    return _crear


@pytest.fixture
def match(client, auth_headers):
    def _leer(tx: dict):
        r = client.get(f"{URL}match/{tx['id']}", headers=auth_headers)
        assert r.status_code == 200, r.text
        return r.json()

    return _leer


@pytest.fixture
def enlazar(client, auth_headers):
    def _post(regla: dict, tx: dict, ocurrencia: str | None = None, status: int = 200) -> dict:
        r = client.post(
            f"{URL}{regla['id']}/link",
            json={"occurrence_date": ocurrencia or regla["next_date"], "transaction_id": tx["id"]},
            headers=auth_headers,
        )
        assert r.status_code == status, r.text
        return r.json()

    return _post


@pytest.fixture
def candidatos(client, auth_headers):
    def _leer(regla: dict, status: int = 200) -> dict:
        r = client.get(f"{URL}{regla['id']}/payment-candidates", headers=auth_headers)
        assert r.status_code == status, r.text
        return r.json()

    return _leer


def _libre(client, auth_headers) -> Decimal:
    datos = client.get("/api/v1/dashboard/summary", headers=auth_headers).json()
    return next(D(b["total"]) for b in datos["free_this_month"] if b["currency"] == "COP")


def test_enlazar_deja_de_restar_dos_veces(client, auth_headers, cuenta, regla, gasto, enlazar):
    r = regla()
    assert _libre(client, auth_headers) == D("4000000")
    tx = gasto()
    assert _libre(client, auth_headers) == D("3000000")  # el problema: saldo y regla a la vez
    assert enlazar(r, tx)["next_date"] == "2026-04-20"
    assert _libre(client, auth_headers) == D("4000000")
    saldo = client.get(f"/api/v1/accounts/{cuenta['id']}", headers=auth_headers).json()["balance"]
    assert D(saldo) == D("4000000")
    assert client.get(TXS, headers=auth_headers).json()["total"] == 1


@pytest.mark.parametrize(
    ("monto", "parecido"),
    [("750000.00", True), ("749999.99", False), ("1250000.00", True), ("1250000.01", False)],
)
def test_limites_de_monto(regla, gasto, match, monto, parecido):
    regla()
    assert (match(gasto(monto)) is not None) == parecido


@pytest.mark.parametrize(
    ("frecuencia", "fecha", "parecido"),
    [
        ("monthly", "2026-03-10", True),
        ("monthly", "2026-03-09", False),
        ("weekly", "2026-03-17", True),
        ("weekly", "2026-03-16", False),
    ],
)
def test_limites_de_fecha(regla, gasto, match, frecuencia, fecha, parecido):
    regla(frequency=frecuencia)
    assert (match(gasto(fecha=fecha)) is not None) == parecido


def test_match_describe_la_ocurrencia_y_el_movimiento(regla, gasto, match):
    r = regla()
    tx = gasto("990000.00", description="Pago casa")
    datos = match(tx)
    assert (datos["rule_id"], datos["occurrence_date"], datos["transaction_id"]) == (r["id"], "2026-03-20", tx["id"])
    assert D(datos["amount"]) == D("1000000") and D(datos["transaction_amount"]) == D("990000")
    assert datos["fund_name"] is None and datos["paid_with_fund"] is False


def test_match_exige_cuenta_categoria_y_tipo(make_account, make_category, auth_headers, cat, regla, gasto, match):
    regla()
    assert match(gasto(account_id=make_account(auth_headers, name="Otra")["id"])) is None
    assert match(gasto(category_id=make_category(auth_headers, name="Ocio X", type="expense")["id"])) is None
    assert match(gasto(type="income")) is None


def test_match_elige_el_monto_mas_cercano(regla, gasto, match):
    regla(name="Lejos", amount="1200000.00")
    cerca = regla(name="Cerca", amount="1010000.00")
    assert match(gasto())["rule_id"] == cerca["id"]


def test_ingreso_recurrente(client, auth_headers, make_category, regla, gasto, match, enlazar):
    salario = make_category(auth_headers, name="Nómina X", type="income")["id"]
    r = regla(name="Salario", type="income", category_id=salario)
    tx = gasto(type="income", category_id=salario)
    assert match(tx)["rule_id"] == r["id"]
    assert enlazar(r, tx)["next_date"] == "2026-04-20"


def test_pausada_o_del_mes_siguiente_no_se_ofrece(client, auth_headers, regla, gasto, match, enlazar, candidatos):
    futura = regla(start_date="2026-04-01")
    ultimo_dia = regla(name="Fin de mes", start_date="2026-03-31", amount="50.00")
    assert futura["can_link"] is False and ultimo_dia["can_link"] is True
    tx = gasto(fecha="2026-03-25")
    assert match(tx) is None
    enlazar(futura, tx, status=409)
    candidatos(futura, status=409)
    pausada = client.put(f"{URL}{ultimo_dia['id']}", json={"status": "paused"}, headers=auth_headers).json()
    assert pausada["can_link"] is False
    enlazar(pausada, tx, status=409)


def test_un_movimiento_paga_una_sola_ocurrencia(regla, gasto, match, enlazar, candidatos):
    semanal = regla(frequency="weekly", start_date="2026-03-13")
    otra = regla(name="Otra")
    tx = gasto()
    semanal = enlazar(semanal, tx)
    assert semanal["next_date"] == "2026-03-20" and semanal["can_link"] is True
    assert match(tx) is None
    assert candidatos(semanal)["items"] == []
    enlazar(semanal, tx, status=409)
    enlazar(otra, tx, status=409)


def test_confirmar_guarda_el_vinculo(client, auth_headers, db_session, regla, match):
    r = regla(start_date="2026-03-15")
    tx = client.post(f"{URL}{r['id']}/confirm", json={"occurrence_date": "2026-03-15"}, headers=auth_headers).json()
    fila = db_session.get(models.Transaction, tx["id"])
    assert fila.recurring_rule_id == r["id"] and fila.recurring_occurrence.isoformat() == "2026-03-15"
    assert match(tx) is None


def test_ocurrencia_equivocada_es_409(regla, gasto, enlazar):
    enlazar(regla(), gasto(), ocurrencia="2026-04-20", status=409)


def test_tipo_moneda_borrado_y_ajeno(
    client, auth_headers, make_account, register_and_login, regla, gasto, enlazar, match
):
    r = regla()
    enlazar(r, gasto(type="income"), status=422)
    usd = make_account(auth_headers, name="USD", currency="USD")
    enlazar(r, gasto(account_id=usd["id"]), status=422)
    tx = gasto()
    otro = register_and_login(email="otro52@example.com")["headers"]
    cuerpo = {"occurrence_date": r["next_date"], "transaction_id": tx["id"]}
    assert client.post(f"{URL}{r['id']}/link", json=cuerpo, headers=otro).status_code == 404
    assert client.get(f"{URL}match/{tx['id']}", headers=otro).status_code == 404
    assert client.get(f"{URL}{r['id']}/payment-candidates", headers=otro).status_code == 404
    client.delete(f"{TXS}{tx['id']}", headers=auth_headers)
    enlazar(r, tx, status=404)


def test_candidatos(auth_headers, make_account, regla, gasto, candidatos):
    r = regla()
    otra_cuenta = make_account(auth_headers, name="Otra")["id"]
    usd = make_account(auth_headers, name="USD", currency="USD")["id"]
    parecido = gasto(fecha="2026-03-11")
    distinto = gasto("5.00", fecha="2026-03-14")
    de_otra = gasto(account_id=otra_cuenta, fecha="2026-03-01")
    gasto(fecha="2026-02-28")
    gasto(account_id=usd)
    gasto(type="income")
    datos = candidatos(r)
    assert [i["id"] for i in datos["items"]] == [parecido["id"], distinto["id"], de_otra["id"]]
    assert [i["is_match"] for i in datos["items"]] == [True, False, False]
    assert datos["items"][2]["account_name"] == "Otra"


def test_candidatos_del_mes_anterior_si_caben_en_la_tolerancia(regla, gasto, candidatos):
    r = regla(start_date="2026-03-02")
    dentro = gasto(fecha="2026-02-20")
    gasto(fecha="2026-02-19")
    assert [i["id"] for i in candidatos(r)["items"]] == [dentro["id"]]


def test_avisa_del_sobre_y_no_lo_toca(client, auth_headers, cuenta, regla, gasto, match, enlazar):
    fondos = "/api/v1/funds/"
    sobre = client.post(
        fondos,
        json={"name": "Casa", "kind": "goal", "target_amount": "9000000", "account_id": cuenta["id"]},
        headers=auth_headers,
    ).json()
    client.post(f"{fondos}{sobre['id']}/contributions", json={"amount": "1000000"}, headers=auth_headers)
    r = regla(fund_id=sobre["id"])
    tx = gasto()
    assert match(tx)["fund_name"] == "Casa" and match(tx)["paid_with_fund"] is False
    enlazar(r, tx)
    assert D(client.get(f"{fondos}{sobre['id']}", headers=auth_headers).json()["balance"]) == D("1000000")


def test_borrar_el_movimiento_no_reabre_la_ocurrencia(client, auth_headers, regla, gasto, enlazar):
    r, tx = regla(), gasto()
    enlazar(r, tx)
    assert client.delete(f"{TXS}{tx['id']}", headers=auth_headers).status_code == 200
    assert client.get(URL, headers=auth_headers).json()[0]["next_date"] == "2026-04-20"


@pytest.mark.parametrize(
    ("cambio", "conserva"),
    [({"amount": "900000.00"}, True), ({"type": "income"}, False), ({"moneda": "USD"}, False)],
)
def test_editar_suelta_el_vinculo_si_ya_no_puede_ser_ese_pago(
    client, auth_headers, db_session, make_account, cuenta, cat, regla, gasto, enlazar, cambio, conserva
):
    r, tx = regla(), gasto()
    enlazar(r, tx)
    cambio = dict(cambio)
    if moneda := cambio.pop("moneda", None):
        cambio["account_id"] = make_account(auth_headers, name="Dólares", currency=moneda)["id"]
    cuerpo = {"amount": "1000000.00", "type": "expense", "account_id": cuenta["id"], "category_id": cat["id"]}
    assert client.put(f"{TXS}{tx['id']}", json=cuerpo | cambio, headers=auth_headers).status_code == 200
    db_session.expire_all()
    fila = db_session.get(models.Transaction, tx["id"])
    assert (fila.recurring_rule_id == r["id"]) is conserva
    assert (fila.recurring_occurrence is not None) is conserva


def test_borrar_la_regla_deja_el_movimiento_sin_vinculo(client, auth_headers, db_session, regla, gasto, enlazar):
    r, tx = regla(), gasto()
    enlazar(r, tx)
    assert client.delete(f"{URL}{r['id']}", headers=auth_headers).status_code == 204
    db_session.expire_all()
    fila = db_session.get(models.Transaction, tx["id"])
    assert fila is not None and fila.recurring_rule_id is None


def test_borrar_el_usuario_con_un_enlace(db_session, regla, gasto, enlazar):
    r, tx = regla(), gasto()
    enlazar(r, tx)
    usuario = db_session.get(models.User, db_session.get(models.Transaction, tx["id"]).user_id)
    delete_user_cascade(db_session, usuario)
    db_session.flush()
    assert db_session.query(models.Transaction).filter_by(id=tx["id"]).first() is None
