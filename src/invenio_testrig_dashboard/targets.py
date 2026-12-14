from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .models import Target as TargetRow
from .settings import ConfiguredTarget


@dataclass
class TargetSyncChanges:
    added: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    disabled: list[str] = field(default_factory=list)


_SYNCED = ("name", "branch", "seed_repository", "runner_repository", "schedule", "enabled")


def sync_targets(
    session: Session, configured_targets: Iterable[ConfiguredTarget]
) -> TargetSyncChanges:
    """Upsert configured targets by code; disable (never delete) the ones no longer configured.

    A configured target whose code is not in the database adopts a *legacy* row (created before
    targets had repositories, migration 0007: ``seed_repository`` is NULL) with the same branch,
    so the history of a target survives the move to codes. Adoption counts as an update.
    """
    configured = {target.code: target for target in configured_targets}
    rows = list(session.scalars(select(TargetRow).execution_options(populate_existing=True)))
    existing = {row.code: row for row in rows}
    legacy = [row for row in rows if row.seed_repository is None]

    changes = TargetSyncChanges()
    for code, target in configured.items():
        row = existing.get(code)
        adopted = False
        if row is None:
            row = next(
                (
                    candidate
                    for candidate in legacy
                    if candidate.branch == target.branch and candidate.code not in configured
                ),
                None,
            )
            if row is not None:
                legacy.remove(row)
                del existing[row.code]
                row.code = code
                existing[code] = row
                adopted = True
        if row is None:
            session.add(
                TargetRow(code=code, **{column: getattr(target, column) for column in _SYNCED})
            )
            changes.added.append(code)
            continue
        changed = [column for column in _SYNCED if getattr(row, column) != getattr(target, column)]
        if changed or adopted:
            for column in changed:
                setattr(row, column, getattr(target, column))
            # Only touch rows that really changed, so updated_at means "last change".
            row.updated_at = func.now()
            changes.updated.append(code)

    changes.disabled = sorted(
        code for code, row in existing.items() if row.enabled and code not in configured
    )
    session.flush()
    if changes.disabled:
        session.execute(
            update(TargetRow)
            .where(TargetRow.code.in_(changes.disabled))
            .values(enabled=False, updated_at=func.now())
        )

    return changes
