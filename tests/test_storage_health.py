"""Regression tests for optional NVMe SMART metrics."""

import importlib.util
import json
import subprocess

from pathlib import Path
from unittest.mock import patch


PATH = (
    Path(__file__).resolve().parents[1]
    / "sf_rpi_status"
    / "storage_health.py"
)

spec = importlib.util.spec_from_file_location(
    "storage_health", PATH
)

storage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(storage)


SAMPLE = {
    "smart_status": {"passed": True},
    "serial_number": "not-for-export",
    "nvme_smart_health_information_log": {
        "temperature": 38,
        "percentage_used": 2,
        "available_spare": 100,
        "available_spare_threshold": 10,
        "critical_warning": 0,
        "power_on_hours": 1240,
        "power_cycles": 100,
        "unsafe_shutdowns": 3,
        "media_errors": 0,
        "num_err_log_entries": 0,
        "controller_busy_time": 120,
        "warning_temp_time": 0,
        "critical_comp_time": 0,
        "data_units_read": 100,
        "data_units_written": 200,
    },
}


def completed(code=0, payload=None):
    if payload is None:
        payload = SAMPLE

    return subprocess.CompletedProcess(
        args=["smartctl"],
        returncode=code,
        stdout=json.dumps(payload),
    )


def collect(process):
    with patch.object(
        storage.shutil,
        "which",
        return_value="/usr/sbin/smartctl",
    ), patch.object(
        storage,
        "discover_nvme_controllers",
        return_value=["nvme0"],
    ), patch.object(
        storage.subprocess,
        "run",
        return_value=process,
    ):
        return storage.get_nvme_health_metrics()


def test_complete_metrics():
    result = storage.parse_nvme_health(SAMPLE)

    assert len(result) == 16
    assert result["smart_health_passed"] == 1
    assert result["temperature_celsius"] == 38
    assert result["percentage_used"] == 2


def test_byte_conversion():
    result = storage.parse_nvme_health(SAMPLE)

    assert result["data_read_bytes"] == 51200000
    assert result["data_written_bytes"] == 102400000


def test_zero_values_preserved():
    result = storage.parse_nvme_health(SAMPLE)

    assert result["media_errors"] == 0
    assert result["critical_warning"] == 0


def test_failed_health_preserved():
    payload = dict(
        SAMPLE,
        smart_status={"passed": False},
    )

    result = storage.parse_nvme_health(payload)

    assert result["smart_health_passed"] == 0


def test_sensitive_fields_not_exported():
    result = storage.parse_nvme_health(SAMPLE)

    assert "serial_number" not in result


def test_empty_payload():
    assert storage.parse_nvme_health({}) == {}


def test_invalid_payload():
    assert storage.parse_nvme_health([]) == {}


def test_missing_health_log():
    assert storage.parse_nvme_health({
        "smart_status": {"passed": True}
    }) == {}


def test_partial_support():
    result = storage.parse_nvme_health({
        "nvme_smart_health_information_log": {
            "temperature": 40,
        }
    })

    assert result == {
        "temperature_celsius": 40
    }


def test_invalid_metric_types():
    result = storage.parse_nvme_health({
        "nvme_smart_health_information_log": {
            "temperature": "40",
            "media_errors": -1,
            "percentage_used": True,
        }
    })

    assert result == {}


def test_invalid_percentages():
    result = storage.parse_nvme_health({
        "nvme_smart_health_information_log": {
            "available_spare": 101,
            "percentage_used": 256,
            "available_spare_threshold": -1,
        }
    })

    assert result == {}


def test_wear_above_100_percent():
    result = storage.parse_nvme_health({
        "nvme_smart_health_information_log": {
            "percentage_used": 105,
        }
    })

    assert result["percentage_used"] == 105


def test_missing_smartctl():
    with patch.object(
        storage.shutil,
        "which",
        return_value=None,
    ):
        assert storage.get_nvme_health_metrics() == {}


def test_controller_discovery(tmp_path):
    for name in (
        "nvme0",
        "nvme1",
        "nvme10",
        "nvme0n1",
        "nvme0n1p1",
        "other",
    ):
        (tmp_path / name).mkdir()

    assert storage.discover_nvme_controllers(
        tmp_path
    ) == ["nvme0", "nvme1", "nvme10"]


def test_missing_sysfs(tmp_path):
    assert storage.discover_nvme_controllers(
        tmp_path / "missing"
    ) == []


def test_controller_prefix():
    result = collect(completed())

    assert len(result) == 16
    assert result["nvme0_temperature_celsius"] == 38


def test_permission_failure():
    assert collect(completed(code=2)) == {}


def test_invocation_failure():
    assert collect(completed(code=1)) == {}


def test_process_terminated():
    assert collect(completed(code=-9)) == {}


def test_health_warning_exit_code():
    result = collect(completed(
        code=8,
        payload=dict(
            SAMPLE,
            smart_status={"passed": False},
        ),
    ))

    assert result["nvme0_smart_health_passed"] == 0


def test_invalid_json():
    process = subprocess.CompletedProcess(
        args=["smartctl"],
        returncode=0,
        stdout="invalid json",
    )

    assert collect(process) == {}


def test_multiple_controllers():
    with patch.object(
        storage.shutil,
        "which",
        return_value="/usr/sbin/smartctl",
    ), patch.object(
        storage,
        "discover_nvme_controllers",
        return_value=["nvme0", "nvme1"],
    ), patch.object(
        storage.subprocess,
        "run",
        side_effect=[
            completed(),
            completed(),
        ],
    ):
        result = storage.get_nvme_health_metrics()

    assert len(result) == 32
    assert "nvme0_media_errors" in result
    assert "nvme1_media_errors" in result


def test_timeout_isolated():
    with patch.object(
        storage.shutil,
        "which",
        return_value="/usr/sbin/smartctl",
    ), patch.object(
        storage,
        "discover_nvme_controllers",
        return_value=["nvme0", "nvme1"],
    ), patch.object(
        storage.subprocess,
        "run",
        side_effect=[
            subprocess.TimeoutExpired("smartctl", 5),
            completed(),
        ],
    ):
        result = storage.get_nvme_health_metrics()

    assert len(result) == 16
    assert "nvme0_media_errors" not in result
    assert "nvme1_media_errors" in result


def test_read_only_command():
    with patch.object(
        storage.shutil,
        "which",
        return_value="/usr/sbin/smartctl",
    ), patch.object(
        storage,
        "discover_nvme_controllers",
        return_value=["nvme0"],
    ), patch.object(
        storage.subprocess,
        "run",
        return_value=completed(),
    ) as run:
        storage.get_nvme_health_metrics()

    assert run.call_args[0][0] == [
        "/usr/sbin/smartctl",
        "-H",
        "-A",
        "-j",
        "/dev/nvme0",
    ]

    assert run.call_args[1]["timeout"] == 5
    assert run.call_args[1]["check"] is False


def test_unsigned_128bit_counters_preserved():
    maximum = 2**128 - 1

    result = storage.parse_nvme_health({
        "nvme_smart_health_information_log": {
            "data_units_read": maximum,
            "data_units_written": maximum,
            "media_errors": maximum,
            "power_on_hours": maximum,
        }
    })

    assert result["data_read_bytes"] == maximum * 512000
    assert result["data_written_bytes"] == maximum * 512000
    assert result["media_errors"] == maximum
    assert result["power_on_hours"] == maximum


def test_signed_64bit_boundary_preserved():
    maximum = 2**63 - 1

    for value in (maximum - 1, maximum, maximum + 1):
        result = storage.parse_nvme_health({
            "nvme_smart_health_information_log": {
                "media_errors": value,
            }
        })

        assert result["media_errors"] == value


def test_javascript_integer_boundary_preserved():
    maximum = 2**53 - 1

    for value in (maximum, maximum + 1, maximum + 2):
        result = storage.parse_nvme_health({
            "nvme_smart_health_information_log": {
                "media_errors": value,
            }
        })

        assert result["media_errors"] == value


def test_large_integer_json_roundtrip():
    maximum = 2**128 - 1

    result = storage.parse_nvme_health({
        "nvme_smart_health_information_log": {
            "data_units_written": maximum,
        }
    })

    decoded = json.loads(json.dumps(result))

    assert decoded == result


def test_partial_command_failure_preserves_metrics():
    result = collect(completed(code=4))

    assert len(result) == 16
    assert result["nvme0_media_errors"] == 0


def test_combined_warning_and_command_failure():
    result = collect(completed(
        code=12,
        payload=dict(
            SAMPLE,
            smart_status={"passed": False},
        ),
    ))

    assert result["nvme0_smart_health_passed"] == 0


def test_combined_device_failure_discards_payload():
    assert collect(completed(code=10)) == {}


def test_missing_device_isolated():
    with patch.object(
        storage.shutil,
        "which",
        return_value="/usr/sbin/smartctl",
    ), patch.object(
        storage,
        "discover_nvme_controllers",
        return_value=["nvme0", "nvme1"],
    ), patch.object(
        storage.subprocess,
        "run",
        side_effect=[
            FileNotFoundError("/dev/nvme0"),
            completed(),
        ],
    ):
        result = storage.get_nvme_health_metrics()

    assert len(result) == 16
    assert "nvme0_media_errors" not in result
    assert "nvme1_media_errors" in result


def test_permission_exception_isolated():
    with patch.object(
        storage.shutil,
        "which",
        return_value="/usr/sbin/smartctl",
    ), patch.object(
        storage,
        "discover_nvme_controllers",
        return_value=["nvme0", "nvme1"],
    ), patch.object(
        storage.subprocess,
        "run",
        side_effect=[
            PermissionError("/dev/nvme0"),
            completed(),
        ],
    ):
        result = storage.get_nvme_health_metrics()

    assert len(result) == 16
    assert "nvme1_media_errors" in result


def test_optional_temperature_sensor_array_ignored():
    payload = {
        "nvme_smart_health_information_log": {
            "temperature": 42,
            "temperature_sensors": [42, 44],
        }
    }

    assert storage.parse_nvme_health(payload) == {
        "temperature_celsius": 42
    }
