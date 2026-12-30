"""fase 59: recurring_rules.source_name

Descripción del cargo del que salió la regla: renombrarla no hace volver la sugerencia. Las reglas existentes se
rellenan con su nombre actual.

Revision ID: b6d1f8a3c294
Revises: a9c4e2f7b513
Create Date: 2026-12-30

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b6d1f8a3c294"
down_revision: str | None = "a9c4e2f7b513"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("recurring_rules", sa.Column("source_name", sa.String(length=100), nullable=True))
    op.execute("UPDATE recurring_rules SET source_name = name")
    with op.batch_alter_table("recurring_rules") as batch:
        batch.alter_column("source_name", existing_type=sa.String(length=100), nullable=False)


def downgrade() -> None:
    op.drop_column("recurring_rules", "source_name")
