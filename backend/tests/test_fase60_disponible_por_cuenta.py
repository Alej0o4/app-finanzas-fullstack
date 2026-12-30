"""Fase 60: sobres y recurrentes pendientes por cuenta (docs/specs/fase_60_spec.md).

"Hoy" = 2026-03-15 10:00 en Bogotá (zona por defecto del usuario).
"""

from collections import defaultdict
from decimal import Decimal as D

import pytest
from freezegun import freeze_time

URL = "/api/v1/accounts/availability"
CAMPOS = {
    "balance": "accounts_total",
    "committed": "committed",
    "free_to_spend": "free_to_spend",
    "pending_recurring": "pending_recurring",
    "free_this_month": "free_this_month",
}


@pytest.fixture(autouse=True)
def _congelar():
    with freeze_time("2026-03-15T15:00:00Z"):
        yield


def ok(r):
    assert r.status_code in (200, 201), r.text
    return r.json()


@pytest.fixture
def cat(make_category, auth_headers):
    return make_category(auth_headers, name="Suscripciones", type="expense")


@pytest.fixture
def crear_sobre(client, auth_headers):
    def _factory(cuenta: dict, saldo: str) -> dict:
        body = {"name": "Seguro", "kind": "goal", "target_amount": "9000000.00", "account_id": cuenta["id"]}
        sobre = ok(client.post("/api/v1/funds/", json=body, headers=auth_headers))
        ruta = f"/api/v1/funds/{sobre['id']}/contributions"
        ok(client.post(ruta, json={"amount": saldo}, headers=auth_headers))
        return sobre

    return _factory


@pytest.fixture
def crear_regla(client, auth_headers, cat):
    def _factory(cuenta: dict, **extra) -> dict:
        body = {
            "name": "Suscripción",
            "type": "expense",
            "amount": "200000.00",
            "account_id": cuenta["id"],
            "category_id": cat["id"],
            "frequency": "monthly",
            "start_date": "2026-03-20",
        }
        return ok(client.post("/api/v1/recurring/", json=body | extra, headers=auth_headers))

    return _factory


@pytest.fixture
def cifras(client, auth_headers):
    def _leer() -> dict[int, tuple[D, ...]]:
        filas = ok(client.get(URL, headers=auth_headers))
        return {f["account_id"]: tuple(D(str(f[c])) for c in CAMPOS) for f in filas}

    return _leer


def test_sin_compromisos_todo_el_saldo_esta_libre(make_account, auth_headers, cifras):
    cuenta = make_account(auth_headers, balance="1000.00")
    assert cifras()[cuenta["id"]] == (D(1000), D(0), D(1000), D(0), D(1000))


def test_sobre_y_recurrente_solo_restan_en_su_cuenta(make_account, auth_headers, crear_sobre, crear_regla, cifras):
    con_sobre = make_account(auth_headers, name="A", balance="1000000.00")
    con_regla = make_account(auth_headers, name="B", balance="500000.00")
    crear_sobre(con_sobre, "300000.00")
    crear_regla(con_regla)
    assert cifras()[con_sobre["id"]] == (D(1000000), D(300000), D(700000), D(0), D(700000))
    assert cifras()[con_regla["id"]] == (D(500000), D(0), D(500000), D(200000), D(300000))


def test_puede_ser_negativo(client, make_account, auth_headers, cat, crear_sobre, cifras):
    cuenta = make_account(auth_headers, balance="1000.00")
    crear_sobre(cuenta, "800.00")
    gasto = {"amount": "500.00", "type": "expense", "account_id": cuenta["id"], "category_id": cat["id"]}
    ok(client.post("/api/v1/transactions/", json=gasto | {"date": "2026-03-15"}, headers=auth_headers))
    assert cifras()[cuenta["id"]] == (D(500), D(800), D(-300), D(0), D(-300))


def test_un_sobre_archivado_no_cuenta(client, make_account, auth_headers, crear_sobre, cifras):
    cuenta = make_account(auth_headers, balance="1000.00")
    sobre = crear_sobre(cuenta, "800.00")
    ruta = f"/api/v1/funds/{sobre['id']}"
    ok(client.post(f"{ruta}/withdrawals", json={"amount": "800.00"}, headers=auth_headers))
    ok(client.post(f"{ruta}/archive", headers=auth_headers))
    assert cifras()[cuenta["id"]][1] == D(0)


def test_la_suma_de_las_cuentas_es_la_cifra_del_dashboard(
    client, make_account, auth_headers, crear_sobre, crear_regla, cifras
):
    a = make_account(auth_headers, name="A", balance="1000000.00")
    b = make_account(auth_headers, name="B", balance="500000.00")
    usd = make_account(auth_headers, name="C", currency="USD", balance="100.00")
    sobre = crear_sobre(a, "250000.00")
    crear_sobre(b, "70000.00")
    crear_sobre(usd, "30.00")
    # Dos reglas sobre el mismo sobre (400000 - 250000), una suelta en otra cuenta y una en dólares.
    crear_regla(a, fund_id=sobre["id"])
    crear_regla(a, fund_id=sobre["id"], name="Otra")
    crear_regla(b)
    crear_regla(usd, amount="15.00")
    assert cifras()[a["id"]][3] == D(150000)

    filas = ok(client.get(URL, headers=auth_headers))
    resumen = ok(client.get("/api/v1/dashboard/summary", headers=auth_headers))
    for campo, del_dashboard in CAMPOS.items():
        suma = defaultdict(D)
        for fila in filas:
            suma[fila["currency"]] += D(str(fila[campo]))
        assert suma == {x["currency"]: D(str(x["total"])) for x in resumen[del_dashboard]}, campo


def test_solo_las_cuentas_propias(client, make_account, auth_headers, other_user):
    cuenta = make_account(auth_headers, balance="1000.00")
    ajenas = ok(client.get(URL, headers=other_user["headers"]))
    assert cuenta["id"] not in {f["account_id"] for f in ajenas}
    assert client.get(URL).status_code == 401
