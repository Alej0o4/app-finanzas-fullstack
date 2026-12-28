"""Fase 50 (D50-19): serializar una transacción no lee la relación `category` (una consulta por
categoría distinta) y el contrato sigue igual: `category` presente y `null`."""

import pytest
from sqlalchemy import event

MOVIMIENTOS = "/api/v1/movements/"
TX = "/api/v1/transactions/"


@pytest.fixture
def veinticinco_categorias(client, auth_headers, make_account, make_category):
    cuenta = make_account(auth_headers, balance="1000000.00")
    creadas = []
    for i in range(25):
        categoria = make_category(auth_headers, name=f"Categoría {i}", type="expense")
        body = {"amount": "10.00", "type": "expense", "account_id": cuenta["id"], "category_id": categoria["id"]}
        r = client.post(TX, json=body, headers=auth_headers)
        assert r.status_code == 200, r.text
        creadas.append(r.json())
    return creadas


def _contar_consultas(client, db_session, headers, url, limit):
    consultas = []

    def _contar(conn, cursor, statement, parameters, context, executemany):
        # Los savepoints de la fixture `db_session` no son consultas de la app.
        if "SAVEPOINT" not in statement.upper():
            consultas.append(statement)

    db_session.expire_all()  # sin esto las categorías ya cargadas taparían el N+1
    event.listen(db_session.get_bind(), "before_cursor_execute", _contar)
    try:
        r = client.get(url, params={"limit": limit}, headers=headers)
    finally:
        event.remove(db_session.get_bind(), "before_cursor_execute", _contar)
    assert r.status_code == 200, r.text
    return len(consultas), r.json()["items"]


@pytest.mark.parametrize("url", [MOVIMIENTOS, TX])
def test_consultas_no_crecen_con_las_categorias(client, db_session, auth_headers, veinticinco_categorias, url):
    conteos = {}
    for limit in (1, 5, 25, 100):
        conteos[limit], items = _contar_consultas(client, db_session, auth_headers, url, limit)
        assert len(items) == min(limit, 25)
        assert all("category" in i and i["category"] is None for i in items)
    assert max(conteos.values()) <= 6, conteos
    assert len(set(conteos.values())) == 1, conteos


def test_post_y_put_conservan_la_forma(client, auth_headers, make_account, make_category):
    cuenta = make_account(auth_headers)
    categoria = make_category(auth_headers, name="Mercado", type="expense")
    # Por nombre: es el único camino donde `category` entra con texto.
    body = {"amount": "10.00", "type": "expense", "account_id": cuenta["id"], "category": "Mercado"}

    creada = client.post(TX, json=body, headers=auth_headers)
    assert creada.status_code == 200, creada.text
    editada = client.put(f"{TX}{creada.json()['id']}", json={**body, "amount": "12.00"}, headers=auth_headers)
    assert editada.status_code == 200, editada.text

    for respuesta in (creada.json(), editada.json()):
        assert "category" in respuesta and respuesta["category"] is None
        assert "categoria_no_se_lee" not in respuesta
        assert respuesta["category_id"] == categoria["id"]
