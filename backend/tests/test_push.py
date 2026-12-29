"""Tests de la infraestructura de push web (Fase 13 §13.2).

Suscribir/desuscribir, upsert por endpoint (multi-dispositivo, Decisión 13.2.3) y el
cleanup de suscripciones caducadas (WebPushException 404/410) sin romper el resto del
flujo. El envío real a un navegador real queda fuera de lo que pytest puede cubrir
(misma limitación que el email real de Fase 7, ver docs/archive/TODO_resueltos.md) — aquí se mockea
`pywebpush.webpush` en `app.core.notification_dispatch` (donde vive el helper compartido
tras la extracción de Fase 14 §14.2).

Fase 50 (D50-11): el envío corre como tarea de fondo con sesión propia. `TestClient` la ejecuta
antes de devolver la respuesta; `SessionLocal` se parchea para que vea los datos del test.
"""

import logging
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi import BackgroundTasks

from app.core import budget_alerts, notification_dispatch
from app.models import models


def _payload(endpoint: str, p256dh: str = "clave-p256dh-1", auth: str = "clave-auth-1") -> dict:
    return {"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}}


class _SesionSinCierre:
    """`db_session` vista como la sesión propia del envío: ve los datos del test y su `close()`
    solo se cuenta, para no desmontar la fixture."""

    def __init__(self, sesion):
        self._sesion = sesion
        self.cierres = 0

    def close(self):
        self.cierres += 1

    def __getattr__(self, nombre):
        return getattr(self._sesion, nombre)


@pytest.fixture(autouse=True)
def sesion_de_fondo(db_session, monkeypatch) -> _SesionSinCierre:
    sesion = _SesionSinCierre(db_session)
    monkeypatch.setattr("app.core.notification_dispatch.SessionLocal", lambda: sesion)
    return sesion


def _configurar_vapid(monkeypatch) -> None:
    monkeypatch.setenv("VAPID_PUBLIC_KEY", "clave-publica-test")
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "clave-privada-test")
    monkeypatch.setenv("VAPID_SUBJECT", "mailto:dev@oikos.app")


def _capturar_envios(monkeypatch) -> list[str]:
    """Simula el push service y devuelve la lista (viva) de endpoints a los que se envió."""
    envios: list[str] = []

    def _fake_webpush(subscription_info, **kwargs):
        envios.append(subscription_info["endpoint"])

    monkeypatch.setattr("app.core.notification_dispatch.webpush", _fake_webpush)
    return envios


def _presupuestar(client, headers: dict, categoria_id: int, limite: str = "1000.00") -> None:
    now = datetime.now(UTC)
    response = client.post(
        "/api/v1/budgets/",
        json={
            "amount_limit": limite,
            "currency": "COP",
            "month": now.month,
            "year": now.year,
            "category_id": categoria_id,
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text


def _gasto(cuenta: dict, categoria: dict, monto: str) -> dict:
    return {"amount": monto, "type": "expense", "account_id": cuenta["id"], "category_id": categoria["id"]}


def _contar_suscripciones(db_session, user_id: int | None = None) -> int:
    query = db_session.query(models.PushSubscription)
    if user_id is not None:
        query = query.filter(models.PushSubscription.user_id == user_id)
    return query.count()


class TestPushSubscriptionEndpoints:
    def test_subscribe_creates_row_and_returns_it(self, client, auth_headers, db_session):
        endpoint = "https://push.example.com/fcm/suscripcion-1"

        response = client.post("/api/v1/push/subscribe", json=_payload(endpoint), headers=auth_headers)
        assert response.status_code == 200, response.text
        assert response.json()["endpoint"] == endpoint

        assert _contar_suscripciones(db_session) == 1

    def test_vapid_public_key_endpoint_is_public(self, client):
        # No requiere autenticación: sin headers debe responder (200 o 503 si no hay key)
        response = client.get("/api/v1/push/vapid-public-key")
        assert response.status_code in (200, 503)

    def test_duplicate_endpoint_upserts_instead_of_duplicating(self, client, auth_headers, db_session):
        endpoint = "https://push.example.com/fcm/suscripcion-mismo-navegador"

        primera = client.post(
            "/api/v1/push/subscribe",
            json=_payload(endpoint, p256dh="p256dh-v1", auth="auth-v1"),
            headers=auth_headers,
        )
        assert primera.status_code == 200, primera.text

        segunda = client.post(
            "/api/v1/push/subscribe",
            json=_payload(endpoint, p256dh="p256dh-v2", auth="auth-v2"),
            headers=auth_headers,
        )
        assert segunda.status_code == 200, segunda.text

        # Misma fila (mismo id), claves actualizadas, UNA sola fila para el endpoint
        assert segunda.json()["id"] == primera.json()["id"]
        assert _contar_suscripciones(db_session) == 1
        fila = db_session.query(models.PushSubscription).filter(models.PushSubscription.endpoint == endpoint).first()
        assert fila.p256dh_key == "p256dh-v2"
        assert fila.auth_key == "auth-v2"

    def test_unsubscribe_deletes_row(self, client, auth_headers, db_session):
        endpoint = "https://push.example.com/fcm/suscripcion-para-borrar"
        subscript = client.post("/api/v1/push/subscribe", json=_payload(endpoint), headers=auth_headers)
        assert subscript.status_code == 200, subscript.text
        assert _contar_suscripciones(db_session) == 1

        borrado = client.request("DELETE", "/api/v1/push/subscribe", json={"endpoint": endpoint}, headers=auth_headers)
        assert borrado.status_code == 200, borrado.text
        assert _contar_suscripciones(db_session) == 0

    def test_unsubscribe_foreign_subscription_returns_404(self, client, auth_headers, other_user, db_session):
        endpoint = "https://push.example.com/fcm/suscripcion-ajena"
        subscript = client.post("/api/v1/push/subscribe", json=_payload(endpoint), headers=auth_headers)
        assert subscript.status_code == 200, subscript.text

        response = client.request(
            "DELETE", "/api/v1/push/subscribe", json={"endpoint": endpoint}, headers=other_user["headers"]
        )
        assert response.status_code == 404

        # La fila sigue existiendo, sin tocar
        assert _contar_suscripciones(db_session) == 1

    def test_subscribe_reassigns_ownership_across_users_and_logs_it(
        self, client, test_user, other_user, caplog, db_session
    ):
        """Fase 23 (Decisión P1): el docstring de `suscribir()` documenta la reasignación
        entre usuarios como intencional (dispositivo compartido) — este test confirma que
        sigue funcionando igual (no se bloquea) y que ahora queda un log de auditoría."""
        endpoint = "https://push.example.com/fcm/suscripcion-compartida"

        primera = client.post("/api/v1/push/subscribe", json=_payload(endpoint), headers=other_user["headers"])
        assert primera.status_code == 200, primera.text

        with caplog.at_level(logging.WARNING, logger="app.api.push"):
            segunda = client.post(
                "/api/v1/push/subscribe",
                json=_payload(endpoint, p256dh="p256dh-nuevo", auth="auth-nuevo"),
                headers=test_user["headers"],
            )
        assert segunda.status_code == 200, segunda.text

        # Comportamiento preservado: una sola fila, reasignada al segundo usuario (Hallazgo 6).
        fila = db_session.query(models.PushSubscription).filter(models.PushSubscription.endpoint == endpoint).first()
        assert fila.user_id == test_user["id"]
        assert _contar_suscripciones(db_session) == 1

        # Auditoría nueva: la reasignación cross-usuario queda logueada.
        mensajes = [r.message for r in caplog.records if r.name == "app.api.push"]
        assert any("reasignada" in m for m in mensajes)


class TestPushSendFromBudgetAlerts:
    def test_push_410_cleans_up_that_subscription_and_continues_with_the_rest(
        self, client, auth_headers, make_account, make_category, monkeypatch, db_session
    ):
        """Decisión 13.2.3: una suscripción caducada (410 Gone) se borra y el envío
        continúa con las demás — sin romper la transacción ni el aviso en la bandeja."""
        from pywebpush import WebPushException

        # VAPID configurado para que el motor intente enviar
        monkeypatch.setenv("VAPID_PUBLIC_KEY", "clave-publica-test")
        monkeypatch.setenv("VAPID_PRIVATE_KEY", "clave-privada-test")
        monkeypatch.setenv("VAPID_SUBJECT", "mailto:dev@oikos.app")

        endpoint_caduca = "https://push.example.com/fcm/suscripcion-caducada"
        endpoint_viva = "https://push.example.com/fcm/suscripcion-viva"
        suscripcion_caducada = client.post(
            "/api/v1/push/subscribe", json=_payload(endpoint_caduca), headers=auth_headers
        ).json()
        suscripcion_viva = client.post(
            "/api/v1/push/subscribe", json=_payload(endpoint_viva), headers=auth_headers
        ).json()

        envios: list[str] = []

        class _FakeResponse:
            status_code = 410

        def _fake_webpush(subscription_info, data, vapid_private_key, vapid_claims, **kwargs):
            envios.append(subscription_info["endpoint"])
            if subscription_info["endpoint"] == endpoint_caduca:
                raise WebPushException("Suscripción receptora no encontrada (410)", response=_FakeResponse())
            return None

        monkeypatch.setattr("app.core.notification_dispatch.webpush", _fake_webpush)

        cuenta = make_account(auth_headers, balance="100000.00")
        categoria = make_category(auth_headers, name="Comida", type="expense")
        now = datetime.now(UTC)
        presupuesto = client.post(
            "/api/v1/budgets/",
            json={
                "amount_limit": "1000.00",
                "currency": "COP",
                "month": now.month,
                "year": now.year,
                "category_id": categoria["id"],
            },
            headers=auth_headers,
        ).json()

        # Cruza el 80% → el motor crea el aviso y dispara el push a ambas suscripciones
        response = client.post(
            "/api/v1/transactions/",
            json={
                "amount": "820.00",
                "type": "expense",
                "account_id": cuenta["id"],
                "category_id": categoria["id"],
            },
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text

        # Ambas suscripciones recibieron el intento de envío
        assert set(envios) == {endpoint_caduca, endpoint_viva}

        # La caducada se borró; la viva sigue
        assert db_session.get(models.PushSubscription, suscripcion_caducada["id"]) is None
        assert db_session.get(models.PushSubscription, suscripcion_viva["id"]) is not None

        # El aviso quedó en la bandeja in-app (el push es canal adicional, no alternativo)
        bandeja = client.get("/api/v1/notifications/", headers=auth_headers).json()
        assert len(bandeja["items"]) == 1
        assert bandeja["items"][0]["budget_id"] == presupuesto["id"]

    def test_without_vapid_config_transaction_and_inapp_notification_still_work(
        self, client, auth_headers, make_account, make_category, monkeypatch, db_session
    ):
        """Criterio de aceptación: sin VAPID configurado, el flujo no se rompe — el aviso
        queda en la bandeja y la transacción se guarda (fallo silencioso con log, mismo
        criterio que app/core/email.py con SMTP)."""
        monkeypatch.delenv("VAPID_PUBLIC_KEY", raising=False)
        monkeypatch.delenv("VAPID_PRIVATE_KEY", raising=False)
        monkeypatch.delenv("VAPID_SUBJECT", raising=False)

        cuenta = make_account(auth_headers, balance="100000.00")
        categoria = make_category(auth_headers, name="Comida", type="expense")
        now = datetime.now(UTC)
        client.post(
            "/api/v1/budgets/",
            json={
                "amount_limit": "1000.00",
                "currency": "COP",
                "month": now.month,
                "year": now.year,
                "category_id": categoria["id"],
            },
            headers=auth_headers,
        )

        response = client.post(
            "/api/v1/transactions/",
            json={
                "amount": "850.00",
                "type": "expense",
                "account_id": cuenta["id"],
                "category_id": categoria["id"],
            },
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text

        bandeja = client.get("/api/v1/notifications/", headers=auth_headers).json()
        assert len(bandeja["items"]) == 1
        assert bandeja["items"][0]["type"] == "budget_threshold_80"


class TestPushDespuesDeResponder:
    """Fase 50 (D50-11): crear, editar y confirmar guardan el aviso en la petición y envían después."""

    ENDPOINT = "https://push.example.com/fcm/dispositivo"

    @pytest.fixture
    def escenario(self, client, auth_headers, make_account, make_category, monkeypatch):
        _configurar_vapid(monkeypatch)
        envios = _capturar_envios(monkeypatch)
        client.post("/api/v1/push/subscribe", json=_payload(self.ENDPOINT), headers=auth_headers)
        cuenta = make_account(auth_headers, balance="100000.00")
        categoria = make_category(auth_headers, name="Comida", type="expense")
        _presupuestar(client, auth_headers, categoria["id"])
        return cuenta, categoria, envios

    def _avisos(self, client, headers) -> list[dict]:
        return client.get("/api/v1/notifications/", headers=headers).json()["items"]

    def test_crear_gasto_envia_y_cierra_su_sesion(self, client, auth_headers, escenario, sesion_de_fondo):
        cuenta, categoria, envios = escenario

        response = client.post("/api/v1/transactions/", json=_gasto(cuenta, categoria, "850.00"), headers=auth_headers)

        assert response.status_code == 200, response.text
        assert envios == [self.ENDPOINT]
        assert sesion_de_fondo.cierres == 1

    def test_editar_gasto_envia(self, client, auth_headers, escenario):
        cuenta, categoria, envios = escenario
        creada = client.post(
            "/api/v1/transactions/", json=_gasto(cuenta, categoria, "100.00"), headers=auth_headers
        ).json()
        assert envios == []

        response = client.put(
            f"/api/v1/transactions/{creada['id']}", json=_gasto(cuenta, categoria, "900.00"), headers=auth_headers
        )

        assert response.status_code == 200, response.text
        assert envios == [self.ENDPOINT]

    def test_editar_y_reclasificar_envia_el_aviso_de_las_dos_categorias(
        self, client, auth_headers, make_category, escenario
    ):
        cuenta, categoria, envios = escenario
        otra = make_category(auth_headers, name="Ocio", type="expense")
        # Los dos gastos entran antes que el presupuesto de "Ocio": ese aviso queda pendiente.
        client.post("/api/v1/transactions/", json=_gasto(cuenta, otra, "900.00"), headers=auth_headers)
        movida = client.post("/api/v1/transactions/", json=_gasto(cuenta, otra, "10.00"), headers=auth_headers).json()
        _presupuestar(client, auth_headers, otra["id"])

        response = client.put(
            f"/api/v1/transactions/{movida['id']}", json=_gasto(cuenta, categoria, "900.00"), headers=auth_headers
        )

        assert response.status_code == 200, response.text
        assert envios == [self.ENDPOINT, self.ENDPOINT]
        assert len(self._avisos(client, auth_headers)) == 2

    def test_confirmar_recurrente_envia(self, client, auth_headers, escenario):
        cuenta, categoria, envios = escenario
        hoy = date.today()
        regla = client.post(
            "/api/v1/recurring/",
            json={
                "type": "expense",
                "account_id": cuenta["id"],
                "category_id": categoria["id"],
                "amount": "850.00",
                "name": "Arriendo",
                "frequency": "monthly",
                "start_date": hoy.replace(day=1).isoformat(),
            },
            headers=auth_headers,
        )
        assert regla.status_code == 200, regla.text
        pendiente = client.get("/api/v1/recurring/pending", headers=auth_headers).json()[0]

        response = client.post(
            f"/api/v1/recurring/{regla.json()['id']}/confirm",
            json={"occurrence_date": pendiente["occurrence_date"], "amount": "850.00"},
            headers=auth_headers,
        )

        assert response.status_code == 200, response.text
        assert envios == [self.ENDPOINT]

    def test_la_evaluacion_solo_agenda_el_envio(self, test_user, escenario, db_session):
        cuenta, categoria, envios = escenario
        tareas = BackgroundTasks()
        db_session.add(
            models.Transaction(
                user_id=test_user["id"],
                account_id=cuenta["id"],
                category_id=categoria["id"],
                type="expense",
                amount=850,
                currency="COP",
                date=datetime.now(UTC).replace(tzinfo=None),
            )
        )
        db_session.commit()

        budget_alerts.evaluate_budget_thresholds_safely(
            db_session,
            test_user["id"],
            categoria["id"],
            datetime.now(UTC),
            "test",
            ZoneInfo("America/Bogota"),
            tareas,
        )

        assert envios == []
        assert db_session.query(models.Notification).count() == 1
        assert [t.func for t in tareas.tasks][-1] is notification_dispatch.enviar_push_en_segundo_plano

    def test_un_aviso_que_no_se_guardo_no_agenda_envio(self, test_user, db_session, monkeypatch):
        tareas = BackgroundTasks()

        def _commit_fallido():
            raise RuntimeError("commit fallido (mock)")

        monkeypatch.setattr(db_session, "commit", _commit_fallido)

        with pytest.raises(RuntimeError):
            notification_dispatch.crear_y_enviar_notificacion(
                db_session,
                user_id=test_user["id"],
                type="budget_threshold_80",
                title="t",
                body="b",
                background_tasks=tareas,
            )

        assert tareas.tasks == []

    def test_un_fallo_posterior_de_la_evaluacion_no_impide_el_envio(self, client, auth_headers, escenario, monkeypatch):
        cuenta, categoria, envios = escenario
        original = budget_alerts._crear_notificacion

        def _crear_y_fallar(*args):
            original(*args)
            raise RuntimeError("fallo tras guardar el aviso (mock)")

        monkeypatch.setattr(budget_alerts, "_crear_notificacion", _crear_y_fallar)

        response = client.post("/api/v1/transactions/", json=_gasto(cuenta, categoria, "850.00"), headers=auth_headers)

        assert response.status_code == 200, response.text
        assert envios == [self.ENDPOINT]

    def test_un_error_generico_del_envio_no_rompe_nada(self, client, auth_headers, escenario, monkeypatch, db_session):
        cuenta, categoria, _ = escenario

        def _fallar(**kwargs):
            raise ConnectionError("push service caído (mock)")

        monkeypatch.setattr("app.core.notification_dispatch.webpush", _fallar)

        response = client.post("/api/v1/transactions/", json=_gasto(cuenta, categoria, "850.00"), headers=auth_headers)

        assert response.status_code == 200, response.text
        assert _contar_suscripciones(db_session) == 1
        assert len(self._avisos(client, auth_headers)) == 1

    def test_la_funcion_de_fondo_no_propaga_y_cierra_la_sesion(self, escenario, sesion_de_fondo, monkeypatch, caplog):
        def _fallar(*args):
            raise RuntimeError("base caída (mock)")

        monkeypatch.setattr(sesion_de_fondo, "get", _fallar, raising=False)

        notification_dispatch.enviar_push_en_segundo_plano(1)

        assert sesion_de_fondo.cierres == 1
        assert "Error al enviar el push del aviso 1" in caplog.text

    def test_un_aviso_borrado_antes_de_enviar_no_rompe(self, escenario, sesion_de_fondo):
        _, _, envios = escenario

        notification_dispatch.enviar_push_en_segundo_plano(999_999)

        assert envios == []
        assert sesion_de_fondo.cierres == 1


@pytest.mark.concurrencia
def test_la_sesion_de_la_peticion_no_retiene_conexion_durante_el_envio(
    real_client,
    real_register_and_login,
    real_make_account,
    real_make_category,
    real_session_factory,
    engine,
    monkeypatch,
):
    _configurar_vapid(monkeypatch)
    monkeypatch.setattr("app.core.notification_dispatch.SessionLocal", real_session_factory)
    conexiones_en_uso: list[int] = []
    monkeypatch.setattr(
        "app.core.notification_dispatch.webpush",
        lambda **kwargs: conexiones_en_uso.append(engine.pool.checkedout()),
    )
    headers = real_register_and_login()["headers"]
    cuenta = real_make_account(headers, balance="100000.00")
    categoria = real_make_category(headers)
    real_client.post("/api/v1/push/subscribe", json=_payload("https://push.example.com/fcm/real"), headers=headers)
    _presupuestar(real_client, headers, categoria["id"])
    antes = engine.pool.checkedout()

    response = real_client.post("/api/v1/transactions/", json=_gasto(cuenta, categoria, "850.00"), headers=headers)

    assert response.status_code == 200, response.text
    # Una sola conexión de más: la de la sesión propia del envío.
    assert conexiones_en_uso == [antes + 1]
