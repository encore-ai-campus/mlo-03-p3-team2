import subprocess
from unittest.mock import Mock, call

import pytest

from pipeline.script import run_search_cycle as cycle

CUTOFF = 1800
DEADLINE = CUTOFF + cycle.SLOT_SECONDS - cycle.CLEANUP_SECONDS
LATEST_START = DEADLINE - cycle.MIN_START_SECONDS


def finished(start: int, result: str = "success") -> dict[str, str]:
    return {
        "ExecMainStartTimestamp": f"@{start}",
        "ExecMainExitTimestamp": f"@{start + 30}",
        "ActiveState": "inactive" if result == "success" else "failed",
        "Result": result,
    }


def test_broadcast_must_finish_this_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    state = Mock(
        side_effect=[
            finished(CUTOFF - 60),
            finished(CUTOFF + 1),
            finished(CUTOFF + 1),
        ]
    )
    apps = Mock(side_effect=[["application_1_2"], []])
    monkeypatch.setattr(cycle, "broadcast_state", state)
    monkeypatch.setattr(cycle, "active_apps", apps)
    monkeypatch.setattr(cycle.time, "time", lambda: CUTOFF + 90)
    sleep = Mock()
    monkeypatch.setattr(cycle.time, "sleep", sleep)

    assert cycle.wait_for_broadcast(CUTOFF, DEADLINE)
    assert sleep.call_count == 2
    assert apps.call_args_list == [call(cycle.BROADCAST_TAG), call(cycle.BROADCAST_TAG)]


def test_same_slot_broadcast_failure_skips_search(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cycle, "broadcast_state", lambda: finished(CUTOFF, "exit-code"))
    monkeypatch.setattr(cycle.time, "time", lambda: CUTOFF + 60)
    stage = Mock()
    monkeypatch.setattr(cycle, "run_stage", stage)

    cycle.run_cycle(CUTOFF)

    stage.assert_not_called()


def test_late_start_skips_search(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cycle.time, "time", lambda: LATEST_START)
    status = Mock()
    monkeypatch.setattr(cycle, "broadcast_state", status)

    assert not cycle.wait_for_broadcast(CUTOFF, DEADLINE)
    status.assert_not_called()


def test_bronze_then_gold_share_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cycle, "wait_for_broadcast", lambda *_: True)
    stage = Mock()
    monkeypatch.setattr(cycle, "run_stage", stage)

    cycle.run_cycle(CUTOFF)

    assert stage.call_args_list == [
        call("bronze-search", CUTOFF, DEADLINE),
        call("gold-keywords", CUTOFF, DEADLINE),
    ]


def test_bronze_timeout_cleans_only_its_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cycle, "wait_for_broadcast", lambda *_: True)
    stage = Mock(side_effect=subprocess.TimeoutExpired("bronze-search", 1))
    cleanup = Mock()
    monkeypatch.setattr(cycle, "run_stage", stage)
    monkeypatch.setattr(cycle, "stop_slot_apps", cleanup)

    with pytest.raises(subprocess.TimeoutExpired):
        cycle.run_cycle(CUTOFF)

    stage.assert_called_once_with("bronze-search", CUTOFF, DEADLINE)
    cleanup.assert_called_once_with(f"enshora-search-keywords-{CUTOFF}")


def test_cleanup_kills_only_ids_returned_for_search_tag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tag = f"enshora-search-keywords-{CUTOFF}"
    apps = Mock(side_effect=[["application_1_3"], []])
    kill = Mock()
    monkeypatch.setattr(cycle, "active_apps", apps)
    monkeypatch.setattr(cycle.subprocess, "run", kill)
    monkeypatch.setattr(cycle.time, "sleep", Mock())

    cycle.stop_slot_apps(tag)

    assert apps.call_args_list == [call(tag), call(tag)]
    kill.assert_called_once_with(
        [cycle.YARN_BIN, "application", "-kill", "application_1_3"],
        check=False,
        timeout=15,
    )


def test_yarn_listing_must_match_reported_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = "Total number of applications (states: [RUNNING]):2\napplication_1_4   abc"
    monkeypatch.setattr(cycle.subprocess, "check_output", lambda *_, **__: output)

    with pytest.raises(RuntimeError, match="YARN"):
        cycle.active_apps(cycle.BROADCAST_TAG)
