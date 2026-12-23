"""Fase 45: `remaining` en budgets-progress (D45-4) y `rest_total` en category-distribution (D45-5)."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest


@pytest.fixture
def escenario(client, auth_headers, make_account, make_category):
    """Cuatro categorías de gasto (300, 200, 120.55 y 50) en una cuenta COP."""
    cuenta = make_account(auth_headers, name="Cuenta", currency="COP", balance="1000000.00")
    categorias = {}
    for nombre, monto in [("A", "300.00"), ("B", "200.00"), ("C", "120.55"), ("D", "50.00")]:
        categorias[nombre] = make_category(auth_headers, name=f"Cat {nombre}", type="expense")["id"]
        _mover(client, auth_headers, cuenta["id"], categorias[nombre], monto)
    return cuenta["id"], categorias


def _mover(client, headers, cuenta_id, categoria_id, monto, tipo="expense"):
    r = client.post(
        "/api/v1/transactions/",
        headers=headers,
        json={"amount": monto, "type": tipo, "account_id": cuenta_id, "category_id": categoria_id},
    )
    assert r.status_code in (200, 201), r.text


def _distribucion(client, headers, **params):
    hoy = datetime.now(UTC).date()
    params |= {"start_date": (hoy - timedelta(days=2)).isoformat(), "end_date": hoy.isoformat()}
    r = client.get("/api/v1/dashboard/category-distribution", headers=headers, params=params)
    assert r.status_code == 200, r.text
    return [(Decimal(f["total"]), Decimal(f["rest_total"])) for f in r.json()]


def test_remaining_positivo_y_negativo(client, auth_headers, escenario):
    _, categorias = escenario
    ahora = datetime.now(UTC)
    for nombre, limite in [("A", "250.00"), ("C", "500.00")]:
        r = client.post(
            "/api/v1/budgets/",
            headers=auth_headers,
            json={
                "category_id": categorias[nombre],
                "amount_limit": limite,
                "month": ahora.month,
                "year": ahora.year,
                "currency": "COP",
            },
        )
        assert r.status_code in (200, 201), r.text

    filas = client.get("/api/v1/dashboard/budgets-progress", headers=auth_headers).json()
    restante = {f["category_id"]: Decimal(f["remaining"]) for f in filas}
    assert restante == {categorias["A"]: Decimal("-50.00"), categorias["C"]: Decimal("379.45")}


def test_rest_total_suma_las_filas_siguientes(client, auth_headers, escenario):
    assert _distribucion(client, auth_headers, currency="COP") == [
        (Decimal("300.00"), Decimal("370.55")),
        (Decimal("200.00"), Decimal("170.55")),
        (Decimal("120.55"), Decimal("50.00")),
        (Decimal("50.00"), Decimal("0.00")),
    ]


def test_rest_total_con_neto_usa_el_gasto_neto(client, auth_headers, escenario):
    cuenta_id, categorias = escenario
    # Un reembolso baja A de 300 a 100: cambia el orden y el resto de las demás.
    _mover(client, auth_headers, cuenta_id, categorias["A"], "200.00", tipo="income")
    assert _distribucion(client, auth_headers, currency="COP", neto=True) == [
        (Decimal("200.00"), Decimal("270.55")),
        (Decimal("120.55"), Decimal("150.00")),
        (Decimal("100.00"), Decimal("50.00")),
        (Decimal("50.00"), Decimal("0.00")),
    ]


def test_sin_gastos_devuelve_lista_vacia(client, auth_headers):
    assert _distribucion(client, auth_headers, currency="COP") == []
