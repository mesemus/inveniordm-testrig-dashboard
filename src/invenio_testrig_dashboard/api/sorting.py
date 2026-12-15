"""Server-side sorting for the paginated lists (the grids sort the whole list, not one page)."""

from collections.abc import Sequence
from typing import Any, Literal

from sqlalchemy import ColumnElement, Select, case

from ..models import Run, TestResult
from ..status import RunStatus, TestStatus

Order = Literal["asc", "desc"]


def test_status_rank(status: Any) -> ColumnElement[int]:
    """Failing first, then passed, skipped last; NULL (test missing on one side) after all."""
    return case(
        (status == int(TestStatus.FAILED), 0),
        (status == int(TestStatus.ERROR), 1),
        (status == int(TestStatus.PASSED), 2),
        (status == int(TestStatus.SKIPPED), 3),
        else_=None,
    )


# Audit findings: most severe first; ordinary tests (no severity) and unknown values last.
SEVERITY_RANK = case(
    (TestResult.severity == "critical", 0),
    (TestResult.severity == "high", 1),
    (TestResult.severity.in_(("moderate", "medium")), 2),
    (TestResult.severity == "low", 3),
    (TestResult.severity.is_not(None), 4),
    else_=5,
)

# Problems first: what needs attention, then what is still going on, then finished.
RUN_STATUS_RANK = case(
    (Run.status == RunStatus.INFRA_ERROR, 0),
    (Run.status == RunStatus.LOST, 1),
    (Run.status == RunStatus.RUNNING, 2),
    (Run.status == RunStatus.QUEUED, 3),
    (Run.status == RunStatus.REQUESTED, 4),
    else_=5,
)


def apply_sort[StmtT: Select](
    stmt: StmtT,
    # SQL expressions (columns, ORM attributes, CASE); one key, or a list of keys.
    column: Any,
    order: Order,
    tie_breakers: Sequence[Any],
) -> StmtT:
    """Order by ``column`` (one or several keys) in ``order``; NULLs always last.

    The tie-breakers (each already carrying its own direction, or ascending) follow, minus the
    chosen keys, so equal values keep the list's usual order and pagination stays stable.
    """
    keys = list(column) if isinstance(column, list | tuple) else [column]
    primary = [(key.asc() if order == "asc" else key.desc()).nulls_last() for key in keys]
    rest = [
        breaker
        for breaker in tie_breakers
        if not any(breaker is key or getattr(breaker, "element", None) is key for key in keys)
    ]
    return stmt.order_by(*primary, *rest)
