"""Fase 42 (D42-1, D42-2): `GET /dashboard/category-monthly-average` y `net` por bucket de
`cashflow-series`. Seam: `TestClient`. "Hoy" congelado: 2026-03-15 10:00 Bogotá."""

from decimal import Decimal

import pytest
from freezegun import freeze_time

D = Decimal
TX = "/api/v1/transactions/"
PROM = "/api/v1/dashboard/category-monthly-average"
DIST = "/api/v1/dashboard/category-distribution"
SERIE = "/api/v1/dashboard/cashflow-series"
AHORA = "2026-03-15T15:00:00Z"

pytestmark = pytest.mark.usefixtures("_congelar")


@pytest.fixture
def _congelar():
    with freeze_time(AHORA):
        yield


@pytest.fixture
def base(client, auth_headers, make_account, make_category):
    cop = make_account(auth_headers, name="COP", currency="COP", balance="10000000.00")
    cat = make_category(auth_headers, name="Comida", type="expense")

    def tx(monto, fecha, tipo="expense", cuenta=None, categoria=None):
        r = client.post(
            TX,
            json={
                "amount": monto,
                "type": tipo,
                "account_id": (cuenta or cop)["id"],
                "category_id": (categoria or cat)["id"],
                "date": fecha,
            },
            headers=auth_headers,
        )
        assert r.status_code == 200, r.text

    return {"cop": cop, "cat": cat, "tx": tx}


def _prom(client, headers, cat, period_start="2026-03-01", **extra):
    r = client.get(PROM, params={"category_id": cat["id"], "period_start": period_start, **extra}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_seis_meses_completos(client, auth_headers, base):
    # Ventana: sep-2025 a feb-2026. Gasto solo en algunos meses; los vacíos cuentan 0.
    base["tx"]("600.00", "2025-09-10")
    base["tx"]("300.00", "2025-12-10")
    base["tx"]("300.00", "2026-02-27")
    r = _prom(client, auth_headers, base["cat"])
    assert r["category_id"] == base["cat"]["id"]
    assert (D(r["average"]), r["months"]) == (D("200"), 6)


def test_historia_anterior_a_la_ventana_no_suma_pero_fija_seis_meses(client, auth_headers, base):
    base["tx"]("5000.00", "2025-01-10")  # fuera de la ventana
    base["tx"]("60.00", "2026-02-10")
    r = _prom(client, auth_headers, base["cat"])
    assert (D(r["average"]), r["months"]) == (D("10"), 6)


def test_menos_de_seis_meses_divide_entre_meses_desde_el_primer_movimiento(client, auth_headers, base):
    base["tx"]("90.00", "2025-12-20")  # dic, ene, feb => 3 meses
    base["tx"]("30.00", "2026-02-01")
    r = _prom(client, auth_headers, base["cat"])
    assert (D(r["average"]), r["months"]) == (D("40"), 3)


def test_primer_movimiento_en_el_ultimo_mes_de_la_ventana_da_un_mes(client, auth_headers, base):
    base["tx"]("50.00", "2026-02-28")
    r = _prom(client, auth_headers, base["cat"])
    assert (D(r["average"]), r["months"]) == (D("50"), 1)


def test_sin_historia_previa_es_null(client, auth_headers, base):
    base["tx"]("500.00", "2026-03-05")  # solo el mes visto
    r = _prom(client, auth_headers, base["cat"])
    assert r["average"] is None
    assert r["months"] == 0


def test_no_incluye_el_mes_visto_ni_posteriores(client, auth_headers, base):
    base["tx"]("100.00", "2026-02-10")
    base["tx"]("9999.00", "2026-03-10")
    assert D(_prom(client, auth_headers, base["cat"])["average"]) == D("100")
    # period_start en el mes siguiente: ahora marzo sí entra a la ventana (feb y mar = 2 meses).
    r = _prom(client, auth_headers, base["cat"], period_start="2026-04-01")
    assert (D(r["average"]), r["months"]) == (D("5049.5"), 2)


def test_period_start_a_mitad_de_mes_usa_el_mes_que_lo_contiene(client, auth_headers, base):
    base["tx"]("100.00", "2026-02-10")
    base["tx"]("700.00", "2026-03-02")
    a = _prom(client, auth_headers, base["cat"], period_start="2026-03-20")
    assert (D(a["average"]), a["months"]) == (D("100"), 1)


def test_filtra_por_moneda_y_cuenta(client, auth_headers, base, make_account):
    usd = make_account(auth_headers, name="USD", currency="USD", balance="1000.00")
    otra = make_account(auth_headers, name="COP2", currency="COP", balance="1000000.00")
    base["tx"]("120.00", "2026-02-10")
    base["tx"]("60.00", "2026-02-11", cuenta=otra)
    base["tx"]("6.00", "2026-02-12", cuenta=usd)
    assert D(_prom(client, auth_headers, base["cat"], currency="COP")["average"]) == D("180")
    assert D(_prom(client, auth_headers, base["cat"], account_id=base["cop"]["id"], currency="COP")["average"]) == D(
        "120"
    )
    assert D(_prom(client, auth_headers, base["cat"], currency="USD")["average"]) == D("6")
    assert _prom(client, auth_headers, base["cat"], currency="EUR")["average"] is None


def test_type_income_y_neto(client, auth_headers, base):
    base["tx"]("100.00", "2026-02-10")
    base["tx"]("40.00", "2026-02-11", tipo="income")
    assert D(_prom(client, auth_headers, base["cat"], currency="COP")["average"]) == D("100")
    assert D(_prom(client, auth_headers, base["cat"], currency="COP", type="income")["average"]) == D("40")
    assert D(_prom(client, auth_headers, base["cat"], currency="COP", neto="true")["average"]) == D("60")


def test_type_income_sin_ingresos_previos_es_null(client, auth_headers, base):
    base["tx"]("100.00", "2026-02-10")
    assert _prom(client, auth_headers, base["cat"], currency="COP", type="income")["average"] is None


def test_excluye_transferencias(client, auth_headers, base, make_account):
    otra = make_account(auth_headers, name="Otra", currency="COP", balance="0.00")
    base["tx"]("100.00", "2026-02-10")
    r = client.post(
        "/api/v1/transfers/",
        json={
            "from_account_id": base["cop"]["id"],
            "to_account_id": otra["id"],
            "amount_out": "5000.00",
            "date": "2026-02-12",
        },
        headers=auth_headers,
    )
    assert r.status_code in (200, 201), r.text
    r = _prom(client, auth_headers, base["cat"], currency="COP")
    assert (D(r["average"]), r["months"]) == (D("100"), 1)


def test_categoria_ajena_y_cuenta_ajena_son_404(client, auth_headers, other_user, base, make_account, make_category):
    ajena = make_category(other_user["headers"], name="Ajena")
    r = client.get(PROM, params={"category_id": ajena["id"], "period_start": "2026-03-01"}, headers=auth_headers)
    assert r.status_code == 404
    cuenta_ajena = make_account(other_user["headers"], name="Ajena")
    r = client.get(
        PROM,
        params={"category_id": base["cat"]["id"], "period_start": "2026-03-01", "account_id": cuenta_ajena["id"]},
        headers=auth_headers,
    )
    assert r.status_code == 404
    r = client.get(PROM, params={"category_id": 999999, "period_start": "2026-03-01"}, headers=auth_headers)
    assert r.status_code == 404


def test_categoria_del_sistema_es_valida(client, auth_headers, db_session):
    from app.models import models

    sistema = models.Category(name="Sistema", type="expense", user_id=None)
    db_session.add(sistema)
    db_session.commit()
    r = client.get(PROM, params={"category_id": sistema.id, "period_start": "2026-03-01"}, headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["average"] is None


def test_period_start_invalido_es_422(client, auth_headers, base):
    for valor in ("2026-13-45", "marzo", "2026-03-01T00:00:00Z"):
        r = client.get(PROM, params={"category_id": base["cat"]["id"], "period_start": valor}, headers=auth_headers)
        assert r.status_code == 422, valor


def test_borde_de_mes_en_zona_no_utc(client, register_and_login, make_account, make_category):
    # Tokyo (+9): 2026-02-28T15:00Z ya es 1-mar local (mes visto, no entra a la ventana);
    # 2026-02-28T14:59:59Z es 28-feb 23:59:59 local (último mes de la ventana).
    user = register_and_login(email="tokyo@example.com")
    h = user["headers"]
    r = client.patch("/api/v1/users/me/preferences", json={"timezone": "Asia/Tokyo"}, headers=h)
    assert r.status_code == 200, r.text
    cuenta = make_account(h, balance="1000000.00")
    cat = make_category(h, name="Comida")
    for instante, monto in (("2026-02-28T14:59:59Z", "10.00"), ("2026-02-28T15:00:00Z", "999.00")):
        r = client.post(
            TX,
            json={
                "amount": monto,
                "type": "expense",
                "account_id": cuenta["id"],
                "category_id": cat["id"],
                "date": instante,
            },
            headers=h,
        )
        assert r.status_code == 200, r.text
    r = _prom(client, h, cat, currency="COP")
    assert (D(r["average"]), r["months"]) == (D("10"), 1)


def test_total_de_distribucion_coincide_con_lo_que_usa_el_panel(client, auth_headers, base):
    # H4: el «Total» del panel es la fila de category-distribution; el promedio mide lo mismo
    # (mismo tipo, moneda y cuenta), así que con un solo mes previo de 100 y 100 en el mes visto coinciden.
    base["tx"]("100.00", "2026-02-10")
    base["tx"]("70.00", "2026-03-05")
    base["tx"]("30.00", "2026-03-06")
    r = client.get(
        DIST, params={"start_date": "2026-03-01", "end_date": "2026-03-31", "currency": "COP"}, headers=auth_headers
    )
    fila = next(f for f in r.json() if f["category_id"] == base["cat"]["id"])
    assert D(fila["total"]) == D("100")
    assert D(_prom(client, auth_headers, base["cat"], currency="COP")["average"]) == D(fila["total"])


def test_cashflow_series_expone_net_por_bucket(client, auth_headers, base):
    base["tx"]("100.00", "2026-03-02")
    base["tx"]("40.00", "2026-03-02", tipo="income")
    base["tx"]("25.00", "2026-03-03")
    r = client.get(
        SERIE, params={"start_date": "2026-03-01", "end_date": "2026-03-31", "currency": "COP"}, headers=auth_headers
    )
    assert r.status_code == 200, r.text
    body = r.json()
    por_dia = {b["date_label"]: b for b in body["buckets"]}
    assert D(por_dia["2026-03-02"]["net"]) == D("-60")
    assert D(por_dia["2026-03-03"]["net"]) == D("-25")
    for b in body["buckets"]:
        assert D(b["net"]) == D(b["income"]) - D(b["expense"])
    assert D(body["net"]) == sum(D(b["net"]) for b in body["buckets"])


def test_promedio_se_redondea_a_dos_decimales_half_up(client, auth_headers, base):
    base["tx"]("100.00", "2026-01-10")  # ene, feb: primer movimiento en enero => 2 meses
    base["tx"]("0.01", "2026-02-10")
    # 100.01 / 2 = 50.005 -> half-up 50.01
    r = _prom(client, auth_headers, base["cat"])
    assert (r["average"], r["months"]) == ("50.01", 2)


def test_promedio_division_no_exacta_hacia_abajo_y_hacia_arriba(client, auth_headers, base, make_category):
    base["tx"]("100.00", "2025-12-10")  # dic, ene, feb => 3 meses
    r = _prom(client, auth_headers, base["cat"])
    assert (r["average"], r["months"]) == ("33.33", 3)
    otra = make_category(auth_headers, name="Otra", type="expense")
    base["tx"]("200.00", "2025-12-10", categoria=otra)
    r = _prom(client, auth_headers, otra)
    assert (r["average"], r["months"]) == ("66.67", 3)
