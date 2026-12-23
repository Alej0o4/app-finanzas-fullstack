"""fase_47_funds_monthly_contribution

Revision ID: b7e2f4a9c318
Revises: a9d4c7e2b516
Create Date: 2026-12-23 00:00:00.000000

`funds.monthly_contribution` (docs/specs/fase_47_spec.md, D47-19): aporte mensual fijo, nullable y
positivo. Aditiva, sin transformar datos.

`batch_alter_table` para que SQLite (opt-in offline de la suite) también migre.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7e2f4a9c318"
down_revision: str | None = "a9d4c7e2b516"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CK = "ck_funds_monthly_contribution_positive"


def upgrade() -> None:
    with op.batch_alter_table("funds") as batch_op:
        batch_op.add_column(sa.Column("monthly_contribution", sa.Numeric(14, 2), nullable=True))
        batch_op.create_check_constraint(CK, "monthly_contribution IS NULL OR monthly_contribution > 0")


def downgrade() -> None:
    with op.batch_alter_table("funds") as batch_op:
        batch_op.drop_constraint(CK, type_="check")
        batch_op.drop_column("monthly_contribution")
