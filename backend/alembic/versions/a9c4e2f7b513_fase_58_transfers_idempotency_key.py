"""fase 58: transfers.idempotency_key y request_hash

Clave de idempotencia opcional de `POST /transfers/`, única por usuario. Las filas existentes quedan en NULL y
fuera del índice.

Revision ID: a9c4e2f7b513
Revises: f3b8d5a1c627
Create Date: 2026-12-30

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a9c4e2f7b513"
down_revision: str | None = "f3b8d5a1c627"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("transfers", sa.Column("idempotency_key", sa.String(length=255), nullable=True))
    op.add_column("transfers", sa.Column("request_hash", sa.String(length=64), nullable=True))
    op.create_index(
        "uq_transfers_user_key",
        "transfers",
        ["user_id", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
        sqlite_where=sa.text("idempotency_key IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_transfers_user_key", table_name="transfers")
    op.drop_column("transfers", "request_hash")
    op.drop_column("transfers", "idempotency_key")
