"""Regression tests for Linux and Raspberry Pi health."""

import importlib.util
import subprocess
from pathlib import Path
from unittest.mock import patch

PATH = (
    Path(__file__).resolve().parents[1]
    / "sf_rpi_status"
    / "health_metrics.py"
)

SPEC = importlib.util.spec_from_file_location(
    "health_metrics", PATH
)

metrics = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(metrics)


SAMPLE = (
    "some avg10=0.01 avg60=0.02 avg300=0.03 total=42\n"
    "full avg10=0.04 avg60=0.05 avg300=0.06 total=12\n"
)


def test_memory_pressure():
    result = metrics.parse_pressure(SAMPLE, "memory")

    assert len(result) == 6
    assert result["psi_memory_some_avg10"] == 0.01
    assert result["psi_memory_full_avg300"] == 0.06


def test_cpu_full_is_ignored():
    result = metrics.parse_pressure(SAMPLE, "cpu")
    assert len(result) == 3


def test_invalid_pressure_values():
    result = metrics.parse_pressure(
        "some avg10=nan avg60=-1 avg300=101",
        "memory",
    )
    assert result == {}


def test_missing_pressure_files(tmp_path):
    assert metrics.get_pressure_metrics(tmp_path) == {}


def test_partial_pressure_support(tmp_path):
    (tmp_path / "memory").write_text(SAMPLE)

    result = metrics.get_pressure_metrics(tmp_path)
    assert len(result) == 6


def test_healthy_raspberry_pi():
    result = metrics.parse_throttling("throttled=0x0")

    assert len(result) == 9
    assert all(value == 0 for value in result.values())


def test_current_and_historical_flags():
    result = metrics.parse_throttling(
        "throttled=0x50005"
    )

    assert result["rpi_undervoltage"] == 1
    assert result["rpi_throttled"] == 1
    assert result["rpi_undervoltage_occurred"] == 1
    assert result["rpi_throttling_occurred"] == 1
    assert result["rpi_frequency_capped"] == 0


def test_invalid_throttling_output():
    assert metrics.parse_throttling("invalid") == {}


def test_missing_vcgencmd():
    with patch.object(
        metrics.subprocess, "check_output",
        side_effect=FileNotFoundError
    ):
        assert metrics.get_throttling_metrics() == {}


def test_vcgencmd_timeout():
    with patch.object(
        metrics.subprocess, "check_output",
        side_effect=subprocess.TimeoutExpired(
            "vcgencmd", 2
        )
    ):
        assert metrics.get_throttling_metrics() == {}
