"""Fase 53: lo pagado con sobres no consume el presupuesto, y aportes y retiros idempotentes
(docs/specs/fase_53_spec.md). "Hoy" = 2026-03-15 10:00 en Bogotá. Seam: `TestClient`."""

from decimal import Decimal

import pytest
from freezegun import freeze_time

from app.models import models

D = Decimal
FUNDS = "/api/v1/funds/"
TXS = "/api/v1/transactions/"
CLAVE = {"Idempotency-Key": "clave-1"}

pytestmark = pytest.mark.usefixtures("_congelar")


@pytest.fixture
def _congelar():
    with freeze_time("2026-03-15T15:00:00Z"):
        yield


@pytest.fixture
def cuenta(make_account, auth_headers):
    return make_account(auth_headers, balance="5000.00")


@pytest.fixture
def cat(make_category, auth_headers):
    return make_category(auth_headers, name="Seguros", type="expense")


@pytest.fixture
def sobre(client, auth_headers, cuenta):
    def _crear(saldo="80.00", **extra) -> dict:
        cuerpo = {"name": "Seguro", "kind": "goal", "account_id": cuenta["id"], "target_amount": "1000.00"}
        r = client.post(FUNDS, json=cuerpo | extra, headers=auth_headers)
        assert r.status_code == 200, r.text
        if D(saldo):
            r2 = client.post(f"{FUNDS}{r.json()['id']}/contributions", json={"amount": saldo}, headers=auth_headers)
            assert r2.status_code == 200, r2.text
        return r.json()

    return _crear


@pytest.fixture
def gasto(client, auth_headers, cuenta, cat):
    def _guardar(monto="100.00", tx: dict | None = None, **extra) -> dict:
        # Con `date` siempre: sin ella Postgres pone su `now()` real, no la hora congelada.
        cuerpo = {
            "amount": monto,
            "type": "expense",
            "date": "2026-03-14",
            "account_id": cuenta["id"],
            "category_id": cat["id"],
        } | extra
        if tx:
            r = client.put(f"{TXS}{tx['id']}", json=cuerpo, headers=auth_headers)
        else:
            r = client.post(TXS, json=cuerpo, headers=auth_headers)
        assert r.status_code == 200, r.text
        return r.json()

    return _guardar


@pytest.fixture
def presupuesto(client, auth_headers, cat):
    def _crear(limite="100.00", mes=3, moneda="COP") -> None:
        cuerpo = {"amount_limit": limite, "currency": moneda, "month": mes, "year": 2026, "category_id": cat["id"]}
        r = client.post("/api/v1/budgets/", json=cuerpo, headers=auth_headers)
        assert r.status_code == 200, r.text

    return _crear


@pytest.fixture
def progreso(client, auth_headers):
    def _leer(mes=3, moneda="COP") -> tuple:
        params = {"year": 2026, "month": mes, "currency": moneda}
        [fila] = client.get("/api/v1/dashboard/budgets-progress", params=params, headers=auth_headers).json()
        return D(str(fila["spent"])), D(str(fila["fund_covered"])), D(str(fila["remaining"])), fila["percentage"]

    return _leer


@pytest.fixture
def avisos(client, auth_headers):
    return lambda: [n["type"] for n in client.get("/api/v1/notifications/", headers=auth_headers).json()["items"]]


@pytest.fixture
def saldo(client, auth_headers):
    return lambda fondo: D(str(client.get(f"{FUNDS}{fondo['id']}", headers=auth_headers).json()["balance"]))


# --- Presupuestos -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("apartado", "esperado"),
    [
        ("80.00", (D("20"), D("80"), D("80"), 20.0)),
        ("500.00", (D("0"), D("100"), D("100"), 0.0)),
    ],
)
def test_solo_cuenta_lo_que_no_cubrio_el_sobre(presupuesto, sobre, gasto, progreso, apartado, esperado):
    presupuesto()
    gasto(fund_id=sobre(apartado)["id"])
    assert progreso() == esperado


def test_suma_gastos_con_y_sin_sobre(presupuesto, sobre, gasto, progreso):
    presupuesto()
    fondo = sobre("80.00")
    gasto("50.00", fund_id=fondo["id"])
    gasto("60.00", fund_id=fondo["id"])  # el sobre solo pone los 30 que quedaban
    gasto("15.00")
    assert progreso() == (D("45"), D("80"), D("55"), 45.0)


def test_editar_reajusta_y_quitar_el_sobre_vuelve_a_contar(presupuesto, sobre, gasto, progreso):
    presupuesto()
    tx = gasto(fund_id=sobre("80.00")["id"])
    gasto("50.00", tx=tx)
    assert progreso()[:2] == (D("0"), D("50"))
    otro = sobre("10.00", name="Otro")
    gasto("50.00", tx=tx, fund_id=otro["id"])
    assert progreso()[:2] == (D("40"), D("10"))
    gasto("50.00", tx=tx, fund_id=None)
    assert progreso()[:2] == (D("50"), D("0"))


def test_vale_para_meses_pasados(presupuesto, sobre, gasto, progreso):
    presupuesto(mes=2)
    gasto(fund_id=sobre("80.00")["id"], date="2026-02-10")
    assert progreso(mes=2)[:2] == (D("20"), D("80"))


def test_cada_moneda_por_separado(make_account, auth_headers, presupuesto, sobre, gasto, progreso):
    presupuesto()
    presupuesto(moneda="USD")
    dolares = make_account(auth_headers, name="USD", currency="USD", balance="500.00")
    gasto(fund_id=sobre("80.00")["id"])
    gasto("30.00", account_id=dolares["id"], fund_id=sobre("25.00", account_id=dolares["id"], name="Viaje")["id"])
    assert progreso()[:2] == (D("20"), D("80"))
    assert progreso(moneda="USD")[:2] == (D("5"), D("25"))


def test_bajar_un_gasto_de_un_sobre_archivado_no_descuenta_de_los_demas(
    client, auth_headers, presupuesto, sobre, gasto, progreso, avisos
):
    presupuesto()
    fondo = sobre("80.00")
    tx = gasto("80.00", fund_id=fondo["id"])
    assert client.post(f"{FUNDS}{fondo['id']}/archive", headers=auth_headers).status_code == 200
    gasto("30.00", tx=tx)  # el sobre archivado no se reajusta (Fase 36, D16)
    assert progreso()[:2] == (D("0"), D("30"))
    gasto("90.00")
    assert progreso()[:2] == (D("90"), D("30"))
    assert avisos() == ["budget_threshold_80"]


def test_borrar_el_sobre_vuelve_a_contar_todo(client, auth_headers, presupuesto, sobre, gasto, progreso):
    presupuesto()
    fondo = sobre("80.00")
    gasto(fund_id=fondo["id"])
    assert client.delete(f"{FUNDS}{fondo['id']}", headers=auth_headers).status_code == 204
    assert progreso()[:2] == (D("100"), D("0"))


def test_el_aviso_ignora_lo_cubierto_y_salta_por_el_resto(presupuesto, sobre, gasto, avisos):
    presupuesto()
    tx = gasto(fund_id=sobre("80.00")["id"])
    assert avisos() == []
    gasto("65.00")  # 20 + 65 = 85 %
    assert avisos() == ["budget_threshold_80"]
    gasto(tx=tx, fund_id=None)  # 100 + 65
    assert sorted(avisos()) == ["budget_threshold_100", "budget_threshold_80"]


def test_la_categoria_sigue_con_el_gasto_completo(client, auth_headers, presupuesto, sobre, gasto):
    presupuesto()
    gasto(fund_id=sobre("80.00")["id"])
    params = {"start_date": "2026-03-01", "end_date": "2026-03-15"}
    r = client.get("/api/v1/dashboard/category-distribution", params=params, headers=auth_headers)
    assert r.status_code == 200, r.text
    assert [D(str(f["total"])) for f in r.json()] == [D("100")]


# --- Aportes y retiros idempotentes ---------------------------------------------------


@pytest.fixture
def mover(client, auth_headers):
    def _post(fondo, ruta="contributions", monto="50.00", nota=None, cabecera=CLAVE, status=200, headers=None):
        r = client.post(
            f"{FUNDS}{fondo['id']}/{ruta}",
            json={"amount": monto, "note": nota},
            headers=(headers or auth_headers) | cabecera,
        )
        assert r.status_code == status, r.text
        return r.json()

    return _post


def test_reintentar_devuelve_el_mismo_movimiento(sobre, mover, saldo):
    fondo = sobre("0")
    assert mover(fondo, nota="prima") == mover(fondo, nota="prima")
    assert saldo(fondo) == D("50")


def test_reintentar_un_retiro_que_vacio_el_sobre(client, auth_headers, sobre, mover, saldo):
    fondo = sobre("50.00")
    primero = mover(fondo, "withdrawals")
    assert client.post(f"{FUNDS}{fondo['id']}/archive", headers=auth_headers).status_code == 200
    assert mover(fondo, "withdrawals") == primero
    assert saldo(fondo) == D("0")


def test_misma_clave_con_otros_datos_es_409(sobre, mover, saldo):
    fondo, otro = sobre("100.00"), sobre("100.00", name="Otro")
    mover(fondo)
    mover(fondo, monto="51.00", status=409)
    mover(fondo, nota="otra", status=409)
    mover(fondo, "withdrawals", status=409)
    mover(otro, status=409)
    assert (saldo(fondo), saldo(otro)) == (D("150"), D("100"))


def test_sin_clave_o_con_otra_cada_envio_cuenta(sobre, mover, saldo):
    fondo = sobre("0")
    mover(fondo, cabecera={})
    mover(fondo, cabecera={})
    mover(fondo)
    mover(fondo, cabecera={"Idempotency-Key": "clave-2"})
    assert saldo(fondo) == D("200")


def test_la_clave_es_por_usuario(client, make_account, register_and_login, sobre, mover, db_session):
    mover(sobre("0"))
    otra = register_and_login(email="otra53@example.com")["headers"]
    cuenta_ajena = make_account(otra, balance="100.00")
    ajeno = client.post(
        FUNDS,
        json={"name": "Suyo", "kind": "goal", "account_id": cuenta_ajena["id"], "target_amount": "10.00"},
        headers=otra,
    ).json()
    mover(ajeno, headers=otra)
    assert db_session.query(models.FundEntry).filter(models.FundEntry.idempotency_key == "clave-1").count() == 2


def test_clave_demasiado_larga_es_422(sobre, mover):
    mover(sobre("0"), cabecera={"Idempotency-Key": "x" * 256}, status=422)
