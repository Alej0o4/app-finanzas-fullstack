"""fase 53: fund_entries.idempotency_key

Clave de idempotencia opcional de aportes y retiros, única por usuario. Las filas existentes quedan
en NULL y fuera del índice.

Revision ID: d1f5b9c3e847
Revises: c4d8e1f7a263
Create Date: 2026-12-29

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d1f5b9c3e847"
down_revision: str | None = "c4d8e1f7a263"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("fund_entries", sa.Column("idempotency_key", sa.String(length=255), nullable=True))
    op.create_index(
        "uq_fund_entries_user_key",
        "fund_entries",
        ["user_id", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
        sqlite_where=sa.text("idempotency_key IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_fund_entries_user_key", table_name="fund_entries")
    op.drop_column("fund_entries", "idempotency_key")
