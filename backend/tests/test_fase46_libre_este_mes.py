"""Fase 46: "Libre este mes" y recurrentes pagados con un sobre (docs/specs/fase_46_spec.md).

"Hoy" = 2026-03-15 10:00 en Bogotá (zona por defecto del usuario). Seam: `TestClient`.
"""

from decimal import Decimal

import pytest
from freezegun import freeze_time

from app.core.user_deletion import delete_user_cascade
from app.models import models

D = Decimal
URL = "/api/v1/recurring/"
FONDOS = "/api/v1/funds/"

pytestmark = pytest.mark.usefixtures("_congelar")


@pytest.fixture
def _congelar():
    with freeze_time("2026-03-15T15:00:00Z"):
        yield


@pytest.fixture
def cuenta(make_account, auth_headers):
    return make_account(auth_headers, balance="1200000.00")


@pytest.fixture
def cat(make_category, auth_headers):
    return make_category(auth_headers, name="Suscripciones", type="expense")


@pytest.fixture
def crear_regla(client, auth_headers, cuenta, cat):
    def _factory(status_code: int = 200, **extra) -> dict:
        body = {
            "name": "Suscripción",
            "type": "expense",
            "amount": "200000.00",
            "account_id": cuenta["id"],
            "category_id": cat["id"],
            "frequency": "monthly",
            "start_date": "2026-03-20",
        }
        resp = client.post(URL, json=body | extra, headers=auth_headers)
        assert resp.status_code == status_code, resp.text
        return resp.json()

    return _factory


@pytest.fixture
def crear_sobre(client, auth_headers, cuenta):
    def _factory(saldo: str | None = None, account_id: int | None = None) -> dict:
        body = {
            "name": "Seguro",
            "kind": "goal",
            "target_amount": "900000.00",
            "account_id": account_id or cuenta["id"],
        }
        resp = client.post(FONDOS, json=body, headers=auth_headers)
        assert resp.status_code in (200, 201), resp.text
        sobre = resp.json()
        if saldo is not None:
            r = client.post(f"{FONDOS}{sobre['id']}/contributions", json={"amount": saldo}, headers=auth_headers)
            assert r.status_code in (200, 201), r.text
        return sobre

    return _factory


@pytest.fixture
def resumen(client, auth_headers):
    def _leer(moneda: str = "COP") -> tuple[Decimal, Decimal, Decimal]:
        """(disponible real, recurrentes pendientes, libre este mes)"""
        r = client.get("/api/v1/dashboard/summary", headers=auth_headers)
        assert r.status_code == 200, r.text
        d = r.json()
        campos = ("free_to_spend", "pending_recurring", "free_this_month")
        assert len({tuple(b["currency"] for b in d[c]) for c in campos}) == 1
        return tuple(D(str(next(b["total"] for b in d[c] if b["currency"] == moneda))) for c in campos)

    return _leer


def _confirmar(client, headers, regla, dia, **extra):
    return client.post(f"{URL}{regla['id']}/confirm", json={"occurrence_date": dia, **extra}, headers=headers)


class TestPorPagarEsteMes:
    def test_ejemplo_del_dueno(self, crear_regla, resumen):
        crear_regla()
        assert resumen() == (D("1200000"), D("200000"), D("1000000"))

    def test_sin_recurrentes_libre_es_el_disponible(self, cuenta, resumen):
        assert resumen() == (D("1200000"), D("0"), D("1200000"))

    @pytest.mark.parametrize(
        ("inicio", "frecuencia", "esperado"),
        [
            ("2026-03-31", "monthly", "200000"),  # último día del mes
            ("2026-04-01", "monthly", "0"),  # mes siguiente
            ("2026-01-10", "monthly", "600000"),  # vencidas de enero y febrero, más la de marzo
            ("2026-03-10", "weekly", "800000"),  # 10, 17, 24 y 31
            ("2025-11-03", "weekly", "4400000"),  # 22 ocurrencias: sin el tope de 12
        ],
    )
    def test_que_ocurrencias_cuentan(self, crear_regla, resumen, inicio, frecuencia, esperado):
        crear_regla(start_date=inicio, frequency=frecuencia)
        assert resumen()[1] == D(esperado)

    def test_no_cuentan_ingresos_ni_pausadas(self, client, auth_headers, crear_regla, make_category, resumen):
        sueldo = make_category(auth_headers, name="Sueldo", type="income")
        crear_regla(type="income", category_id=sueldo["id"])
        pausada = crear_regla()
        client.put(f"{URL}{pausada['id']}", json={"status": "paused"}, headers=auth_headers)
        assert resumen()[1] == D("0")

    def test_dos_monedas_no_se_mezclan(self, crear_regla, make_account, auth_headers, resumen):
        usd = make_account(auth_headers, name="USD", balance="100.00", currency="USD")
        crear_regla()
        crear_regla(account_id=usd["id"], amount="30.00")
        assert resumen()[1:] == (D("200000"), D("1000000"))
        assert resumen("USD")[1:] == (D("30"), D("70"))

    def test_fin_de_mes_en_la_zona_del_usuario(self, client, test_user, crear_regla):
        crear_regla(start_date="2026-04-10")
        # 2026-04-01 03:00 UTC sigue siendo 31 de marzo en Bogotá: abril no cuenta todavía.
        with freeze_time("2026-04-01T03:00:00Z"):
            datos = {"username": test_user["email"], "password": test_user["password"]}
            token = client.post("/api/v1/auth/login", data=datos).json()["access_token"]
            r = client.get("/api/v1/dashboard/summary", headers={"Authorization": f"Bearer {token}"})
        assert D(str(r.json()["pending_recurring"][0]["total"])) == D("0")

    def test_puede_ser_negativo(self, crear_regla, resumen):
        crear_regla(amount="1500000.00")
        assert resumen() == (D("1200000"), D("1500000"), D("-300000"))

    def test_saltar_lo_libera(self, client, auth_headers, crear_regla, resumen):
        regla = crear_regla(start_date="2026-03-10")
        client.post(f"{URL}{regla['id']}/skip", json={"occurrence_date": "2026-03-10"}, headers=auth_headers)
        assert resumen()[1] == D("0")


class TestCoberturaDelSobre:
    @pytest.mark.parametrize(
        ("saldo", "falta"), [("300000", "0"), ("200000", "0"), ("50000", "150000"), (None, "200000")]
    )
    def test_resta_solo_lo_que_falta(self, crear_regla, crear_sobre, resumen, saldo, falta):
        sobre = crear_sobre(saldo)
        crear_regla(fund_id=sobre["id"])
        assert resumen()[1] == D(falta)

    def test_dos_reglas_no_usan_el_mismo_saldo(self, crear_regla, crear_sobre, resumen):
        sobre = crear_sobre("300000")
        crear_regla(fund_id=sobre["id"])
        crear_regla(fund_id=sobre["id"], name="Otra")
        assert resumen()[1] == D("100000")

    @pytest.mark.parametrize(("saldo", "aplicado"), [("300000", "200000"), ("50000", "50000")])
    def test_confirmar_enlaza_y_no_cambia_libre(
        self, client, auth_headers, crear_regla, crear_sobre, resumen, saldo, aplicado
    ):
        sobre = crear_sobre(saldo)
        regla = crear_regla(start_date="2026-03-10", fund_id=sobre["id"])
        antes = resumen()[2]
        r = _confirmar(client, auth_headers, regla, "2026-03-10")
        assert r.status_code == 200, r.text
        assert r.json()["fund_id"] == sobre["id"]
        assert D(str(r.json()["fund_applied_amount"])) == D(aplicado)
        assert resumen()[2] == antes
        assert resumen()[1] == D("0")

    def test_confirmar_con_otro_monto(self, client, auth_headers, crear_regla, crear_sobre):
        sobre = crear_sobre("300000")
        regla = crear_regla(start_date="2026-03-10", fund_id=sobre["id"])
        r = _confirmar(client, auth_headers, regla, "2026-03-10", amount="250000.00")
        assert D(str(r.json()["fund_applied_amount"])) == D("250000")

    def test_confirmar_sin_sobre_no_enlaza(self, client, auth_headers, crear_regla):
        r = _confirmar(client, auth_headers, crear_regla(start_date="2026-03-10"), "2026-03-10")
        assert r.json()["fund_id"] is None

    def test_sobre_archivado_no_cubre_ni_bloquea(self, client, auth_headers, crear_regla, crear_sobre, resumen):
        sobre = crear_sobre()
        regla = crear_regla(start_date="2026-03-10", fund_id=sobre["id"])
        assert client.post(f"{FONDOS}{sobre['id']}/archive", headers=auth_headers).status_code == 200
        assert resumen()[1] == D("200000")
        # Editar otra cosa no exige arreglar el enlace.
        r = client.put(f"{URL}{regla['id']}", json={"name": "Nuevo"}, headers=auth_headers)
        assert r.status_code == 200 and r.json()["fund_id"] == sobre["id"]
        r = _confirmar(client, auth_headers, regla, "2026-03-10")
        assert r.status_code == 200, r.text
        assert r.json()["fund_id"] is None


class TestEnlace:
    def test_validaciones_al_crear(
        self, client, auth_headers, other_user, crear_regla, crear_sobre, make_account, make_category
    ):
        crear_regla(status_code=404, fund_id=999999)
        otra = make_account(auth_headers, name="Otra", balance="10.00")
        crear_regla(status_code=422, fund_id=crear_sobre(account_id=otra["id"])["id"])
        sueldo = make_category(auth_headers, name="Sueldo", type="income")
        propio = crear_sobre()
        crear_regla(status_code=422, type="income", category_id=sueldo["id"], fund_id=propio["id"])
        client.post(f"{FONDOS}{propio['id']}/archive", headers=auth_headers)
        crear_regla(status_code=409, fund_id=propio["id"])
        ajena = make_account(other_user["headers"], balance="10.00")
        body = {"name": "X", "kind": "goal", "target_amount": "10.00", "account_id": ajena["id"]}
        ajeno = client.post(FONDOS, json=body, headers=other_user["headers"]).json()
        crear_regla(status_code=404, fund_id=ajeno["id"])

    def test_poner_conservar_y_quitar(self, client, auth_headers, crear_regla, crear_sobre):
        sobre, regla = crear_sobre(), crear_regla()
        for body, esperado in (
            ({"fund_id": sobre["id"]}, sobre["id"]),
            ({"amount": "1.00"}, sobre["id"]),
            ({"fund_id": None}, None),
        ):
            r = client.put(f"{URL}{regla['id']}", json=body, headers=auth_headers)
            assert r.status_code == 200, r.text
            assert r.json()["fund_id"] == esperado

    def test_mover_la_regla_exige_soltar_el_sobre(self, client, auth_headers, crear_regla, crear_sobre, make_account):
        otra = make_account(auth_headers, name="Otra", balance="10.00")
        regla = crear_regla(fund_id=crear_sobre()["id"])
        url = f"{URL}{regla['id']}"
        assert client.put(url, json={"account_id": otra["id"]}, headers=auth_headers).status_code == 422
        r = client.put(url, json={"account_id": otra["id"], "fund_id": None}, headers=auth_headers)
        assert r.status_code == 200 and r.json()["account_id"] == otra["id"]

    def test_el_sobre_con_reglas_no_cambia_de_cuenta(
        self, client, auth_headers, crear_regla, crear_sobre, make_account
    ):
        otra, sobre = make_account(auth_headers, name="Otra", balance="10.00"), crear_sobre()
        crear_regla(fund_id=sobre["id"])
        r = client.put(f"{FONDOS}{sobre['id']}", json={"account_id": otra["id"]}, headers=auth_headers)
        assert r.status_code == 409, r.text

    def test_borrar_el_sobre_deja_la_regla_sin_sobre(self, client, auth_headers, crear_regla, crear_sobre, resumen):
        sobre = crear_sobre("300000")
        crear_regla(fund_id=sobre["id"])
        assert client.delete(f"{FONDOS}{sobre['id']}", headers=auth_headers).status_code in (200, 204)
        assert client.get(URL, headers=auth_headers).json()[0]["fund_id"] is None
        assert resumen() == (D("1200000"), D("200000"), D("1000000"))

    def test_borrar_usuario_con_reglas_enlazadas(self, db_session, test_user, crear_regla, crear_sobre):
        crear_regla(fund_id=crear_sobre("10")["id"])
        delete_user_cascade(db_session, db_session.get(models.User, test_user["id"]))
        db_session.commit()
        assert db_session.query(models.RecurringRule).count() == 0


class TestPreferenciaOtrasMonedas:
    def test_apagada_por_defecto_y_no_toca_la_moneda(self, client, auth_headers):
        url = "/api/v1/users/me/preferences"
        inicial = client.get(url, headers=auth_headers).json()
        assert inicial["show_other_currencies"] is False
        for valor in (True, False):
            r = client.patch(url, json={"show_other_currencies": valor}, headers=auth_headers)
            assert r.status_code == 200, r.text
            assert r.json() == inicial | {"show_other_currencies": valor}
            assert client.get(url, headers=auth_headers).json() == r.json()
