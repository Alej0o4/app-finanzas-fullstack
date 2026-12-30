"""El fondo de emergencia no puede quedar sobre una tarjeta de crédito (QA-066)."""

import pytest


@pytest.fixture
def cuenta(make_account, auth_headers):
    return make_account(auth_headers, name="Principal", balance="1000.00", type="debit")["id"]


@pytest.fixture
def crear_sobre(client, auth_headers, cuenta):
    def _factory(kind):
        body = {"name": "Sobre", "account_id": cuenta, "kind": kind, "target_amount": "100.00"}
        resp = client.post("/api/v1/funds/", json=body, headers=auth_headers)
        assert resp.status_code == 200, resp.text
        return resp.json()["id"]

    return _factory


@pytest.fixture
def cambiar_tipo(client, auth_headers, cuenta):
    return lambda tipo: client.put(
        f"/api/v1/accounts/{cuenta}", json={"name": "Otro nombre", "type": tipo}, headers=auth_headers
    )


def test_pasar_a_credito_una_cuenta_con_fondo_de_emergencia_es_422(
    client, auth_headers, cuenta, crear_sobre, cambiar_tipo
):
    fondo = crear_sobre("emergency")
    assert cambiar_tipo("credit").status_code == 422
    nombre = client.get(f"/api/v1/accounts/{cuenta}", headers=auth_headers).json()["name"]
    assert nombre == "Principal"  # tampoco guarda lo demás
    assert cambiar_tipo("cash").status_code == 200

    client.post(f"/api/v1/funds/{fondo}/archive", headers=auth_headers)
    assert cambiar_tipo("credit").status_code == 200  # archivado ya no la respalda
    assert cambiar_tipo("credit").status_code == 200  # reenviar el mismo tipo
    resp = client.post(f"/api/v1/funds/{fondo}/unarchive", headers=auth_headers)
    assert resp.status_code == 422
    cambiar_tipo("debit")
    assert client.post(f"/api/v1/funds/{fondo}/unarchive", headers=auth_headers).status_code == 200


def test_otros_sobres_no_lo_impiden(client, auth_headers, crear_sobre, cambiar_tipo):
    meta = crear_sobre("goal")
    assert cambiar_tipo("credit").status_code == 200
    client.post(f"/api/v1/funds/{meta}/archive", headers=auth_headers)
    assert client.post(f"/api/v1/funds/{meta}/unarchive", headers=auth_headers).status_code == 200


def test_cuenta_que_ya_era_credito_con_fondo_se_puede_renombrar(
    client, auth_headers, db_session, cuenta, crear_sobre, cambiar_tipo
):
    """Datos de antes de la regla: el PUT de la pantalla reenvía el tipo y no debe bloquearse."""
    from app.models import models

    crear_sobre("emergency")
    db_session.query(models.Account).filter_by(id=cuenta).update({"type": "credit"})
    db_session.commit()
    assert cambiar_tipo("credit").status_code == 200
