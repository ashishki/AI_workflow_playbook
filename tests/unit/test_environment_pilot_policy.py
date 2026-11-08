from pathlib import Path
from unittest.mock import patch
import importlib.util

import pytest
_spec = importlib.util.spec_from_file_location("repository_environment_policy", Path(__file__).resolve().parents[2] / "conftest.py")
policy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(policy)


class Item:
    def __init__(self, filename, name):
        self.fspath = Path(filename)
        self.name = self.originalname = name
        self.markers = []

    def add_marker(self, marker):
        self.markers.append(marker)


class Config:
    def __init__(self, strict=False, track='all'):
        self.strict = strict
        self.track = track
        self.deselected = []
        self.hook = self

    def pytest_deselected(self, items):
        self.deselected.extend(items)

    def getoption(self, name):
        return {'strict_environment_pilots': self.strict, 'test_track': self.track}[name]


def apply_policy(config, items):
    policy.select_track(config, items)
    policy.check_prerequisites(config, items)


def test_unavailable_host_does_not_skip_portable_contracts_in_same_module():
    live = Item("test_test_first_pilot_toolchain.py", "test_frozen_toolchain_matches_current_pilot_environment")
    portable = Item("test_test_first_pilot_toolchain.py", "test_toolchain_lock_pins_import_closure_and_absolute_executables")
    with patch.object(policy, "_missing_prerequisites", return_value=["historical host"]):
        apply_policy(Config(), [live, portable])
    assert {m.name for m in live.markers} == {"environment_pilot", "historical_environment", "skip"}
    assert portable.markers == []


def test_matching_prerequisites_leave_real_probe_assertions_active():
    item = Item("test_test_first_pilot_permissions.py", "test_frozen_permission_profile_denies_sibling_auth_and_network_access")
    with patch.object(policy, "_missing_prerequisites", return_value=[]):
        apply_policy(Config(), [item])
    assert [m.name for m in item.markers] == ["environment_pilot", "historical_environment"]


def test_strict_mode_refuses_prerequisite_skips():
    item = Item("test_test_first_pilot_permissions.py", "test_frozen_permission_profile_denies_sibling_auth_and_network_access")
    with patch.object(policy, "_missing_prerequisites", return_value=["pinned CLI"]):
        with pytest.raises(pytest.UsageError, match="lacks prerequisites"):
            apply_policy(Config(strict=True), [item])
    assert all(m.name != "skip" for m in item.markers)


def test_cli_identity_failure_is_not_converted_to_unavailable_skip():
    with patch.object(policy.shutil, "which", return_value="/unit/codex"), \
         patch.object(policy.subprocess, "run", return_value=type("R", (), {"returncode": 1})()):
        with pytest.raises(pytest.UsageError, match="identity check failed"):
            policy._missing_prerequisites(("pinned_codex",))


def test_current_track_excludes_only_frozen_host_without_probing_account():
    historical = Item('test_test_first_pilot_permissions.py', 'test_frozen_permission_profile_denies_sibling_auth_and_network_access')
    portable = Item('test_test_first_pilot_permissions.py', 'test_sandbox_contract')
    namespace = Item('test_test_first_pilot_toolchain.py', 'test_runner_pid_namespace_stops_detached_descendants')
    items = [historical, portable, namespace]
    config = Config(track='current')
    with patch.object(policy, '_missing_prerequisites', return_value=[]) as probe:
        apply_policy(config, items)
    assert items == [portable, namespace]
    assert config.deselected == [historical]
    probe.assert_called_once_with(('posix', 'bwrap'))


def test_historical_selection_keeps_assertions_and_strict_prerequisites():
    historical = Item('test_test_first_pilot_toolchain.py', 'test_frozen_toolchain_matches_current_pilot_environment')
    portable = Item('test_test_first_pilot_toolchain.py', 'test_toolchain_verifier_fails_closed_on_drift')
    config = Config(strict=True, track='historical')
    items = [historical, portable]
    with patch.object(policy, '_missing_prerequisites', return_value=[]):
        apply_policy(config, items)
    assert items == [historical]
    assert all(marker.name != 'skip' for marker in historical.markers)
