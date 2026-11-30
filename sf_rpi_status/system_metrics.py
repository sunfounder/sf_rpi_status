"""Optional read-only system metrics."""

import os
import time

import psutil


def get_extended_system_metrics():
    """Return additional scalar system metrics.

    Memory and swap sizes are expressed in bytes.
    Load averages are runnable workload averages,
    not percentages.
    Uptime is expressed in seconds.
    """
    result = {}

    try:
        memory = psutil.virtual_memory()

        for field in ("free", "cached", "buffers"):
            value = getattr(memory, field, None)
            if value is not None:
                result["memory_" + field] = int(value)
    except (OSError, psutil.Error):
        pass

    try:
        swap = psutil.swap_memory()

        for field in ("total", "used", "free", "sin", "sout"):
            result["swap_" + field] = int(
                getattr(swap, field)
            )

        result["swap_percent"] = float(swap.percent)
    except (OSError, psutil.Error):
        pass

    try:
        load = os.getloadavg()

        result["load_1m"] = float(load[0])
        result["load_5m"] = float(load[1])
        result["load_15m"] = float(load[2])
    except (AttributeError, OSError):
        pass

    try:
        result["uptime_seconds"] = max(
            0, int(time.time() - psutil.boot_time())
        )
    except (OSError, psutil.Error):
        pass

    try:
        result["process_count"] = len(psutil.pids())
    except (OSError, psutil.Error):
        pass

    return result
