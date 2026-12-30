"""Fase 61: categorías que no cuentan en Analítica (docs/specs/fase_61_spec.md)."""

from decimal import Decimal as D

import pytest

SERIE = "/api/v1/dashboard/cashflow-series"
TX = "/api/v1/transactions/"
RANGO = {"start_date": "2026-03-01", "end_date": "2026-03-31"}


def ok(r):
    assert r.status_code in (200, 201), r.text
    return r.json()


@pytest.fixture
def mundo(client, auth_headers, make_account, make_category):
    """Salario 1000; arriendo 400; restaurante 100 con un reembolso de 30, en dos días de marzo."""

    class M:
        h = auth_headers
        cuenta = make_account(auth_headers, balance="5000.00")["id"]
        salario = make_category(auth_headers, name="Salario QA", type="income")["id"]
        arriendo = make_category(auth_headers, name="Arriendo QA", type="expense")["id"]
        restaurante = make_category(auth_headers, name="Restaurante QA", type="expense")["id"]

        def tx(self, categoria, monto, tipo="expense", dia="2026-03-10", **extra):
            body = {"amount": monto, "type": tipo, "date": dia, "account_id": self.cuenta, "category_id": categoria}
            return ok(client.post(TX, json=body | extra, headers=self.h))

        def serie(self, *excluidas, **extra):
            params = RANGO | extra | {"exclude_category_id": list(excluidas)}
            return ok(client.get(SERIE, params=params, headers=self.h))

        def totales(self, *excluidas, **extra):
            d = self.serie(*excluidas, **extra)
            return D(d["total_income"]), D(d["total_expense"]), D(d["net"]), d["savings_rate"]

    m = M()
    m.tx(m.salario, "1000.00", "income", "2026-03-05")
    m.tx(m.arriendo, "400.00")
    m.tx(m.restaurante, "100.00")
    m.tx(m.restaurante, "30.00", "income")
    return m


def test_sin_excluir_cuenta_todo(mundo):
    assert mundo.totales() == (D(1030), D(500), D(530), 51.5)


def test_excluir_quita_gastos_e_ingresos_de_la_categoria(mundo):
    assert mundo.totales(mundo.restaurante) == (D(1000), D(400), D(600), 60.0)


def test_excluir_varias_vacia_la_barra_de_ese_dia(mundo):
    d = mundo.serie(mundo.restaurante, mundo.arriendo)
    assert [b["date_label"] for b in d["buckets"]] == ["2026-03-05"]
    assert D(d["total_expense"]) == 0


def test_sin_ingresos_no_hay_tasa(mundo):
    assert mundo.totales(mundo.salario, mundo.restaurante) == (D(0), D(400), D(-400), None)


def test_lo_planeado_tambien_se_excluye(client, mundo):
    sobre = {"name": "Arriendo", "kind": "goal", "target_amount": "900.00", "account_id": mundo.cuenta}
    fondo = ok(client.post("/api/v1/funds/", json=sobre, headers=mundo.h))["id"]
    ok(client.post(f"/api/v1/funds/{fondo}/contributions", json={"amount": "200.00"}, headers=mundo.h))
    mundo.tx(mundo.arriendo, "200.00", fund_id=fondo)
    assert D(mundo.serie()["planned_expense"]) == D(200)
    assert D(mundo.serie(mundo.arriendo)["planned_expense"]) == D(0)


def test_se_combina_con_la_cuenta(mundo, make_account):
    otra = make_account(mundo.h, name="Otra", balance="100.00")["id"]
    assert mundo.totales(mundo.arriendo, account_id=otra) == (D(0), D(0), D(0), None)
    assert mundo.totales(mundo.arriendo, account_id=mundo.cuenta)[1] == D(100)


def test_un_id_desconocido_no_filtra_nada(mundo):
    assert mundo.totales(999999) == mundo.totales()


def test_la_lista_de_transacciones_y_su_total_excluyen_lo_mismo(client, mundo):
    params = RANGO | {"exclude_category_id": [mundo.restaurante, mundo.salario], "limit": 1}
    d = ok(client.get(TX, params=params, headers=mundo.h))
    assert d["total"] == 1
    assert [t["category_id"] for t in d["items"]] == [mundo.arriendo]
