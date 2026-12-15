"""audit results carry their severity

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-15 15:00:00.000000

testrig reports each vulnerability's severity (low / moderate / high / critical). It is stored
per result, not in the case's identity: advisories get rescored.

v0.9.0 briefly added this column inside 0008 after 0008 had already been deployed (v0.8.1), so
databases upgraded from v0.8.1 never got it, while fresh ones did: hence IF (NOT) EXISTS.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE test_result ADD COLUMN IF NOT EXISTS severity TEXT")


def downgrade() -> None:
    op.execute("ALTER TABLE test_result DROP COLUMN IF EXISTS severity")
