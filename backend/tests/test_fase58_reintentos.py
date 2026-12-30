"""Fase 58: reintentos, moneda equivocada y cuentas que cambian a la vez (docs/specs/fase_58_spec.md)."""

from decimal import Decimal as D

import pytest

from app.models import models

API = "/api/v1"


def _ok(r, code=200):
    assert r.status_code == code, f"{r.request.method} {r.request.url} -> {r.status_code} {r.text}"
    return r.json() if r.content else None


def _saldos(client, h):
    return {c["id"]: D(c["balance"]) for c in _ok(client.get(f"{API}/accounts/", headers=h))}


def _total(client, h):
    return _ok(client.get(f"{API}/movements/", headers=h))["total"]


@pytest.fixture
def cuentas(auth_headers, make_account):
    """La cuenta que crea el registro no estorba: siempre se manda `account_id`."""
    a = make_account(auth_headers, name="A", balance="1000.00")
    b = make_account(auth_headers, name="B", balance="0")
    usd = make_account(auth_headers, name="USD", balance="100.00", currency="USD")
    return a["id"], b["id"], usd["id"]


class TestReintentarUnaTransferencia:
    """D58-2, D58-7 y D58-8."""

    @pytest.fixture(autouse=True)
    def _base(self, client, auth_headers, cuentas):
        self.client, self.h, (self.a, self.b, self.usd) = client, auth_headers, cuentas
        self.body = {"from_account_id": self.a, "to_account_id": self.b, "amount_out": "300", "date": "2026-12-01"}

    def crear(self, clave="k1", code=200, **cambios):
        h = self.h | ({"Idempotency-Key": clave} if clave else {})
        return _ok(self.client.post(f"{API}/transfers/", headers=h, json=self.body | cambios), code)

    def test_repetir_el_envio_no_transfiere_dos_veces(self):
        una, otra = self.crear(), self.crear()
        assert una["id"] == otra["id"]
        assert _saldos(self.client, self.h)[self.a] == D(700)
        assert _total(self.client, self.h) == 1

    def test_la_misma_clave_con_otro_monto_es_409(self):
        self.crear()
        self.crear(amount_out="400", code=409)
        assert _saldos(self.client, self.h)[self.a] == D(700)

    def test_sin_clave_o_con_otra_son_dos_transferencias(self):
        ids = {self.crear(clave)["id"] for clave in (None, None, "k1", "k2")}
        assert len(ids) == 4

    def test_despues_de_editarla_devuelve_la_editada(self):
        t = self.crear()
        _ok(self.client.put(f"{API}/transfers/{t['id']}", headers=self.h, json=self.body | {"amount_out": "500"}))
        assert D(self.crear()["amount_out"]) == D(500)
        assert _saldos(self.client, self.h)[self.a] == D(500)

    def test_la_clave_es_de_cada_usuario(self, register_and_login, make_account):
        self.crear()
        otro = register_and_login(email="otro58@example.com")["headers"]
        x, y = (make_account(otro, name=n, balance="1000.00")["id"] for n in "XY")
        body = self.body | {"from_account_id": x, "to_account_id": y}
        _ok(self.client.post(f"{API}/transfers/", headers=otro | {"Idempotency-Key": "k1"}, json=body))
        assert _saldos(self.client, otro)[x] == D(700)


class TestMonedaDistintaDeLaCuenta:
    """D58-5, D58-9 y D58-10 (decisión 10)."""

    @pytest.fixture(autouse=True)
    def _base(self, client, auth_headers, cuentas, make_category):
        self.client, self.h, (self.a, self.b, self.usd) = client, auth_headers, cuentas
        cat = make_category(auth_headers, name="g", type="expense")["id"]
        self.body = {"account_id": self.a, "category_id": cat, "type": "expense", "amount": "40", "date": "2026-12-01"}

    def crear(self, code=200, headers=None, **cambios):
        h = self.h | (headers or {})
        return _ok(self.client.post(f"{API}/transactions/", headers=h, json=self.body | cambios), code)

    def editar(self, tx, code=200, **cambios):
        r = self.client.put(f"{API}/transactions/{tx['id']}", headers=self.h, json=self.body | cambios)
        return _ok(r, code)

    @pytest.mark.parametrize(("cuenta", "moneda"), [("a", "USD"), ("usd", "COP")])
    def test_crear_con_otra_moneda_no_guarda_nada(self, cuenta, moneda):
        antes = _saldos(self.client, self.h)
        self.crear(422, account_id=getattr(self, cuenta), currency=moneda)
        assert (_saldos(self.client, self.h), _total(self.client, self.h)) == (antes, 0)

    def test_sin_moneda_usa_la_de_la_cuenta(self):
        assert self.crear(account_id=self.usd)["currency"] == "USD"
        assert self.crear(account_id=self.usd, currency="USD")["currency"] == "USD"

    def test_editar_con_otra_moneda_no_cambia_nada(self):
        tx = self.crear()
        self.editar(tx, 422, currency="USD", amount="90")
        self.editar(tx, 422, account_id=self.usd, currency="COP", amount="90")
        assert _saldos(self.client, self.h) == {self.a: D(960), self.b: D(0), self.usd: D(100)} | {
            k: v for k, v in _saldos(self.client, self.h).items() if k not in (self.a, self.b, self.usd)
        }

    def test_mover_a_otra_moneda_sin_mandarla_sigue_funcionando(self):
        assert self.editar(self.crear(), account_id=self.usd)["currency"] == "USD"

    def test_reintentar_algo_guardado_devuelve_el_original(self, db_session):
        clave = {"Idempotency-Key": "k1"}
        tx = self.crear(headers=clave, currency="COP")
        db_session.query(models.Account).filter_by(id=self.a).update({"currency": "EUR"})
        db_session.commit()
        assert self.crear(headers=clave, currency="COP")["id"] == tx["id"]


def test_las_cuentas_salen_siempre_en_el_mismo_orden(client, auth_headers, cuentas):
    _ok(client.put(f"{API}/accounts/{cuentas[0]}", headers=auth_headers, json={"name": "Z", "type": "cash"}))
    ids = [c["id"] for c in _ok(client.get(f"{API}/accounts/", headers=auth_headers))]
    assert ids == sorted(ids)


class TestLeerUnaTransaccion:
    """D58-12."""

    def test_trae_lo_mismo_que_la_lista_y_404_si_no_es_suya(
        self, client, auth_headers, cuentas, make_category, register_and_login
    ):
        cat = make_category(auth_headers, name="g", type="expense")["id"]
        body = {"account_id": cuentas[0], "category_id": cat, "type": "expense", "amount": "40"}
        tx = _ok(client.post(f"{API}/transactions/", headers=auth_headers, json=body))
        url = f"{API}/transactions/{tx['id']}"
        [de_la_lista] = _ok(client.get(f"{API}/transactions/", headers=auth_headers))["items"]
        assert _ok(client.get(url, headers=auth_headers)) == de_la_lista
        _ok(client.get(url, headers=register_and_login(email="ajeno58@example.com")["headers"]), 404)
        _ok(client.delete(url, headers=auth_headers))
        _ok(client.get(url, headers=auth_headers), 404)
