"""Fase 51: verificación de email y recuperación por correo apagadas (el default de la app)."""

from urllib.parse import parse_qs, urlparse

import pytest

from app.core.password_reset import create_password_reset_link_by_email
from app.models import models
from tests.conftest import STRONG_PASSWORD

EMAIL = "sincorreo@test.com"


@pytest.fixture(autouse=True)
def flujos_apagados(monkeypatch):
    monkeypatch.delenv("EMAIL_FLOWS_ENABLED")


@pytest.fixture
def correos(monkeypatch):
    enviados = []
    monkeypatch.setattr("app.api.users.send_email", lambda **kw: enviados.append(kw))
    monkeypatch.setattr("app.api.auth.send_email", lambda **kw: enviados.append(kw))
    return enviados


def _registrar(client):
    r = client.post("/api/v1/users/", json={"email": EMAIL, "full_name": "Sin Correo", "password": STRONG_PASSWORD})
    assert r.status_code == 200


def _login(client, password=STRONG_PASSWORD):
    return client.post("/api/v1/auth/login", data={"username": EMAIL, "password": password})


def test_registro_y_login_sin_verificar(client, db_session, correos):
    _registrar(client)
    assert _login(client).status_code == 200
    assert correos == []
    assert db_session.query(models.EmailVerificationToken).count() == 0
    # No se marca como verificado: nadie lo comprobó.
    assert db_session.query(models.User).filter_by(email=EMAIL).one().email_verified is False


def test_al_reactivar_vuelve_a_exigir_verificacion(client, monkeypatch):
    _registrar(client)
    monkeypatch.setenv("EMAIL_FLOWS_ENABLED", "true")
    r = _login(client)
    assert r.status_code == 403
    assert r.json()["detail"]["code"] == "EMAIL_NOT_VERIFIED"


@pytest.mark.parametrize("ruta", ["password-reset/request", "resend-verification"])
@pytest.mark.parametrize("email", [EMAIL, "noexiste@test.com"])
def test_pedir_un_correo_responde_503(client, correos, ruta, email):
    _registrar(client)
    assert client.post(f"/api/v1/auth/{ruta}", json={"email": email}).status_code == 503
    assert correos == []


def test_enlace_generado_desde_el_servidor_cambia_la_contrasena(client, db_session):
    _registrar(client)
    enlace = create_password_reset_link_by_email(db_session, f" {EMAIL.upper()} ")
    token = parse_qs(urlparse(enlace).query)["token"][0]
    nueva = "OtraContrasena22"
    r = client.post("/api/v1/auth/password-reset/confirm", json={"token": token, "new_password": nueva})
    assert r.status_code == 200
    assert _login(client).status_code == 403
    assert _login(client, nueva).status_code == 200


def test_enlace_para_un_correo_inexistente(db_session):
    assert create_password_reset_link_by_email(db_session, "nadie@test.com") is None
