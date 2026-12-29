"""Fase 54: el ingreso "Rendimientos" enlazado a su CDT y deshacer la redención
(docs/specs/fase_54_spec.md). "Hoy" = 2026-03-15 10:00 en Bogotá. Seam: `TestClient`."""

from decimal import Decimal

import pytest
import sqlalchemy as sa
from freezegun import freeze_time

from app.core.user_deletion import delete_user_cascade
from app.models import models
from tests.test_migracion_fechas_fase34 import _alembic, url_migrable  # noqa: F401 (fixture)

D = Decimal
CDTS = "/api/v1/cdts/"
TXS = "/api/v1/transactions/"


@pytest.fixture(autouse=True)
def _congelar():
    with freeze_time("2026-03-15T15:00:00Z"):
        yield


@pytest.fixture
def banco(make_account, auth_headers):
    return make_account(auth_headers, name="Banco", type="debit", balance="5000.00")


@pytest.fixture
def saldo(client, auth_headers, banco):
    return lambda: D(client.get(f"/api/v1/accounts/{banco['id']}", headers=auth_headers).json()["balance"])


@pytest.fixture
def redimido(client, auth_headers, banco):
    """CDT de 1.000 ya redimido; por defecto con 100 de interés en `banco`."""

    def _crear(final="1100.00", con_cuenta=True, **extra) -> dict:
        cuerpo = {"name": "CDT", "principal": "1000.00", "rate_ea": "10"}
        cuerpo |= {"opened_on": "2025-03-14", "maturity_on": "2026-03-14"} | extra
        cdt = client.post(CDTS, json=cuerpo, headers=auth_headers).json()
        destino = {"account_id": banco["id"]} if con_cuenta else {}
        r = client.post(
            f"{CDTS}{cdt['id']}/redeem",
            json={"final_amount": final, "redeemed_on": "2026-03-14"} | destino,
            headers=auth_headers,
        )
        assert r.status_code == 200, r.text
        return r.json()

    return _crear


@pytest.fixture
def ingreso(client, auth_headers):
    def _leer(cdt: dict) -> dict:
        [tx] = [
            t
            for t in client.get("/api/v1/movements/", headers=auth_headers).json()["items"]
            if t["kind"] == "transaction" and t["id"] == cdt["income_transaction_id"]
        ]
        return tx

    return _leer


@pytest.fixture
def editar(client, auth_headers):
    def _put(tx: dict, status=200, **cambios) -> dict:
        cuerpo = {c: tx[c] for c in ("amount", "type", "account_id", "category_id")} | cambios
        r = client.put(f"{TXS}{tx['id']}", json=cuerpo, headers=auth_headers)
        assert r.status_code == status, r.text
        return r.json()

    return _put


@pytest.fixture
def deshacer(client, auth_headers):
    def _llamar(cdt: dict, metodo="post", status=200, headers=None) -> dict:
        r = client.request(metodo, f"{CDTS}{cdt['id']}/undo-redeem", headers=headers or auth_headers)
        assert r.status_code == status, r.text
        return r.json()

    return _llamar


# --- El ingreso queda protegido -------------------------------------------------------


def test_redimir_enlaza_el_ingreso(client, auth_headers, redimido, ingreso):
    cdt = redimido()
    tx = ingreso(cdt)
    assert (tx["cdt_id"], D(tx["amount"])) == (cdt["id"], D("100"))
    lista = client.get(TXS, headers=auth_headers).json()["items"]
    assert [t["cdt_id"] for t in lista] == [cdt["id"]]


@pytest.mark.parametrize(("final", "con_cuenta"), [("1000.00", True), ("1100.00", False)])
def test_sin_interes_o_sin_cuenta_no_hay_ingreso(redimido, final, con_cuenta):
    assert redimido(final, con_cuenta)["income_transaction_id"] is None


def test_no_se_puede_borrar(client, auth_headers, redimido, saldo):
    cdt = redimido()
    r = client.delete(f"{TXS}{cdt['income_transaction_id']}", headers=auth_headers)
    assert r.status_code == 409 and "deshaz la redención" in r.json()["detail"]
    assert saldo() == D("6100")


@pytest.mark.parametrize(
    "cambio",
    [
        {"amount": "100.01"},
        {"type": "expense"},
        {"date": "2026-03-13"},
        {"date": "2026-03-14T18:00:00Z"},
        {"account_id": "otra"},
    ],
)
def test_no_se_puede_cambiar(make_account, auth_headers, redimido, ingreso, editar, saldo, cambio):
    if "account_id" in cambio:
        cambio = {"account_id": make_account(auth_headers, name="Otra")["id"]}
    cdt = redimido()
    antes = ingreso(cdt)
    editar(antes, status=409, description="no", **cambio)
    assert ingreso(cdt) == antes
    assert saldo() == D("6100")


@pytest.mark.parametrize("fecha", [{}, {"date": "2026-03-14"}])
def test_descripcion_y_categoria_si(make_category, auth_headers, redimido, ingreso, editar, fecha):
    cdt = redimido()
    antes = ingreso(cdt)
    otra = make_category(auth_headers, name="Inversiones", type="income")
    tx = editar(antes, description="Intereses", category_id=otra["id"], **fecha)
    assert (tx["description"], tx["category_id"], tx["cdt_id"]) == ("Intereses", otra["id"], cdt["id"])
    assert tx["date"] == antes["date"]


# --- Deshacer la redención ------------------------------------------------------------


def test_deshacer_revierte_capital_e_interes(client, auth_headers, banco, redimido, deshacer, saldo, db_session):
    cdt = redimido()
    previa = deshacer(cdt, "get")
    assert (previa["account_id"], previa["account_name"]) == (banco["id"], "Banco")
    assert (D(previa["amount"]), D(previa["balance_after"])) == (D("1100"), D("5000"))
    assert previa["unlinked_interest"] is None
    assert saldo() == D("6100")  # la previa no cambia nada

    vuelto = deshacer(cdt)
    assert (vuelto["status"], vuelto["redeemed_on"], vuelto["final_amount"]) == ("active", None, None)
    assert vuelto["income_transaction_id"] is None and vuelto["redeem_transfer_id"] is None
    assert saldo() == D("5000")
    assert client.get("/api/v1/movements/", headers=auth_headers).json()["total"] == 0
    reconciliada = client.post(f"/api/v1/accounts/{banco['id']}/reconcile", headers=auth_headers)
    assert reconciliada.status_code == 200 and saldo() == D("5000")


def test_deshacer_y_volver_a_redimir(client, auth_headers, banco, redimido, deshacer, ingreso, saldo):
    cdt = redimido()
    deshacer(cdt)
    cuerpo = {"final_amount": "1050.00", "account_id": banco["id"]}
    r = client.post(f"{CDTS}{cdt['id']}/redeem", json=cuerpo, headers=auth_headers)
    assert r.status_code == 200, r.text
    assert D(ingreso(r.json())["amount"]) == D("50")
    assert saldo() == D("6050")


def test_conserva_la_constitucion(client, auth_headers, banco, redimido, deshacer, saldo):
    cdt = redimido(source_account_id=banco["id"])
    assert saldo() == D("5100")
    assert deshacer(cdt)["source_account_id"] == banco["id"]
    assert saldo() == D("4000")


def test_deshacer_sin_cuenta_no_mueve_saldos(redimido, deshacer, saldo):
    cdt = redimido("900.00", con_cuenta=False)
    previa = deshacer(cdt, "get")
    assert (previa["account_id"], D(previa["amount"]), previa["balance_after"]) == (None, D("0"), None)
    assert deshacer(cdt)["status"] == "active"
    assert saldo() == D("5000")


def test_puede_dejar_la_cuenta_en_negativo(client, auth_headers, banco, make_category, redimido, deshacer, saldo):
    cdt = redimido()
    gasto = {"amount": "6000.00", "type": "expense", "account_id": banco["id"], "date": "2026-03-15"}
    gasto["category_id"] = make_category(auth_headers, name="Carro", type="expense")["id"]
    assert client.post(TXS, json=gasto, headers=auth_headers).status_code == 200
    assert D(deshacer(cdt, "get")["balance_after"]) == D("-1000")
    deshacer(cdt)
    assert saldo() == D("-1000")


def test_ingreso_sin_enlazar_se_queda(client, auth_headers, redimido, deshacer, saldo, db_session):
    cdt = redimido()
    tx_id = cdt["income_transaction_id"]
    db_session.get(models.Cdt, cdt["id"]).income_transaction_id = None
    db_session.commit()
    previa = deshacer(cdt, "get")
    assert (D(previa["amount"]), D(previa["unlinked_interest"])) == (D("1000"), D("100"))
    deshacer(cdt)
    assert saldo() == D("5100")
    assert client.delete(f"{TXS}{tx_id}", headers=auth_headers).status_code == 200  # ya es uno cualquiera
    assert saldo() == D("5000")


def test_deshacer_uno_vigente_ajeno_o_dos_veces(other_user, redimido, deshacer):
    cdt = redimido()
    for metodo in ("get", "post"):
        deshacer(cdt, metodo, 404, other_user["headers"])
    deshacer(cdt)
    for metodo in ("get", "post"):
        deshacer(cdt, metodo, 409)


def test_borrar_el_usuario_con_un_cdt_enlazado(db_session, redimido):
    cdt = redimido()
    usuario = db_session.get(models.User, db_session.get(models.Cdt, cdt["id"]).user_id)
    delete_user_cascade(db_session, usuario)
    db_session.flush()
    assert db_session.query(models.Cdt).count() == 0


# --- Migración ------------------------------------------------------------------------


def test_la_migracion_enlaza_solo_lo_que_no_es_ambiguo(url_migrable):  # noqa: F811
    _alembic(url_migrable, "upgrade", "d1f5b9c3e847")
    motor = sa.create_engine(url_migrable, poolclass=sa.pool.NullPool)
    dia = "2026-03-14 17:00:00+00:00"

    def insertar(conn, tabla: str, **valores) -> int:
        marcas = ", ".join(f":{c}" for c in valores)
        sql = f"INSERT INTO {tabla} ({', '.join(valores)}) VALUES ({marcas}) RETURNING id"
        return conn.execute(sa.text(sql), valores).scalar_one()

    try:
        with motor.begin() as conn:
            usuario = insertar(
                conn, "users", email="m54@example.com", full_name="M", weekly_summary_enabled=True, email_verified=False
            )
            cuenta = insertar(conn, "accounts", name="C", type="cash", currency="COP", user_id=usuario, balance=0)
            cat = insertar(conn, "categories", name="Rendimientos", type="income", user_id=usuario)

            def cdt(nombre: str, interes: int) -> int:
                fila = insertar(
                    conn,
                    "cdts",
                    user_id=usuario,
                    name=nombre,
                    currency="COP",
                    principal=1000,
                    rate_ea=10,
                    opened_on="2025-03-14",
                    maturity_on="2026-03-14",
                    status="redeemed",
                    redeemed_on="2026-03-14",
                    final_amount=1000 + interes,
                )
                insertar(
                    conn,
                    "transfers",
                    user_id=usuario,
                    to_account_id=cuenta,
                    cdt_id=fila,
                    amount_out=1000,
                    currency_out="COP",
                    amount_in=1000,
                    currency_in="COP",
                    date=dia,
                )
                return fila

            def tx(monto: int, **extra) -> int:
                base = {"currency": "COP", "type": "income", "date": dia, "user_id": usuario}
                base |= {"account_id": cuenta, "category_id": cat}
                return insertar(conn, "transactions", amount=monto, **(base | extra))

            esperado = {cdt("una", 100): tx(100)}
            esperado[cdt("editada", 110)] = None
            tx(111)
            esperado[cdt("otra-fecha", 120)] = None
            tx(120, date="2026-03-13 17:00:00+00:00")
            esperado[cdt("borrada", 130)] = None
            tx(130, deleted_at=dia)
            esperado[cdt("dos-ingresos", 140)] = None
            tx(140)
            tx(140)
            esperado[cdt("compartido-a", 150)] = None
            esperado[cdt("compartido-b", 150)] = None
            tx(150)
            esperado[cdt("sin-interes", 0)] = None

        _alembic(url_migrable, "upgrade", "e2a7c4b8d916")
        with motor.connect() as conn:
            assert dict(conn.execute(sa.text("SELECT id, income_transaction_id FROM cdts")).all()) == esperado
        _alembic(url_migrable, "downgrade", "-1")
        _alembic(url_migrable, "upgrade", "head")
    finally:
        motor.dispose()
