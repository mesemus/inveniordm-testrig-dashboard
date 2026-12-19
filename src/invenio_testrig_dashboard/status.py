from collections import Counter
from collections.abc import Iterable
from enum import IntEnum, StrEnum


class RunStatus(StrEnum):
    REQUESTED = "requested"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    INFRA_ERROR = "infra_error"
    LOST = "lost"


class RunTrigger(StrEnum):
    SCHEDULE = "schedule"
    MANUAL = "manual"


class PackageStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"
    NOT_RUN = "not_run"


class TestStatus(IntEnum):
    PASSED = 0
    FAILED = 1
    ERROR = 2
    SKIPPED = 3


# Used with `.in_(FAILING)`; it is a plain tuple, not an enum member.
FAILING = (TestStatus.FAILED, TestStatus.ERROR)

# testrig's synthetic package holding the dependency audit (pip-audit, pnpm audit). Its findings
# are not test failures: they are kept out of the run's test and package counts.
AUDIT_PACKAGE = "audit"

# GitHub advisory scale, most severe first (testrig reports it for pip-audit and pnpm audit).
SEVERITY_RANKS = {"critical": 0, "high": 1, "moderate": 2, "medium": 2, "low": 3}


def worst_severity(severities: Iterable[str | None]) -> str | None:
    """The most severe of the given severities; unknown values rank below "low"."""
    known = [severity for severity in severities if severity]
    return min(known, key=lambda severity: SEVERITY_RANKS.get(severity, 4), default=None)


def severity_counts(severities: Iterable[str | None]) -> dict[str, int]:
    """Findings per severity; "medium" counts as "moderate", a missing severity as "unknown"."""
    return dict(Counter("moderate" if s == "medium" else s or "unknown" for s in severities))
