"""Tests for optional extended system metrics."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

PATH = (
    Path(__file__).resolve().parents[1]
    / "sf_rpi_status"
    / "system_metrics.py"
)

SPEC = importlib.util.spec_from_file_location(
    "system_metrics", PATH
)

metrics = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(metrics)


def test_extended_metrics():
    memory = SimpleNamespace(
        free=100,
        cached=200,
        buffers=300,
    )

    swap = SimpleNamespace(
        total=1000,
        used=250,
        free=750,
        percent=25.0,
        sin=50,
        sout=60,
    )

    with patch.object(
        metrics.psutil, "virtual_memory",
        return_value=memory
    ), patch.object(
        metrics.psutil, "swap_memory",
        return_value=swap
    ), patch.object(
        metrics.os, "getloadavg",
        return_value=(0.1, 0.2, 0.3)
    ), patch.object(
        metrics.psutil, "boot_time",
        return_value=100
    ), patch.object(
        metrics.time, "time",
        return_value=200
    ), patch.object(
        metrics.psutil, "pids",
        return_value=[1, 2, 3]
    ):
        result = metrics.get_extended_system_metrics()

    assert len(result) == 14
    assert result["memory_cached"] == 200
    assert result["swap_percent"] == 25.0
    assert result["swap_sin"] == 50
    assert result["load_15m"] == 0.3
    assert result["uptime_seconds"] == 100
    assert result["process_count"] == 3


def test_memory_failure_is_isolated():
    with patch.object(
        metrics.psutil, "virtual_memory",
        side_effect=OSError
    ):
        result = metrics.get_extended_system_metrics()

    assert "memory_free" not in result
    assert "process_count" in result


def test_optional_memory_fields():
    with patch.object(
        metrics.psutil, "virtual_memory",
        return_value=SimpleNamespace(free=0)
    ):
        result = metrics.get_extended_system_metrics()

    assert result["memory_free"] == 0
    assert "memory_cached" not in result


def test_zero_swap_is_valid():
    swap = SimpleNamespace(
        total=0, used=0, free=0,
        percent=0.0, sin=0, sout=0
    )

    with patch.object(
        metrics.psutil, "swap_memory",
        return_value=swap
    ):
        result = metrics.get_extended_system_metrics()

    assert result["swap_total"] == 0
    assert result["swap_percent"] == 0.0
