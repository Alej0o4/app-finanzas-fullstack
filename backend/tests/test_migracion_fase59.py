"""Migración de la Fase 59 (D59-5): `recurring_rules.source_name` se rellena con el nombre actual."""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import NullPool

from app.core.database import engine_kwargs_for_url
from tests.test_migracion_fechas_fase34 import _alembic, url_migrable  # noqa: F401  (fixture)

REV_ANTERIOR = "a9c4e2f7b513"

_REGLA = (
    "INSERT INTO recurring_rules (id, user_id, account_id, category_id, name, type, amount, frequency, start_date, "
    "next_date) VALUES (:id, 1, 1, 1, 'Seguro', 'expense', 10, 'yearly', '2026-01-01', '2027-01-01')"
)


def test_rellena_con_el_nombre_y_queda_obligatoria(url_migrable):  # noqa: F811
    _alembic(url_migrable, "upgrade", REV_ANTERIOR)
    engine = create_engine(url_migrable, poolclass=NullPool, **engine_kwargs_for_url(url_migrable))
    try:
        # SQL crudo: el ORM ya conoce la columna que esta revisión todavía no tiene.
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (id, email, full_name, weekly_summary_enabled, email_verified) "
                    "VALUES (1, 'a@example.com', 'X', true, false)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO accounts (id, name, type, balance, opening_balance, currency, highlighted, user_id) "
                    "VALUES (1, 'A', 'cash', 0, 0, 'COP', false, 1)"
                )
            )
            conn.execute(text("INSERT INTO categories (id, name, type, user_id) VALUES (1, 'C', 'expense', 1)"))
            conn.execute(text(_REGLA), {"id": 1})

        _alembic(url_migrable, "upgrade", "head")
        with engine.connect() as conn:
            assert conn.execute(text("SELECT source_name FROM recurring_rules")).scalar() == "Seguro"
        with pytest.raises(IntegrityError), engine.begin() as conn:
            conn.execute(text(_REGLA), {"id": 2})

        _alembic(url_migrable, "downgrade", REV_ANTERIOR)
        with engine.connect() as conn:
            assert conn.execute(text("SELECT name FROM recurring_rules")).scalar() == "Seguro"
        _alembic(url_migrable, "upgrade", "head")
    finally:
        engine.dispose()
