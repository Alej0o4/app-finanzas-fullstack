"""Fase 47: aporte mensual fijo, reparto de un ingreso y tasa de ahorro (docs/specs/fase_47_spec.md).

"Hoy" = 2026-03-15 10:00 en Bogotá (zona por defecto del usuario). Seam: `TestClient`.
"""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from freezegun import freeze_time

from app.api import funds as router
from app.services.funds import asignar

D = Decimal
FONDOS = "/api/v1/funds/"
TX = "/api/v1/transactions/"

pytestmark = pytest.mark.usefixtures("_congelar")


@pytest.fixture
def _congelar():
    with freeze_time("2026-03-15T15:00:00Z"):
        yield


@pytest.fixture
def cuenta(make_account, auth_headers):
    return make_account(auth_headers, balance="1000000.00")


@pytest.fixture
def sueldo(make_category, auth_headers):
    return make_category(auth_headers, name="Sueldo", type="income")


@pytest.fixture
def comida(make_category, auth_headers):
    return make_category(auth_headers, name="Comida", type="expense")


@pytest.fixture
def crear_sobre(client, auth_headers, cuenta):
    def _factory(status_code: int = 200, **extra) -> dict:
        body = {"name": "Meta", "kind": "goal", "target_amount": "1000.00", "account_id": cuenta["id"]}
        resp = client.post(FONDOS, json=body | extra, headers=auth_headers)
        assert resp.status_code == status_code, resp.text
        return resp.json()

    return _factory


@pytest.fixture
def crear_tx(client, auth_headers, cuenta, sueldo):
    def _factory(amount: str = "1000.00", **extra) -> dict:
        body = {
            "amount": amount,
            "type": "income",
            "account_id": cuenta["id"],
            "category_id": sueldo["id"],
            "date": "2026-03-14",  # sin fecha usaría el now() real de Postgres, no el congelado
        }
        resp = client.post(TX, json=body | extra, headers=auth_headers)
        assert resp.status_code == 200, resp.text
        return resp.json()

    return _factory


@pytest.fixture
def leer(client, auth_headers):
    def _leer(sobre: dict) -> dict:
        resp = client.get(f"{FONDOS}{sobre['id']}", headers=auth_headers)
        assert resp.status_code == 200, resp.text
        return resp.json()

    return _leer


@pytest.fixture
def mover(client, auth_headers):
    def _mover(sobre: dict, monto: str, tipo: str = "contributions") -> None:
        r = client.post(f"{FONDOS}{sobre['id']}/{tipo}", json={"amount": monto}, headers=auth_headers)
        assert r.status_code == 200, r.text

    return _mover


@pytest.fixture
def proponer(client, auth_headers):
    def _proponer(tx: dict) -> list[tuple[int, Decimal, Decimal]]:
        """[(fund_id, cuota pendiente, monto propuesto)]"""
        r = client.get(f"{FONDOS}split-proposal", params={"transaction_id": tx["id"]}, headers=auth_headers)
        assert r.status_code == 200, r.text
        assert r.json()["transaction_id"] == tx["id"]
        assert D(str(r.json()["income"])) == D(str(tx["amount"]))
        return [(i["fund_id"], D(str(i["suggested"])), D(str(i["amount"]))) for i in r.json()["items"]]

    return _proponer


@pytest.fixture
def repartir(client, auth_headers):
    def _repartir(tx: dict, *items: tuple[int, str], headers: dict | None = None):
        body = {"transaction_id": tx["id"], "items": [{"fund_id": f, "amount": a} for f, a in items]}
        return client.post(f"{FONDOS}split", json=body, headers=headers or auth_headers)

    return _repartir


def _cuota(sobre: dict) -> Decimal | None:
    valor = sobre["required_contribution"]
    return None if valor is None else D(str(valor))


class TestAporteMensual:
    def test_baja_con_los_aportes_y_vuelve_con_los_retiros(self, crear_sobre, leer, mover):
        s = crear_sobre(monthly_contribution="200.00")
        assert _cuota(s) == D("200")
        mover(s, "150.00")
        assert _cuota(leer(s)) == D("50")
        mover(s, "50.00")
        cumplida = leer(s)
        assert cumplida["required_contribution"] is None
        assert D(str(cumplida["next_month_contribution"])) == D("200")
        mover(s, "30.00", "withdrawals")
        assert _cuota(leer(s)) == D("30")

    def test_el_mes_siguiente_pide_la_cuota_completa(self, crear_sobre, leer, mover, monkeypatch):
        s = crear_sobre(monthly_contribution="200.00")
        mover(s, "200.00")
        monkeypatch.setattr(router, "_ahora", lambda: datetime(2026, 4, 2, 15, tzinfo=UTC))
        assert _cuota(leer(s)) == D("200")

    def test_no_pide_mas_de_lo_que_falta_para_la_meta(self, crear_sobre, leer, mover):
        s = crear_sobre(target_amount="100.00", monthly_contribution="80.00")
        mover(s, "70.00")
        assert _cuota(leer(s)) == D("10")  # del aporte faltan 10; de la meta, 30
        mover(s, "25.00")
        assert leer(s)["required_contribution"] is None
        corto = crear_sobre(target_amount="50.00", monthly_contribution="80.00")
        assert _cuota(corto) == D("50")
        mover(corto, "50.00")
        assert leer(corto)["required_contribution"] is None
        assert leer(corto)["next_month_contribution"] is None

    def test_emergencia_sin_historial_no_tiene_tope(self, crear_sobre):
        s = crear_sobre(kind="emergency", target_amount=None, target_months=3, monthly_contribution="500.00")
        assert s["target_amount"] is None
        assert _cuota(s) == D("500")

    def test_gastar_del_sobre_no_infla_la_cuota(self, crear_sobre, leer, mover, crear_tx, comida):
        s = crear_sobre(monthly_contribution="200.00")
        mover(s, "200.00")
        crear_tx("120.00", type="expense", category_id=comida["id"], fund_id=s["id"])
        despues = leer(s)
        assert D(str(despues["balance"])) == D("80")
        assert despues["required_contribution"] is None

    @pytest.mark.parametrize("extra", [{"monthly_contribution": "0"}, {"monthly_contribution": "-1"}])
    def test_debe_ser_positivo(self, crear_sobre, extra):
        crear_sobre(422, **extra)

    def test_aporte_y_fecha_no_van_juntos(self, client, auth_headers, crear_sobre):
        crear_sobre(422, monthly_contribution="10.00", target_date="2026-09-01")
        s = crear_sobre(monthly_contribution="10.00")

        def editar(**body):
            return client.put(f"{FONDOS}{s['id']}", json=body, headers=auth_headers)

        assert editar(target_date="2026-09-01").status_code == 422
        r = editar(target_date="2026-09-01", monthly_contribution=None)
        assert r.status_code == 200
        assert r.json()["monthly_contribution"] is None
        assert editar(monthly_contribution="10.00").status_code == 422
        r = editar(target_date=None, monthly_contribution="10.00")
        assert r.status_code == 200
        assert D(str(r.json()["monthly_contribution"])) == D("10")


class TestAsignar:
    @pytest.mark.parametrize(
        ("ingreso", "esperado"),
        [("100", ["50", "30", "20"]), ("60", ["50", "10", "0"]), ("50", ["50", "0", "0"]), ("7.5", ["7.5", "0", "0"])],
    )
    def test_agota_el_ingreso_en_orden(self, ingreso, esperado):
        assert asignar(D(ingreso), [D("50"), D("30"), D("20")]) == [D(e) for e in esperado]


class TestPropuesta:
    def test_prioridad_y_tope_por_el_ingreso(self, crear_sobre, crear_tx, proponer):
        sin_fecha = crear_sobre(monthly_contribution="100.00")
        lejos = crear_sobre(target_amount="600.00", target_date="2026-09-15")  # 100 al mes
        cerca = crear_sobre(target_amount="300.00", target_date="2026-04-20")  # 300
        emergencia = crear_sobre(kind="emergency", monthly_contribution="200.00")
        crear_sobre(name="Sin plan")  # ni fecha ni aporte: nada que proponer
        assert proponer(crear_tx("550.00")) == [
            (emergencia["id"], D("200"), D("200")),
            (cerca["id"], D("300"), D("300")),
            (lejos["id"], D("100"), D("50")),
            (sin_fecha["id"], D("100"), D("0")),
        ]

    def test_el_segundo_ingreso_propone_lo_que_falta(self, crear_sobre, crear_tx, proponer, repartir):
        a, b = crear_sobre(monthly_contribution="100.00"), crear_sobre(monthly_contribution="50.00")
        tx = crear_tx()
        assert repartir(tx, (a["id"], "100.00"), (b["id"], "20.00")).status_code == 204
        assert proponer(crear_tx()) == [(b["id"], D("30"), D("30"))]

    def test_ingresos_que_no_proponen(self, crear_sobre, crear_tx, proponer, repartir, comida):
        s = crear_sobre(monthly_contribution="100.00")
        for extra in (
            {"category_id": comida["id"]},  # reembolso
            {"category_id": comida["id"], "type": "expense"},
            {"date": "2026-02-28"},
        ):
            tx = crear_tx(**extra)
            assert proponer(tx) == []
            assert repartir(tx, (s["id"], "10.00")).status_code == 422

    def test_el_mes_es_el_de_la_zona_del_usuario(self, crear_sobre, crear_tx, proponer, monkeypatch):
        crear_sobre(monthly_contribution="100.00")
        marzo, abril = crear_tx(date="2026-03-31"), crear_tx(date="2026-04-01")
        # 31 de marzo, 22:00 en Bogotá: en UTC ya es abril.
        monkeypatch.setattr(router, "_ahora", lambda: datetime(2026, 4, 1, 3, tzinfo=UTC))
        assert len(proponer(marzo)) == 1
        assert proponer(abril) == []

    def test_sobres_que_no_entran(
        self, client, auth_headers, make_account, crear_sobre, crear_tx, proponer, mover, comida
    ):
        otra = make_account(auth_headers, name="Otra", balance="500.00")
        crear_sobre(account_id=otra["id"], monthly_contribution="100.00")
        archivado = crear_sobre(monthly_contribution="100.00")
        assert client.post(f"{FONDOS}{archivado['id']}/archive", headers=auth_headers).status_code == 200
        pagado = crear_sobre(target_amount="80.00", target_date="2026-03-20")
        repuesto = crear_sobre(monthly_contribution="100.00")
        for sobre, monto in ((pagado, "80.00"), (repuesto, "40.00")):
            mover(sobre, monto)
            crear_tx(monto, type="expense", category_id=comida["id"], fund_id=sobre["id"])
        # Vaciado por sus gastos: el de fecha quedó pagado; el de aporte mensual se sigue llenando.
        assert proponer(crear_tx()) == [(repuesto["id"], D("60"), D("60"))]

    def test_transaccion_ajena_inexistente_o_borrada(self, client, auth_headers, other_user, crear_tx, repartir):
        tx = crear_tx()
        url = f"{FONDOS}split-proposal"
        assert client.get(url, params={"transaction_id": tx["id"]}, headers=other_user["headers"]).status_code == 404
        assert client.get(url, params={"transaction_id": 999999}, headers=auth_headers).status_code == 404
        assert repartir(tx, (1, "1.00"), headers=other_user["headers"]).status_code == 404
        client.delete(f"{TX}{tx['id']}", headers=auth_headers)
        assert client.get(url, params={"transaction_id": tx["id"]}, headers=auth_headers).status_code == 404


class TestRepartir:
    def test_crea_un_aporte_por_sobre_sin_mover_la_cuenta(
        self, client, auth_headers, cuenta, crear_sobre, crear_tx, repartir, leer
    ):
        a, sin_plan = crear_sobre(monthly_contribution="100.00"), crear_sobre()
        tx = crear_tx("500.00")
        r = repartir(tx, (sin_plan["id"], "400.00"), (a["id"], "100.00"))
        assert r.status_code == 204, r.text
        for s in (a, sin_plan):
            (entrada,) = leer(s)["entries"]
            assert (entrada["type"], entrada["transaction_id"], entrada["period"]) == ("contribution", None, "2026-03")
        assert D(str(leer(a)["balance"])) == D("100")
        assert D(str(leer(sin_plan)["balance"])) == D("400")
        saldo = client.get(f"/api/v1/accounts/{cuenta['id']}", headers=auth_headers).json()["balance"]
        assert D(str(saldo)) == D("1000500")

    def test_borrar_el_ingreso_no_deshace_los_aportes(
        self, client, auth_headers, crear_sobre, crear_tx, repartir, leer
    ):
        s, tx = crear_sobre(), crear_tx()
        assert repartir(tx, (s["id"], "100.00")).status_code == 204
        assert client.delete(f"{TX}{tx['id']}", headers=auth_headers).status_code == 200
        assert D(str(leer(s)["balance"])) == D("100")

    def test_si_un_sobre_falla_no_se_aporta_a_ninguno(
        self, client, auth_headers, make_account, other_user, crear_sobre, crear_tx, repartir, leer
    ):
        bueno = crear_sobre()
        otra = make_account(auth_headers, name="Otra", balance="500.00")
        de_otra_cuenta = crear_sobre(account_id=otra["id"])
        archivado = crear_sobre()
        client.post(f"{FONDOS}{archivado['id']}/archive", headers=auth_headers)
        cuenta_ajena = make_account(other_user["headers"], balance="1.00")
        ajeno = client.post(
            FONDOS,
            json={"name": "Ajeno", "kind": "goal", "target_amount": "10.00", "account_id": cuenta_ajena["id"]},
            headers=other_user["headers"],
        ).json()
        tx = crear_tx()
        for malo, codigo in ((de_otra_cuenta, 422), (archivado, 409), (ajeno, 404)):
            assert repartir(tx, (bueno["id"], "10.00"), (malo["id"], "10.00")).status_code == codigo
        assert D(str(leer(bueno)["balance"])) == D("0")

    def test_validaciones_del_monto(self, crear_sobre, crear_tx, repartir):
        a, b = crear_sobre(), crear_sobre()
        tx = crear_tx("100.00")
        assert repartir(tx).status_code == 422
        assert repartir(tx, (a["id"], "0")).status_code == 422
        assert repartir(tx, (a["id"], "10.00"), (a["id"], "10.00")).status_code == 422
        assert repartir(tx, (a["id"], "60.00"), (b["id"], "40.01")).status_code == 422
        assert repartir(tx, (a["id"], "60.00"), (b["id"], "40.00")).status_code == 204

    def test_reintentar_con_la_misma_clave_no_aporta_dos_veces(
        self, auth_headers, crear_sobre, crear_tx, repartir, leer
    ):
        s, tx = crear_sobre(), crear_tx("100.00")
        h = auth_headers | {"Idempotency-Key": "reparto-1"}
        # Un intento rechazado no gasta la clave.
        assert repartir(tx, (s["id"], "100.01"), headers=h).status_code == 422
        for _ in range(2):
            assert repartir(tx, (s["id"], "80.00"), headers=h).status_code == 204
        assert repartir(tx, (s["id"], "70.00"), headers=h).status_code == 409
        assert D(str(leer(s)["balance"])) == D("80")


class TestTasaDeAhorro:
    @pytest.fixture
    def cuenta(self, make_account, auth_headers):
        return make_account(auth_headers, balance="1000000.00")

    @pytest.fixture
    def tasa(self, client, auth_headers):
        def _leer(**params):
            r = client.get("/api/v1/dashboard/summary", params=params, headers=auth_headers)
            assert r.status_code == 200, r.text
            return r.json()["savings_rate"]

        return _leer

    def test_sin_ingresos_es_null(self, crear_tx, comida, tasa):
        assert tasa() is None
        crear_tx("50.00", type="expense", category_id=comida["id"])
        assert tasa() is None

    @pytest.mark.parametrize(
        ("gasto", "esperada"), [("770.00", 23.0), ("1300.00", -30.0), ("1000.00", 0.0), ("333.33", 66.7)]
    )
    def test_porcentaje_no_gastado(self, crear_tx, comida, tasa, gasto, esperada):
        crear_tx("1000.00")
        crear_tx(gasto, type="expense", category_id=comida["id"])
        assert tasa() == esperada

    def test_solo_moneda_principal_y_el_mes_pedido(self, make_account, auth_headers, crear_tx, comida, tasa):
        usd = make_account(auth_headers, name="USD", balance="100.00", currency="USD", highlighted=True)
        crear_tx("1000.00")
        crear_tx("50.00", type="expense", category_id=comida["id"], account_id=usd["id"])
        crear_tx("200.00", date="2026-02-10")
        crear_tx("150.00", type="expense", category_id=comida["id"], date="2026-02-11")
        assert tasa() == 100.0
        assert tasa(year=2026, month=2) == 25.0


class TestTasaDeAhorroEnAnalitica:
    """Fase 49: la misma tasa en `cashflow-series`, sobre los totales del rango pedido."""

    @pytest.fixture
    def serie(self, client, auth_headers):
        def _leer(start_date="2026-03-01", end_date="2026-03-15", **params):
            params |= {"start_date": start_date, "end_date": end_date, "period": "month"}
            r = client.get("/api/v1/dashboard/cashflow-series", params=params, headers=auth_headers)
            assert r.status_code == 200, r.text
            return r.json()["savings_rate"]

        return _leer

    def test_sin_ingresos_es_null(self, crear_tx, comida, serie):
        assert serie() is None
        crear_tx("50.00", type="expense", category_id=comida["id"])
        assert serie() is None

    @pytest.mark.parametrize(
        ("gasto", "esperada"), [("770.00", 23.0), ("1300.00", -30.0), ("1000.00", 0.0), ("333.33", 66.7)]
    )
    def test_igual_que_el_dashboard_en_el_mismo_mes(
        self, client, auth_headers, crear_tx, comida, serie, gasto, esperada
    ):
        crear_tx("1000.00")
        crear_tx(gasto, type="expense", category_id=comida["id"])
        resumen = client.get("/api/v1/dashboard/summary", headers=auth_headers).json()
        assert serie() == resumen["savings_rate"] == esperada

    def test_varios_meses_usa_los_totales_y_no_el_promedio(self, crear_tx, comida, serie):
        crear_tx("3000.00", date="2026-02-10")
        crear_tx("1000.00")
        crear_tx("1000.00", type="expense", category_id=comida["id"])
        # Febrero 100 % y marzo 0 %: el promedio daría 50.
        assert serie(start_date="2026-01-01") == 75.0
        assert serie() == 0.0

    def test_por_cuenta_y_por_moneda(self, make_account, auth_headers, crear_tx, comida, cuenta, serie):
        otra = make_account(auth_headers, name="Otra", balance="1000.00")
        usd = make_account(auth_headers, name="USD", balance="100.00", currency="USD")
        crear_tx("1000.00")
        crear_tx("400.00", type="expense", category_id=comida["id"], account_id=otra["id"])
        crear_tx("100.00", account_id=usd["id"])
        crear_tx("90.00", type="expense", category_id=comida["id"], account_id=usd["id"])
        assert serie() == 60.0
        assert serie(account_id=cuenta["id"]) == 100.0
        assert serie(account_id=otra["id"]) is None
        assert serie(currency="USD") == 10.0

    def test_aportar_a_un_sobre_no_la_cambia_y_gastar_de_el_si(self, crear_tx, crear_sobre, mover, comida, serie):
        crear_tx("1000.00")
        s = crear_sobre()
        mover(s, "200.00")
        assert serie() == 100.0
        crear_tx("100.00", type="expense", category_id=comida["id"], fund_id=s["id"])
        assert serie() == 90.0
