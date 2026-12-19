"""Targets overview, per-target runs, matrix, and trend."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from ..history import NEWEST_FIRST, completed_runs
from ..models import PackageResult, Run, Target
from ..status import RunStatus
from .deps import SessionDep, target_or_404
from .pagination import Page, PageNumber, PageSize, TargetCode, paginate
from .schemas import (
    MatrixOut,
    MatrixPackage,
    MatrixRun,
    RunListItem,
    RunSummary,
    TargetOut,
    TrendPoint,
)
from .sorting import RUN_STATUS_RANK, Order, apply_sort

router = APIRouter(prefix="/api", tags=["targets"])

RunSortField = Literal["created", "status", "trigger", "duration", "failing", "error"]
RUN_SORT_COLUMNS = {
    "created": [Run.created_at],
    # Within a status: the most failing tests first (asc) for completed runs.
    "status": [RUN_STATUS_RANK, -Run.tests_failed],
    "trigger": [Run.trigger, Run.triggered_by],
    "duration": [Run.finished_at - Run.started_at],
    "failing": [Run.tests_failed],
    "error": [Run.error],
}


def _latest_runs(session, completed_only: bool) -> dict[int, RunSummary]:
    rn = func.row_number().over(partition_by=Run.target_id, order_by=list(NEWEST_FIRST)).label("rn")
    stmt = select(
        Run.target_id,
        Run.uid,
        Run.status,
        Run.created_at,
        Run.tests_total,
        Run.tests_failed,
        Run.packages_total,
        Run.packages_failed,
        Run.audit_findings,
        Run.audit_severity,
        Run.audit_counts,
        Run.progress_total,
        Run.progress_done,
        Run.progress_failed,
        Run.progress_at,
        rn,
    )
    if completed_only:
        stmt = stmt.where(Run.status == RunStatus.COMPLETED)
    ranked = stmt.subquery()
    rows = session.execute(select(ranked).where(ranked.c.rn == 1)).all()
    # Two of these run per /api/targets request (all runs, then completed runs);
    # fine at a few thousand runs.
    return {row.target_id: RunSummary.model_validate(row) for row in rows}


@router.get("/targets", response_model=list[TargetOut])
def list_targets(session: SessionDep) -> list[TargetOut]:
    targets = session.execute(
        select(
            Target.id,
            Target.code,
            Target.name,
            Target.seed_repository,
            Target.branch,
            Target.enabled,
            Target.schedule,
        ).order_by(Target.code)
    ).all()
    latest = _latest_runs(session, completed_only=False)
    completed = _latest_runs(session, completed_only=True)
    return [
        TargetOut(
            code=target.code,
            name=target.name,
            seed_repository=target.seed_repository,
            branch=target.branch,
            enabled=target.enabled,
            schedule=target.schedule,
            latest_run=latest.get(target.id),
            latest_completed_run=completed.get(target.id),
        )
        for target in targets
    ]


@router.get("/targets/{code}/runs", response_model=Page[RunListItem])
def target_runs(
    code: TargetCode,
    session: SessionDep,
    page: PageNumber = 0,
    page_size: PageSize = 50,
    status: Annotated[list[RunStatus] | None, Query()] = None,
    sort: RunSortField = "created",
    order: Order | None = None,
) -> Page[RunListItem]:
    target = target_or_404(session, code)
    stmt = select(
        Run.uid,
        Run.status,
        Run.trigger,
        Run.triggered_by,
        Run.created_at,
        Run.started_at,
        Run.finished_at,
        Run.tests_total,
        Run.tests_failed,
        Run.packages_total,
        Run.packages_failed,
        Run.audit_findings,
        Run.audit_severity,
        Run.audit_counts,
        Run.error,
        Run.progress_total,
        Run.progress_done,
        Run.progress_failed,
        Run.progress_at,
    ).where(Run.target_id == target.id)
    if status:
        stmt = stmt.where(Run.status.in_(status))
    # Without an explicit order: newest first for the date, the natural (asc) order otherwise.
    order = order or ("desc" if sort == "created" else "asc")
    stmt = apply_sort(stmt, RUN_SORT_COLUMNS[sort], order, NEWEST_FIRST)

    rows, total = paginate(session, stmt, page, page_size)
    return Page(
        items=[RunListItem.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/targets/{code}/matrix", response_model=MatrixOut)
def target_matrix(
    code: TargetCode,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> MatrixOut:
    target = target_or_404(session, code)
    runs = session.execute(
        completed_runs(target.id, Run.id, Run.uid, Run.created_at).limit(limit)
    ).all()
    runs = list(reversed(runs))  # oldest -> newest for the UI

    cells: dict[tuple[int, str], object] = {}
    severities: dict[tuple[int, str], str | None] = {}
    if runs:
        for row in session.execute(
            select(
                PackageResult.run_id,
                PackageResult.package,
                PackageResult.status,
                PackageResult.severity,
            ).where(PackageResult.run_id.in_([run.id for run in runs]))
        ):
            cells[(row.run_id, row.package)] = row.status
            severities[(row.run_id, row.package)] = row.severity

    packages = sorted({package for _, package in cells})
    return MatrixOut(
        runs=[MatrixRun(uid=run.uid, created_at=run.created_at) for run in runs],
        packages=[
            MatrixPackage(
                package=package,
                cells=[cells.get((run.id, package)) for run in runs],
                severities=[severities.get((run.id, package)) for run in runs],
            )
            for package in packages
        ],
    )


@router.get("/targets/{code}/trend", response_model=list[TrendPoint])
def target_trend(
    code: TargetCode,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=365)] = 90,
) -> list[TrendPoint]:
    target = target_or_404(session, code)
    duration = func.extract("epoch", Run.finished_at - Run.started_at).label("duration_s")
    rows = session.execute(
        completed_runs(
            target.id,
            Run.uid,
            Run.created_at,
            Run.tests_total,
            Run.tests_failed,
            Run.packages_failed,
            duration,
        ).limit(limit)
    ).all()
    return [
        TrendPoint(
            uid=row.uid,
            created_at=row.created_at,
            tests_total=row.tests_total,
            tests_failed=row.tests_failed,
            packages_failed=row.packages_failed,
            duration_s=float(row.duration_s) if row.duration_s is not None else None,
        )
        for row in reversed(rows)
    ]
