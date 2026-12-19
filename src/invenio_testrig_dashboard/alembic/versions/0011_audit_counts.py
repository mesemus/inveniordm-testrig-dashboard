"""the run keeps its audit findings per severity

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-19 22:00:00.000000

run.audit_counts = {severity: findings}, e.g. {"high": 1, "moderate": 4}; "medium" counts as
"moderate", a finding without a severity as "unknown". Filled from the stored audit results;
a run with an audit but no findings gets {}.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# status.FAILING: TestStatus.FAILED, TestStatus.ERROR
FAILING_SQL = "(1, 2)"


def upgrade() -> None:
    op.execute("ALTER TABLE run ADD COLUMN audit_counts JSONB")
    op.execute("UPDATE run SET audit_counts = '{}' WHERE audit_findings IS NOT NULL")
    op.execute(
        "UPDATE run r SET audit_counts = c.counts FROM ("  # noqa: S608 (constant SQL)
        " SELECT run_id, jsonb_object_agg(severity, findings) AS counts FROM ("
        "  SELECT tr.run_id,"
        "   COALESCE(CASE tr.severity WHEN 'medium' THEN 'moderate' ELSE tr.severity END,"
        "    'unknown') AS severity,"
        "   count(*) AS findings"
        "  FROM test_result tr JOIN test_case tc ON tc.id = tr.test_case_id"
        f"  WHERE tc.package = 'audit' AND tr.status IN {FAILING_SQL}"
        "  GROUP BY 1, 2"
        " ) per_severity GROUP BY run_id"
        ") c WHERE r.id = c.run_id"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE run DROP COLUMN audit_counts")
