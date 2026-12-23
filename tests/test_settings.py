import json

import pytest
import yaml
from pydantic import ValidationError

from invenio_testrig_dashboard.settings import ConfigError, Settings

SEED = "oarepo/invenio-rdm-seed"
RUNNER = "oarepo/invenio-testrig-dashboard-runner"


def target(**fields) -> dict:
    """A target entry with the default seed and runner repositories."""
    return {"seed_repository": SEED, "runner_repository": RUNNER} | fields


def with_targets(*targets: dict) -> dict:
    """BASE_CONFIG with these targets; the code is a "code" key, else the branch."""
    by_code = {}
    for fields in targets:
        fields = dict(fields)
        code = fields.pop("code", None) or str(fields.get("branch") or "x")
        by_code[code] = target(**fields)
    return BASE_CONFIG | {"targets": by_code}


BASE_CONFIG = {
    "targets": {"master": target(branch="master", schedule="0 1 * * *")},
    "s3_bucket": "invenio-testrig-dashboard",
    "database_url": "postgresql://dbuser:dbpass@localhost:25432/db",
    "github_token": "ghp_verysecret",
    "s3_access_key": "AKIAVERYSECRET",
    "s3_secret_key": "supersecretkey",
}


def load(tmp_path, monkeypatch, config=None) -> Settings:
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(BASE_CONFIG if config is None else config))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ITD_CONFIG_FILE", str(path))
    return Settings()


def test_loads_yaml_file(tmp_path, monkeypatch):
    settings = load(tmp_path, monkeypatch)

    assert settings.s3_bucket == "invenio-testrig-dashboard"
    assert settings.s3_region == "us-east-1"
    assert settings.lost_after_hours == 6
    (master,) = settings.configured_targets
    assert master.code == "master"
    assert master.name == "master"  # defaults to the code
    assert master.branch == "master"
    assert master.enabled is True
    assert master.seed_repository == SEED
    assert master.runner_repository == RUNNER


def test_env_var_overrides_yaml(tmp_path, monkeypatch):
    monkeypatch.setenv("ITD_S3_REGION", "eu-central-1")

    assert load(tmp_path, monkeypatch).s3_region == "eu-central-1"


def test_nested_env_override(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "ITD_TARGETS",
        json.dumps(
            {"rdm-14": target(name="RDM 14", branch="14.x", schedule="0 2 * * *", enabled=False)}
        ),
    )

    settings = load(tmp_path, monkeypatch, with_targets())

    assert [(t.code, t.name, t.branch, t.enabled) for t in settings.configured_targets] == [
        ("rdm-14", "RDM 14", "14.x", False)
    ]


@pytest.mark.parametrize("field", ["seed_repository", "runner_repository", "branch", "schedule"])
def test_missing_target_field_is_named(tmp_path, monkeypatch, field):
    entry = {k: v for k, v in target(branch="master", schedule="@daily").items() if k != field}

    with pytest.raises(ValidationError, match=field):
        load(tmp_path, monkeypatch, BASE_CONFIG | {"targets": {"master": entry}})


def test_targets_with_their_own_repositories(tmp_path, monkeypatch):
    config = with_targets(
        {"code": "a", "branch": "master", "schedule": "0 1 * * *"},
        {"code": "b", "branch": "master", "schedule": "0 2 * * *", "seed_repository": "other/seed"},
        {
            "code": "c",
            "name": "Third",
            "branch": "main",
            "schedule": "0 3 * * *",
            "seed_repository": "third/seed",
            "runner_repository": "other/runner",
        },
    )

    settings = load(tmp_path, monkeypatch, config)

    assert [
        (t.code, t.name, t.seed_repository, t.branch, t.runner_repository)
        for t in settings.configured_targets
    ] == [
        ("a", "a", SEED, "master", RUNNER),
        ("b", "b", "other/seed", "master", RUNNER),
        ("c", "Third", "third/seed", "main", "other/runner"),
    ]
    assert settings.runner_repositories == [RUNNER, "other/runner"]
    assert settings.target("b").seed_repository == "other/seed"
    assert settings.target("nope") is None


def test_the_same_branch_may_be_tested_twice(tmp_path, monkeypatch):
    config = with_targets(
        {"code": "master", "branch": "master", "schedule": "0 1 * * *"},
        {
            "code": "master-pinned",
            "branch": "master",
            "schedule": "0 2 * * *",
            "testrig_args": ["--patch-mode", "pinned"],
        },
    )

    assert [t.code for t in load(tmp_path, monkeypatch, config).configured_targets] == [
        "master",
        "master-pinned",
    ]


def test_validation_error_hides_secret_inputs(tmp_path, monkeypatch):
    monkeypatch.setenv("ITD_S3_SECRET_KEY", "s3TOPSECRET")
    config = with_targets({"code": "Bad Code", "branch": "master", "schedule": "0 1 * * *"})

    with pytest.raises(ValidationError) as excinfo:
        load(tmp_path, monkeypatch, config)

    text = str(excinfo.value)
    assert "target code 'Bad Code'" in text
    assert "s3TOPSECRET" not in text


@pytest.mark.parametrize("field", ["seed_repository", "runner_repository"])
@pytest.mark.parametrize("value", ["not-a-repo", "../..", "org/.."])
def test_invalid_repository_format(tmp_path, monkeypatch, field, value):
    config = with_targets({"branch": "master", "schedule": "0 1 * * *", field: value})

    with pytest.raises(ValidationError, match=field):
        load(tmp_path, monkeypatch, config)


@pytest.mark.parametrize("branch", ["", "release/14", "has space"])
def test_invalid_target_branch(tmp_path, monkeypatch, branch):
    config = with_targets({"code": "x", "branch": branch, "schedule": "0 1 * * *"})

    with pytest.raises(ValidationError, match="branch"):
        load(tmp_path, monkeypatch, config)


@pytest.mark.parametrize("code", ["RDM", "a b", "a/b", "-x", "", "ř"])
def test_invalid_target_code(tmp_path, monkeypatch, code):
    config = BASE_CONFIG | {"targets": {code: target(branch="master", schedule="@daily")}}

    with pytest.raises(ValidationError, match="target code"):
        load(tmp_path, monkeypatch, config)


@pytest.mark.parametrize("code", ["rdm-master", "rdm-14.0", "v14_0", "14"])
def test_valid_target_codes(tmp_path, monkeypatch, code):
    config = BASE_CONFIG | {"targets": {code: target(branch="master", schedule="@daily")}}

    assert load(tmp_path, monkeypatch, config).configured_targets[0].code == code


@pytest.mark.parametrize("name", ["", "  ", "a\x00b", "a\nb"])
def test_invalid_target_name(tmp_path, monkeypatch, name):
    config = with_targets({"name": name, "branch": "master", "schedule": "0 1 * * *"})

    with pytest.raises(ValidationError, match="name"):
        load(tmp_path, monkeypatch, config)


def test_target_name_is_free_text(tmp_path, monkeypatch):
    config = with_targets(
        {
            "code": "rdm-14",
            "name": "InvenioRDM v14.0 / pinned",
            "branch": "v14.0",
            "schedule": "@daily",
        }
    )

    assert load(tmp_path, monkeypatch, config).target("rdm-14").name == "InvenioRDM v14.0 / pinned"


def test_a_targets_list_is_rejected(tmp_path, monkeypatch):
    config = BASE_CONFIG | {"targets": [{"branch": "master", "schedule": "0 1 * * *"}]}

    with pytest.raises(ValidationError, match="mapping of code"):
        load(tmp_path, monkeypatch, config)


@pytest.mark.parametrize("key", ["seed_repository", "runner_repository", "repositories"])
def test_the_old_top_level_keys_point_to_targets(tmp_path, monkeypatch, key):
    with pytest.raises(ConfigError, match="now set per target under `targets:`"):
        load(tmp_path, monkeypatch, BASE_CONFIG | {key: "x"})


def test_public_url_trailing_slash_is_stripped(tmp_path, monkeypatch):
    settings = load(tmp_path, monkeypatch, BASE_CONFIG | {"public_url": "http://localhost:8000/"})

    assert settings.public_url == "http://localhost:8000"


def test_invalid_public_url(tmp_path, monkeypatch):
    with pytest.raises(ValidationError, match="public_url"):
        load(tmp_path, monkeypatch, BASE_CONFIG | {"public_url": "ftp://example.com"})


def test_negative_lost_after_hours_is_rejected(tmp_path, monkeypatch):
    with pytest.raises(ValidationError, match="lost_after_hours"):
        load(tmp_path, monkeypatch, BASE_CONFIG | {"lost_after_hours": -1})


def test_unknown_yaml_key_is_named(tmp_path, monkeypatch):
    config = BASE_CONFIG | {"taregts": []}

    with pytest.raises(ConfigError, match="taregts"):
        load(tmp_path, monkeypatch, config)


def test_invalid_cron_schedule_is_rejected(tmp_path, monkeypatch):
    config = with_targets({"branch": "master", "schedule": "not a cron"})

    with pytest.raises(ValidationError, match="schedule"):
        load(tmp_path, monkeypatch, config)


def test_testrig_config_is_loaded(tmp_path, monkeypatch):
    config = BASE_CONFIG | {
        "testrig_config": {"github": [], "seed_repository": {"git": "x/y@main"}}
    }

    settings = load(tmp_path, monkeypatch, config)

    assert settings.testrig_config == {"github": [], "seed_repository": {"git": "x/y@main"}}


def test_partial_testrig_config_is_rejected(tmp_path, monkeypatch):
    config = BASE_CONFIG | {"testrig_config": {"seed_repository": {}}}

    with pytest.raises(ValidationError, match="complete testrig config"):
        load(tmp_path, monkeypatch, config)


def test_env_file_ignores_unrelated_variables(tmp_path, monkeypatch):
    config = tmp_path / "config.yaml"
    config.write_text(yaml.safe_dump(BASE_CONFIG))
    (tmp_path / ".env").write_text("FOO=1\nITD_UNKNOWN=2\nITD_CONFIG_FILE=/does/not/exist\n")
    monkeypatch.setenv("ITD_CONFIG_FILE", str(config))

    settings = Settings()

    assert settings.s3_bucket == "invenio-testrig-dashboard"


def test_missing_explicit_config_file_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setenv("ITD_CONFIG_FILE", str(tmp_path / "nope.yaml"))

    with pytest.raises(ConfigError, match="config file not found"):
        Settings()


def test_secrets_are_masked(tmp_path, monkeypatch):
    settings = load(tmp_path, monkeypatch)
    text = f"{settings} {settings!r}"

    for secret in ("dbpass", "ghp_verysecret", "AKIAVERYSECRET", "supersecretkey"):
        assert secret not in text
    assert "**********" in text


def test_unknown_target_key_is_rejected(tmp_path, monkeypatch):
    config = with_targets({"branch": "master", "schedule": "0 1 * * *", "enabeld": False})

    with pytest.raises(ValidationError, match="enabeld"):
        load(tmp_path, monkeypatch, config)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("targets: { master: {branch: x", "invalid YAML"),
        ("- just\n- a list\n", "must contain a mapping"),
        ("hello\n", "must contain a mapping"),
    ],
)
def test_malformed_yaml_is_a_config_error(tmp_path, monkeypatch, content, message):
    path = tmp_path / "config.yaml"
    path.write_text(content)
    monkeypatch.setenv("ITD_CONFIG_FILE", str(path))

    with pytest.raises(ConfigError, match=message):
        Settings()


def test_empty_yaml_file_is_allowed(tmp_path, monkeypatch):
    path = tmp_path / "config.yaml"
    path.write_text("")
    monkeypatch.setenv("ITD_CONFIG_FILE", str(path))

    with pytest.raises(ValidationError, match="s3_bucket"):
        Settings()


@pytest.mark.parametrize("schedule", ["0 1 * * * *", "* * * *"])
def test_cron_schedule_must_have_five_fields(tmp_path, monkeypatch, schedule):
    config = with_targets({"branch": "master", "schedule": schedule})

    with pytest.raises(ValidationError, match="5-field"):
        load(tmp_path, monkeypatch, config)


def test_cron_macro_is_accepted(tmp_path, monkeypatch):
    config = with_targets({"branch": "master", "schedule": "@daily"})

    assert load(tmp_path, monkeypatch, config).configured_targets[0].schedule == "@daily"


def test_testrig_config_must_not_contain_secrets(tmp_path, monkeypatch):
    config = BASE_CONFIG | {
        "testrig_config": {
            "github": [{"org": "x", "auth": {"Api_Token": "abc"}}],
            "seed_repository": {"git": "org/repo@master"},
        }
    }

    with pytest.raises(ValidationError, match="Api_Token"):
        load(tmp_path, monkeypatch, config)


def test_a_target_can_have_its_own_testrig_config(tmp_path, monkeypatch):
    own = {"github": [{"org": "oarepo"}], "seed_repository": {"install": ["./run.sh"]}}
    config = with_targets(
        {
            "code": "oarepo",
            "branch": "v14.0-development",
            "schedule": "@daily",
            "testrig_config": own,
        }
    )

    settings = load(tmp_path, monkeypatch, config)

    assert settings.target("oarepo").testrig_config == own
    assert settings.testrig_config is None


@pytest.mark.parametrize(
    ("own", "message"),
    [
        ({"seed_repository": {}}, "complete testrig config"),
        ({"github": [], "seed_repository": {}, "env": {"GH_TOKEN": "x"}}, "GH_TOKEN"),
    ],
)
def test_a_targets_testrig_config_is_checked_like_the_global_one(
    tmp_path, monkeypatch, own, message
):
    config = with_targets({"branch": "master", "schedule": "@daily", "testrig_config": own})

    with pytest.raises(ValidationError, match=message):
        load(tmp_path, monkeypatch, config)


def test_s3_public_endpoint_is_unset_by_default(tmp_path, monkeypatch):
    assert load(tmp_path, monkeypatch).s3_public_endpoint_url is None


def test_s3_public_endpoint_must_be_a_different_origin(tmp_path, monkeypatch):
    config = BASE_CONFIG | {
        "public_url": "https://dash.example",
        "s3_public_endpoint_url": "https://dash.example:443",
    }

    with pytest.raises(ValidationError, match="different origin"):
        load(tmp_path, monkeypatch, config)


def test_s3_public_endpoint_accepts_another_origin(tmp_path, monkeypatch):
    config = BASE_CONFIG | {
        "public_url": "https://dash.example",
        "s3_public_endpoint_url": "https://s3.example:9000",
    }

    assert load(tmp_path, monkeypatch, config).s3_public_endpoint_url == "https://s3.example:9000"


@pytest.mark.parametrize("value", ["ftp://s3.example", "not-a-url", "https://"])
def test_s3_public_endpoint_must_be_http(tmp_path, monkeypatch, value):
    with pytest.raises(ValidationError, match="http"):
        load(tmp_path, monkeypatch, BASE_CONFIG | {"s3_public_endpoint_url": value})


def test_s3_public_bucket_url_must_be_a_different_origin(tmp_path, monkeypatch):
    config = BASE_CONFIG | {"public_url": "https://dash.example"}
    url = "https://s3.example/tenant:bucket"

    settings = load(tmp_path, monkeypatch, config | {"s3_public_bucket_url": f"{url}/"})
    assert settings.s3_public_bucket_url == url

    with pytest.raises(ValidationError, match="s3_public_bucket_url must be a different origin"):
        load(tmp_path, monkeypatch, config | {"s3_public_bucket_url": "https://dash.example/s3"})


def test_presigning_endpoint_falls_back_to_s3_endpoint_url_for_the_check(tmp_path, monkeypatch):
    config = BASE_CONFIG | {
        "public_url": "https://dash.example",
        "s3_endpoint_url": "https://dash.example/s3",
    }

    with pytest.raises(ValidationError, match="s3_endpoint_url must be a different origin"):
        load(tmp_path, monkeypatch, config)


@pytest.mark.parametrize("branch", ["a\x00b", "a\x01b"])
def test_branch_rejects_control_characters(tmp_path, monkeypatch, branch):
    config = with_targets({"code": "x", "branch": branch, "schedule": "0 1 * * *"})

    with pytest.raises(ValidationError, match="branch"):
        load(tmp_path, monkeypatch, config)


def test_oauth_settings_must_be_set_together(tmp_path, monkeypatch):
    monkeypatch.setenv("ITD_GITHUB_OAUTH_CLIENT_ID", "id")

    with pytest.raises(ValidationError, match="set together"):
        load(tmp_path, monkeypatch)


def test_session_secret_must_be_at_least_32_characters(tmp_path, monkeypatch):
    monkeypatch.setenv("ITD_GITHUB_OAUTH_CLIENT_ID", "id")
    monkeypatch.setenv("ITD_GITHUB_OAUTH_CLIENT_SECRET", "secret")
    monkeypatch.setenv("ITD_SESSION_SECRET", "short")

    with pytest.raises(ValidationError, match="32 characters"):
        load(tmp_path, monkeypatch)


def test_complete_oauth_settings_load(tmp_path, monkeypatch):
    monkeypatch.setenv("ITD_GITHUB_OAUTH_CLIENT_ID", "id")
    monkeypatch.setenv("ITD_GITHUB_OAUTH_CLIENT_SECRET", "secret")
    monkeypatch.setenv("ITD_SESSION_SECRET", "x" * 32)

    settings = load(tmp_path, monkeypatch)

    assert settings.github_oauth_client_id is not None
    assert settings.session_secret is not None
