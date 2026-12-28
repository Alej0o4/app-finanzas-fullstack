"""Fase 50 (D50-21): `conftest.py` abarata bcrypt para la suite; la app debe conservar su coste."""

import os
import subprocess
import sys
from pathlib import Path


def test_la_app_conserva_el_coste_normal_de_bcrypt():
    """Se mira en un proceso aparte: en este, `conftest.py` ya bajó las rondas."""
    codigo = "from app.core.security import get_password_hash; print(get_password_hash('Contrasena10'))"
    salida = subprocess.run(
        [sys.executable, "-c", codigo],
        cwd=Path(__file__).resolve().parents[1],
        env={**os.environ, "SECRET_KEY": "test-secret-key-solo-para-pytest-no-usar-en-real"},
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    # Formato `$2b$<rondas>$…`: 12 es el default de passlib, el que usa producción.
    assert salida.split("$")[2] == "12"
