"""audit cases carry their ecosystem; audit results their severity

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-15 12:00:00.000000

testrig now audits JavaScript (pnpm audit) besides Python (pip-audit), and the dashboard names a
vulnerability case's class ``ecosystem/package`` (parsing._audit_cases). The existing audit cases
were all Python: rename them to ``python/<package>`` and recompute their key, so their history
continues instead of showing every open vulnerability as fixed and new again.

testrig also reports each vulnerability's severity (low / moderate / high / critical). It is
stored per result, not in the case's identity: advisories get rescored.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Same value as models.case_key() (see migration 0002).
KEY_HASH_SQL = (
    "sha256(convert_to(package, 'UTF8') || '\\x00'::bytea"
    " || convert_to(classname, 'UTF8') || '\\x00'::bytea"
    " || convert_to(name, 'UTF8'))"
)
# The audit package's own result (pass / log pointer) lives under this class: not a vulnerability.
SUITE_CLASSNAME = "<suite>"


def upgrade() -> None:
    op.add_column("test_result", sa.Column("severity", sa.Text(), nullable=True))
    op.execute(
        "UPDATE test_case SET classname = 'python/' || classname "  # noqa: S608 (constant SQL)
        f"WHERE package = 'audit' AND classname <> '{SUITE_CLASSNAME}'"
    )
    op.execute(f"UPDATE test_case SET key_hash = {KEY_HASH_SQL} WHERE package = 'audit'")  # noqa: S608


def downgrade() -> None:
    op.drop_column("test_result", "severity")
    op.execute(
        "UPDATE test_case SET classname = substr(classname, length('python/') + 1) "
        "WHERE package = 'audit' AND classname LIKE 'python/%'"
    )
    op.execute(f"UPDATE test_case SET key_hash = {KEY_HASH_SQL} WHERE package = 'audit'")  # noqa: S608
