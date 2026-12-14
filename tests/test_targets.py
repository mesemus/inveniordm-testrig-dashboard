import time

from sqlalchemy import select

from invenio_testrig_dashboard.models import Run
from invenio_testrig_dashboard.models import Target as TargetRow
from invenio_testrig_dashboard.settings import ConfiguredTarget
from invenio_testrig_dashboard.status import RunStatus, RunTrigger
from invenio_testrig_dashboard.targets import sync_targets

SEED = "oarepo/invenio-rdm-seed"
RUNNER = "oarepo/runner"


def target(
    code: str,
    branch: str | None = None,
    *,
    name: str | None = None,
    schedule: str = "0 1 * * *",
    seed: str = SEED,
    runner: str = RUNNER,
) -> ConfiguredTarget:
    return ConfiguredTarget(code, name or code, seed, runner, branch or code, schedule, True, [])


def targets(*codes: str, schedule: str = "0 1 * * *") -> list[ConfiguredTarget]:
    return [target(code, schedule=schedule) for code in codes]


def rows(session) -> dict[str, tuple[str, bool]]:
    # Select columns, not ORM objects, so values always come fresh from the database.
    result = session.execute(select(TargetRow.code, TargetRow.schedule, TargetRow.enabled))
    return {code: (schedule, enabled) for code, schedule, enabled in result}


def repos(session) -> dict[str, tuple[str, str | None, str | None]]:
    result = session.execute(
        select(
            TargetRow.code, TargetRow.branch, TargetRow.seed_repository, TargetRow.runner_repository
        )
    )
    return {code: (branch, seed, runner) for code, branch, seed, runner in result}


def test_sync_inserts_all_targets(session):
    changes = sync_targets(session, targets("master", "14.x"))

    assert set(rows(session)) == {"master", "14.x"}
    assert all(enabled for _, enabled in rows(session).values())
    assert changes.added == ["master", "14.x"]


def test_sync_updates_changed_schedule(session):
    sync_targets(session, targets("master"))

    changes = sync_targets(session, targets("master", schedule="0 2 * * *"))

    assert rows(session)["master"] == ("0 2 * * *", True)
    assert changes.updated == ["master"]


def test_sync_disables_removed_target_but_keeps_row(session):
    sync_targets(session, targets("master", "14.x"))

    changes = sync_targets(session, targets("master"))

    assert rows(session)["14.x"] == ("0 1 * * *", False)
    assert changes.disabled == ["14.x"]


def test_sync_reenables_target(session):
    sync_targets(session, targets("master", "14.x"))
    sync_targets(session, targets("master"))

    changes = sync_targets(session, targets("master", "14.x"))

    assert rows(session)["14.x"] == ("0 1 * * *", True)
    assert changes.updated == ["14.x"]


def test_sync_empty_list_disables_everything(session):
    sync_targets(session, targets("master", "14.x"))

    changes = sync_targets(session, [])

    assert all(not enabled for _, enabled in rows(session).values())
    assert changes.disabled == ["14.x", "master"]


def test_unchanged_target_keeps_updated_at(session):
    sync_targets(session, targets("master"))
    before = session.scalar(select(TargetRow.updated_at))
    session.commit()  # now() is the transaction start time, so use a new transaction
    time.sleep(0.01)

    changes = sync_targets(session, targets("master"))

    assert changes.updated == []
    assert session.scalar(select(TargetRow.updated_at)) == before


def test_sync_stores_the_repositories(session):
    changes = sync_targets(
        session,
        [target("rdm-master", "master"), target("other-master", "master", seed="other/seed")],
    )

    assert changes.added == ["rdm-master", "other-master"]
    assert repos(session) == {
        "rdm-master": ("master", SEED, RUNNER),
        "other-master": ("master", "other/seed", RUNNER),
    }


def test_sync_updates_changed_repositories(session):
    sync_targets(session, [target("rdm", "master")])

    changes = sync_targets(session, [target("rdm", "main", seed="new/seed", runner="new/runner")])

    assert changes.updated == ["rdm"]
    assert repos(session) == {"rdm": ("main", "new/seed", "new/runner")}


def _legacy_target(session, branch: str) -> int:
    """A row as migration 0007 leaves it: named after its branch, no repositories."""
    row = TargetRow(code=branch, name=branch, branch=branch, schedule="0 1 * * *", enabled=True)
    session.add(row)
    session.flush()
    session.add(
        Run(
            target_id=row.id,
            status=RunStatus.COMPLETED,
            trigger=RunTrigger.SCHEDULE,
            testrig_ref="x",
        )
    )
    session.flush()
    return row.id


def test_a_configured_target_adopts_the_legacy_row_of_its_branch(session):
    legacy_id = _legacy_target(session, "master")

    changes = sync_targets(session, [target("rdm-master", "master")])

    # Same row (its runs stay with it), new name, repositories filled in.
    assert session.scalar(select(TargetRow.id).where(TargetRow.code == "rdm-master")) == (legacy_id)
    assert repos(session) == {"rdm-master": ("master", SEED, RUNNER)}
    assert changes.updated == ["rdm-master"]
    assert changes.added == []
    assert session.scalar(select(Run.target_id)) == legacy_id


def test_a_legacy_row_is_adopted_once(session):
    _legacy_target(session, "master")

    changes = sync_targets(
        session,
        [target("first", "master"), target("second", "master", seed="other/seed")],
    )

    assert changes.updated == ["first"]
    assert changes.added == ["second"]
    assert set(repos(session)) == {"first", "second"}


def test_a_legacy_row_keeps_its_name_when_configured_by_it(session):
    legacy_id = _legacy_target(session, "master")

    sync_targets(session, [target("rdm", "master"), target("master", "master")])

    # "master" is configured by code: that target gets the row, "rdm" starts fresh.
    assert session.scalar(select(TargetRow.id).where(TargetRow.code == "master")) == legacy_id
    assert repos(session)["master"] == ("master", SEED, RUNNER)


def test_an_unconfigured_legacy_row_is_disabled_and_kept(session):
    _legacy_target(session, "13.x")

    changes = sync_targets(session, [target("rdm", "master")])

    assert changes.disabled == ["13.x"]
    assert repos(session)["13.x"] == ("13.x", None, None)


def test_sync_updates_a_renamed_target_in_place(session):
    sync_targets(session, [target("rdm", "master", name="RDM")])
    row_id = session.scalar(select(TargetRow.id))

    changes = sync_targets(session, [target("rdm", "master", name="InvenioRDM master")])

    assert changes.updated == ["rdm"]
    assert session.execute(select(TargetRow.id, TargetRow.name)).one() == (
        row_id,
        "InvenioRDM master",
    )
