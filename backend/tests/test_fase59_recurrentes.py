"""Fase 59: aviso al reanudar (decisión 3) y sugerencias que no vuelven (decisión 12, QA-065)."""

import pytest
from freezegun import freeze_time

URL = "/api/v1/recurring/"

pytestmark = pytest.mark.usefixtures("_congelar")


@pytest.fixture
def _congelar():
    with freeze_time("2025-03-25T15:00:00Z"):
        yield


@pytest.fixture
def cuenta(make_account, auth_headers):
    return make_account(auth_headers, balance="5000000.00")["id"]


@pytest.fixture
def categoria(make_category, auth_headers):
    return make_category(auth_headers)["id"]


def _ok(resp):
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.fixture
def crear(client, auth_headers, cuenta, categoria):
    def _factory(**extra):
        body = {
            "name": "Arriendo",
            "type": "expense",
            "amount": "1500.00",
            "account_id": cuenta,
            "category_id": categoria,
            "frequency": "monthly",
            "start_date": "2025-01-05",
        }
        return _ok(client.post(URL, json=body | extra, headers=auth_headers))

    return _factory


@pytest.fixture
def estado(client, auth_headers):
    return lambda regla, status: _ok(client.put(f"{URL}{regla['id']}", json={"status": status}, headers=auth_headers))


@pytest.fixture
def cargo_anual(client, auth_headers, cuenta, categoria):
    def _factory(*descripciones, montos=("600.00", "600.00")):
        for dia, monto, descripcion in zip(("2024-02-20", "2025-02-20"), montos, descripciones, strict=True):
            body = {
                "amount": monto,
                "type": "expense",
                "account_id": cuenta,
                "category_id": categoria,
                "date": dia,
                "description": descripcion,
            }
            _ok(client.post("/api/v1/transactions/", json=body, headers=auth_headers))

    return _factory


@pytest.fixture
def sugerencias(client, auth_headers):
    return lambda: _ok(client.get(f"{URL}suggestions", headers=auth_headers))


class TestReanudar:
    def test_cuenta_las_vencidas_que_se_descartan(self, client, auth_headers, crear, estado):
        regla = crear()  # vencidas: 5 de enero, febrero y marzo
        assert regla["resume_discards"] == 0  # activa: reanudar no aplica
        assert estado(regla, "paused")["resume_discards"] == 3
        assert _ok(client.get(URL, headers=auth_headers))[0]["resume_discards"] == 3
        reanudada = estado(regla, "active")
        assert (reanudada["next_date"], reanudada["resume_discards"]) == ("2025-04-05", 0)

    def test_la_de_hoy_no_se_descarta(self, crear, estado):
        regla = crear(start_date="2025-02-25")  # vence también hoy, 25 de marzo
        assert estado(regla, "paused")["resume_discards"] == 1
        assert estado(regla, "active")["next_date"] == "2025-03-25"

    def test_futura_no_descarta_nada(self, crear, estado):
        assert estado(crear(start_date="2025-04-01"), "paused")["resume_discards"] == 0


class TestSugerencias:
    def _aceptar(self, crear, sugerencia, **extra):
        return crear(
            **{
                "name": sugerencia["name"],
                "source_name": sugerencia["name"],
                "frequency": "yearly",
                "start_date": sugerencia["suggested_start_date"],
            }
            | extra
        )

    def test_renombrar_la_regla_no_la_hace_volver(self, client, auth_headers, crear, cargo_anual, sugerencias):
        cargo_anual("Seguro carro", "Seguro carro")
        regla = self._aceptar(crear, sugerencias()[0])
        _ok(client.put(f"{URL}{regla['id']}", json={"name": "SOAT"}, headers=auth_headers))
        assert sugerencias() == []

    def test_aceptarla_con_otro_nombre_tampoco(self, crear, cargo_anual, sugerencias):
        cargo_anual("Seguro carro", "Seguro carro")
        self._aceptar(crear, sugerencias()[0], name="SOAT")
        assert sugerencias() == []

    def test_creada_a_mano_recuerda_su_primer_nombre(self, client, auth_headers, crear, cargo_anual, sugerencias):
        cargo_anual("Seguro carro", "Seguro carro")
        regla = crear(name="seguro CARRO")
        _ok(client.put(f"{URL}{regla['id']}", json={"name": "SOAT"}, headers=auth_headers))
        assert sugerencias() == []

    def test_ponerle_el_nombre_del_cargo_la_sigue_ocultando(
        self, client, auth_headers, crear, cargo_anual, sugerencias
    ):
        cargo_anual("Seguro carro", "Seguro carro")
        regla = crear(name="SOAT")
        assert len(sugerencias()) == 1
        _ok(client.put(f"{URL}{regla['id']}", json={"name": "Seguro carro"}, headers=auth_headers))
        assert sugerencias() == []

    def test_descripcion_de_mas_de_100_caracteres(self, crear, cargo_anual, sugerencias):
        descripcion = "Seguro obligatorio " + "x" * 120
        cargo_anual(descripcion, descripcion)
        [sugerencia] = sugerencias()
        assert len(sugerencia["name"]) == 100
        self._aceptar(crear, sugerencia)
        assert sugerencias() == []

    def test_el_corte_en_un_espacio_tambien_coincide(self, crear, cargo_anual, sugerencias):
        descripcion = "x" * 99 + " resto"
        cargo_anual(descripcion, descripcion)
        self._aceptar(crear, sugerencias()[0])
        assert sugerencias() == []

    def test_iguales_hasta_el_100_son_el_mismo_cargo(self, cargo_anual, sugerencias):
        cargo_anual("x" * 100 + " factura 1", "x" * 100 + " factura 2")
        assert [s["occurrences"] for s in sugerencias()] == [2]

    def test_los_espacios_repetidos_no_separan_un_cargo_largo(self, crear, cargo_anual, sugerencias):
        resto = "seguro obligatorio " + "x" * 120
        cargo_anual(f"Pago  {resto}", f"Pago {resto}")
        [sugerencia] = sugerencias()
        self._aceptar(crear, sugerencia)
        assert sugerencias() == []

    def test_los_pagos_de_una_regla_no_se_sugieren_tras_renombrarla_dos_veces(
        self, client, auth_headers, crear, sugerencias
    ):
        regla = crear(name="Seguro carro", frequency="yearly", start_date="2024-03-25")
        _ok(client.put(f"{URL}{regla['id']}", json={"name": "SOAT"}, headers=auth_headers))
        for dia in ("2024-03-25", "2025-03-25"):
            _ok(client.post(f"{URL}{regla['id']}/confirm", json={"occurrence_date": dia}, headers=auth_headers))
        _ok(client.put(f"{URL}{regla['id']}", json={"name": "SOAT Mazda"}, headers=auth_headers))
        assert sugerencias() == []  # los dos pagos quedaron como "SOAT"
        client.delete(f"{URL}{regla['id']}", headers=auth_headers)
        assert [s["name"] for s in sugerencias()] == ["SOAT"]  # sin la regla sí es una sugerencia

    def test_el_origen_no_se_edita(self, client, auth_headers, crear):
        regla = crear()
        resp = client.put(f"{URL}{regla['id']}", json={"source_name": "Otro"}, headers=auth_headers)
        assert resp.status_code == 422

    @pytest.mark.parametrize("valor", ["", "   ", "x" * 101])
    def test_origen_invalido(self, client, auth_headers, cuenta, categoria, valor):
        body = {
            "name": "A",
            "source_name": valor,
            "type": "expense",
            "amount": "1.00",
            "account_id": cuenta,
            "category_id": categoria,
            "frequency": "yearly",
            "start_date": "2025-04-01",
        }
        assert client.post(URL, json=body, headers=auth_headers).status_code == 422
