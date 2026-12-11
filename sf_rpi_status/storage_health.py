"""Optional read-only NVMe SMART health metrics."""

import json
import re
import shutil
import subprocess
from pathlib import Path


NVME_FIELDS = {
    "temperature": "temperature_celsius",
    "percentage_used": "percentage_used",
    "available_spare": "available_spare_percent",
    "available_spare_threshold":
        "available_spare_threshold_percent",
    "critical_warning": "critical_warning",
    "power_on_hours": "power_on_hours",
    "power_cycles": "power_cycles",
    "unsafe_shutdowns": "unsafe_shutdowns",
    "media_errors": "media_errors",
    "num_err_log_entries": "error_log_entries",
    "controller_busy_time": "controller_busy_minutes",
    "warning_temp_time": "warning_temperature_minutes",
    "critical_comp_time": "critical_temperature_minutes",
}

DATA_UNIT_BYTES = 512000


def parse_nvme_health(payload):
    """Extract supported scalar NVMe SMART metrics."""
    if not isinstance(payload, dict):
        return {}

    health = payload.get(
        "nvme_smart_health_information_log"
    )

    if not isinstance(health, dict) or not health:
        return {}

    result = {}

    status = payload.get("smart_status", {})

    if isinstance(status, dict):
        passed = status.get("passed")

        if isinstance(passed, bool):
            result["smart_health_passed"] = int(passed)

    for source, target in NVME_FIELDS.items():
        value = health.get(source)

        if type(value) is not int:
            continue

        if source != "temperature" and value < 0:
            continue

        if source in (
            "available_spare",
            "available_spare_threshold",
        ) and value > 100:
            continue

        if source in (
            "percentage_used",
            "critical_warning",
        ) and value > 255:
            continue

        result[target] = value

    for source, target in (
        ("data_units_read", "data_read_bytes"),
        ("data_units_written", "data_written_bytes"),
    ):
        value = health.get(source)

        if type(value) is int and value >= 0:
            result[target] = value * DATA_UNIT_BYTES

    return result


def discover_nvme_controllers(
    directory="/sys/class/nvme"
):
    """Discover controller devices without duplicates."""
    try:
        controllers = [
            entry.name
            for entry in Path(directory).iterdir()
            if re.fullmatch(r"nvme[0-9]+", entry.name)
        ]
    except OSError:
        return []

    return sorted(
        controllers,
        key=lambda name: int(name[4:]),
    )


def get_nvme_health_metrics(
    directory="/sys/class/nvme"
):
    """Return optional scalar SMART metrics per controller.

    Missing tools, permissions and unsupported devices
    are handled by omitting unavailable metrics.
    """
    smartctl = shutil.which("smartctl")

    if smartctl is None:
        return {}

    result = {}

    for name in discover_nvme_controllers(directory):
        device = "/dev/" + name

        try:
            process = subprocess.run(
                [
                    smartctl,
                    "-H",
                    "-A",
                    "-j",
                    device,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                universal_newlines=True,
                timeout=5,
                check=False,
            )

            # Bits 0 and 1 indicate invocation or
            # device-access failures. Negative values
            # indicate termination by a signal.
            if (
                process.returncode < 0
                or process.returncode & 0x03
            ):
                continue

            # Health warning bits must not discard
            # otherwise valid SMART data.
            payload = json.loads(process.stdout)
            metrics = parse_nvme_health(payload)

        except (
            OSError,
            subprocess.SubprocessError,
            ValueError,
            UnicodeError,
        ):
            continue

        for key, value in metrics.items():
            result[name + "_" + key] = value

    return result
