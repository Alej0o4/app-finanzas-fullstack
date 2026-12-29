"""fase 52: transactions.recurring_rule_id y recurring_occurrence

Vínculo opcional entre un movimiento y la ocurrencia recurrente que resolvió. Sin datos que rellenar: las
confirmaciones anteriores no guardaron de qué regla vinieron.

Revision ID: c4d8e1f7a263
Revises: b7e2f4a9c318
Create Date: 2026-12-29

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c4d8e1f7a263"
down_revision: str | None = "b7e2f4a9c318"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


FK = "fk_transactions_recurring_rule_id"


# `batch_alter_table` para que SQLite (opt-in offline de la suite) también migre.
def upgrade() -> None:
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.add_column(sa.Column("recurring_rule_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("recurring_occurrence", sa.Date(), nullable=True))
        batch_op.create_foreign_key(FK, "recurring_rules", ["recurring_rule_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.drop_constraint(FK, type_="foreignkey")
        batch_op.drop_column("recurring_occurrence")
        batch_op.drop_column("recurring_rule_id")
