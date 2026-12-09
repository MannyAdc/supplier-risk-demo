"""On AWS, PERIOD_START must be set, or a restart would start a new spending period
(security review 1, finding 4). boot.sh sets it to the instance boot time (T013). On the laptop,
the period still starts with the process.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk import api, config, spend  # noqa: E402

CODE = "a-22-character-code-xy"   # a test dummy  pragma: allowlist secret
PAST = "2026-11-01T09:00:00+00:00"   # well in the past: a future start is refused


@pytest.mark.parametrize("value", [None, "", "   "])
def test_deployed_without_period_start_is_refused(monkeypatch, value):
    monkeypatch.delenv("PERIOD_START", raising=False)
    if value is not None:
        monkeypatch.setenv("PERIOD_START", value)
    with pytest.raises(ValueError, match="PERIOD_START"):
        spend.require_period_start(deployed=True)


def test_deployed_with_period_start_is_accepted(monkeypatch):
    monkeypatch.setenv("PERIOD_START", PAST)
    spend.require_period_start(deployed=True)


def test_the_laptop_needs_no_period_start(monkeypatch):
    monkeypatch.delenv("PERIOD_START", raising=False)
    spend.require_period_start(deployed=False)


@pytest.mark.parametrize("bad", ["yesterday", "2026-11-26", "2999-01-01T00:00:00+00:00"])
def test_a_bad_or_future_value_is_refused_at_once_on_aws(monkeypatch, bad):
    # PR #54 review: check the value too, not only that it is set.
    monkeypatch.setenv("PERIOD_START", bad)
    with pytest.raises(ValueError, match="PERIOD_START"):
        spend.require_period_start(deployed=True)


@pytest.mark.parametrize("blank", ["", "   "])
def test_a_blank_value_means_not_set_on_the_laptop(monkeypatch, blank):
    # The same rule in both functions (PR #54 review): blank is missing, not invalid.
    monkeypatch.setenv("PERIOD_START", blank)
    assert spend._period_start_setting() == spend._PROCESS_START


def test_the_format_boot_sh_will_write_is_accepted(monkeypatch):
    # T013 writes `date -u +%Y-%m-%dT%H:%M:%S+00:00`.
    from datetime import datetime, timezone
    monkeypatch.setenv("PERIOD_START", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00"))
    spend.require_period_start(deployed=True)


def settings(monkeypatch, period_start):
    monkeypatch.setattr(config, "load_env", lambda: None)   # never read the local .env in these tests
    monkeypatch.setenv("DEPLOYED", "true")
    monkeypatch.setenv("ACCESS_CODE", CODE)
    monkeypatch.setenv("ACCESS_CODE_REQUIRED", "true")
    monkeypatch.delenv("GIT_COMMIT", raising=False)
    monkeypatch.delenv("PERIOD_START", raising=False)
    if period_start:
        monkeypatch.setenv("PERIOD_START", period_start)


class Reached(Exception):
    pass


def test_the_real_app_stops_before_any_aws_setup_without_period_start(monkeypatch):
    settings(monkeypatch, None)
    monkeypatch.setattr(api, "_real_deps", lambda: (_ for _ in ()).throw(Reached()))
    with pytest.raises(ValueError, match="PERIOD_START"):
        api.build_app()


@pytest.mark.parametrize("bad", ["yesterday", "2999-01-01T00:00:00+00:00"])
def test_the_real_app_stops_before_any_aws_setup_on_a_bad_value(monkeypatch, bad):
    settings(monkeypatch, bad)
    monkeypatch.setattr(api, "_real_deps", lambda: (_ for _ in ()).throw(Reached()))
    with pytest.raises(ValueError, match="PERIOD_START"):
        api.build_app()


def test_the_real_app_goes_on_with_period_start(monkeypatch):
    settings(monkeypatch, PAST)
    monkeypatch.setattr(api, "_real_deps", lambda: (_ for _ in ()).throw(Reached()))
    with pytest.raises(Reached):
        api.build_app()
