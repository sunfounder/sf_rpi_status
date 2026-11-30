"""Optional Linux pressure and Raspberry Pi health metrics."""

import math
import re
import subprocess
from pathlib import Path


THROTTLING_FLAGS = {
    "undervoltage": 0,
    "frequency_capped": 1,
    "throttled": 2,
    "soft_temperature_limit": 3,
    "undervoltage_occurred": 16,
    "frequency_capped_occurred": 17,
    "throttling_occurred": 18,
    "soft_temperature_limit_occurred": 19,
}


def parse_pressure(text, resource):
    """Parse Linux PSI averages as percentages."""
    result = {}

    if resource not in ("cpu", "memory", "io"):
        return result

    for line in text.splitlines():
        parts = line.split()

        if not parts:
            continue

        scope = parts[0]

        if scope not in ("some", "full"):
            continue

        # System-wide CPU full pressure is undefined.
        if resource == "cpu" and scope == "full":
            continue

        for item in parts[1:]:
            name, separator, raw = item.partition("=")

            if not separator or name not in (
                "avg10", "avg60", "avg300"
            ):
                continue

            try:
                value = float(raw)
            except ValueError:
                continue

            if math.isfinite(value) and 0 <= value <= 100:
                key = "psi_{}_{}_{}".format(
                    resource, scope, name
                )
                result[key] = value

    return result


def get_pressure_metrics(
    directory="/proc/pressure"
):
    """Read available Linux PSI resources."""
    result = {}

    for resource in ("cpu", "memory", "io"):
        try:
            text = (
                Path(directory) / resource
            ).read_text()
        except (OSError, UnicodeError):
            continue

        result.update(
            parse_pressure(text, resource)
        )

    return result


def parse_throttling(text):
    """Decode vcgencmd get_throttled output."""
    match = re.fullmatch(
        r"throttled=0x([0-9a-fA-F]{1,8})",
        text.strip(),
    )

    if match is None:
        return {}

    value = int(match.group(1), 16)

    result = {"throttling_flags": value}

    for name, bit in THROTTLING_FLAGS.items():
        result["rpi_" + name] = int(
            bool(value & (1 << bit))
        )

    return result


def get_throttling_metrics():
    """Read Raspberry Pi firmware health flags."""
    try:
        output = subprocess.check_output(
            ["vcgencmd", "get_throttled"],
            stderr=subprocess.DEVNULL,
            timeout=2,
            universal_newlines=True,
        )
    except (
        OSError,
        subprocess.SubprocessError,
        UnicodeError,
    ):
        return {}

    return parse_throttling(output)
