"""target code, name and repositories

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-14 12:00:00.000000

Targets used to be identified by their branch in one seed repository. Now each target has its
own seed and runner repository, a configured ``code`` (its identity) and a human ``name``.
Existing targets get ``code = name = branch`` and NULL repositories; the next
``migrate-and-sync`` lets a configured target adopt them by branch (targets.sync_targets),
keeping their history.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("target", sa.Column("code", sa.Text(), nullable=True))
    op.add_column("target", sa.Column("name", sa.Text(), nullable=True))
    op.add_column("target", sa.Column("seed_repository", sa.Text(), nullable=True))
    op.add_column("target", sa.Column("runner_repository", sa.Text(), nullable=True))
    op.execute("UPDATE target SET code = branch, name = branch")
    op.alter_column("target", "code", nullable=False)
    op.alter_column("target", "name", nullable=False)
    op.drop_constraint(op.f("uq_target_branch"), "target", type_="unique")
    op.create_unique_constraint(op.f("uq_target_code"), "target", ["code"])


def downgrade() -> None:
    # Fails if two targets share a branch (only possible after the upgrade): nothing to guess.
    op.drop_constraint(op.f("uq_target_code"), "target", type_="unique")
    op.create_unique_constraint(op.f("uq_target_branch"), "target", ["branch"])
    op.drop_column("target", "runner_repository")
    op.drop_column("target", "seed_repository")
    op.drop_column("target", "name")
    op.drop_column("target", "code")
