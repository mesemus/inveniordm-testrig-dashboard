"""the dependency audit is counted apart from the tests

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-18 12:00:00.000000

Audit findings are vulnerabilities, not test failures: a run whose tests all pass is green even
with findings. The run's package and test counts leave the audit package out; its findings and
their worst severity get their own columns (run.audit_findings, run.audit_severity), and the
audit package row its worst severity (package_result.severity).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0010"
down_revision: str | Sequence[str] | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Same order as status.SEVERITY_RANKS.
SEVERITY_RANK_SQL = (
    "CASE tr.severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'moderate' THEN 2"
    " WHEN 'medium' THEN 2 WHEN 'low' THEN 3 ELSE 4 END"
)
COUNTS = ("tests_total", "tests_failed", "tests_skipped")


def upgrade() -> None:
    op.execute("ALTER TABLE package_result ADD COLUMN severity TEXT")
    op.execute("ALTER TABLE run ADD COLUMN audit_findings INTEGER, ADD COLUMN audit_severity TEXT")
    op.execute(
        "UPDATE package_result pr SET severity = worst.severity FROM ("  # noqa: S608 (constant SQL)
        " SELECT DISTINCT ON (tr.run_id) tr.run_id, tr.severity"
        " FROM test_result tr JOIN test_case tc ON tc.id = tr.test_case_id"
        " WHERE tc.package = 'audit' AND tr.severity IS NOT NULL"
        f" ORDER BY tr.run_id, {SEVERITY_RANK_SQL}"
        ") worst WHERE pr.run_id = worst.run_id AND pr.package = 'audit'"
    )
    subtract = ", ".join(f"{name} = r.{name} - COALESCE(pr.{name}, 0)" for name in COUNTS)
    op.execute(
        "UPDATE run r SET audit_findings = pr.tests_failed, audit_severity = pr.severity,"  # noqa: S608
        " packages_total = r.packages_total - 1,"
        " packages_failed = r.packages_failed"
        " - CASE WHEN pr.status IN ('failed', 'error') THEN 1 ELSE 0 END,"
        f" {subtract}"
        " FROM package_result pr"
        " WHERE pr.run_id = r.id AND pr.package = 'audit' AND r.packages_total IS NOT NULL"
    )


def downgrade() -> None:
    add = ", ".join(f"{name} = r.{name} + COALESCE(pr.{name}, 0)" for name in COUNTS)
    op.execute(
        "UPDATE run r SET packages_total = r.packages_total + 1,"  # noqa: S608 (constant SQL)
        " packages_failed = r.packages_failed"
        " + CASE WHEN pr.status IN ('failed', 'error') THEN 1 ELSE 0 END,"
        f" {add}"
        " FROM package_result pr"
        " WHERE pr.run_id = r.id AND pr.package = 'audit' AND r.packages_total IS NOT NULL"
    )
    op.execute("ALTER TABLE run DROP COLUMN audit_findings, DROP COLUMN audit_severity")
    op.execute("ALTER TABLE package_result DROP COLUMN severity")
