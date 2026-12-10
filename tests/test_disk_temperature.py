"""Regression tests for disk temperature collection."""

import subprocess

import pytest

from unittest.mock import patch

from sf_rpi_status import status


NVME = (
    b"Temperature:                        42 Celsius\n"
    b"Temperature Sensor 1:               42 Celsius\n"
    b"Temperature Sensor 2:               41 Celsius\n"
)

ATA = (
    b"194 Temperature_Celsius "
    b"0x0022 100 100 000 Old_age Always - 35\n"
)


def temperature(output):
    with patch.object(
        status.subprocess,
        "check_output",
        return_value=output,
    ):
        return status.get_disk_temperature(
            "/dev/nvme0n1"
        )


def test_native_nvme_temperature():
    assert temperature(NVME) == "42"


def test_existing_ata_temperature():
    assert temperature(ATA) == "35"


def test_nvme_composite_temperature_preferred():
    output = (
        b"Temperature Sensor 1: 50 Celsius\n"
        b"Temperature: 42 Celsius\n"
        b"Temperature Sensor 2: 51 Celsius\n"
    )

    assert temperature(output) == "42"


def test_sensor_only_not_composite():
    assert temperature(
        b"Temperature Sensor 1: 40 Celsius\n"
    ) is None


def test_missing_temperature():
    assert temperature(b"No temperature available") is None


def test_negative_temperature():
    assert temperature(
        b"Temperature: -5 Celsius\n"
    ) == "-5"


def test_zero_temperature():
    assert temperature(
        b"Temperature: 0 Celsius\n"
    ) == "0"


def test_malformed_ata_row():
    assert temperature(
        b"194 Temperature_Celsius"
    ) is None


def test_malformed_nvme_temperature():
    assert temperature(
        b"Temperature: unavailable Celsius\n"
    ) is None


@pytest.mark.parametrize("code", [4, 8, 12, 64])
def test_nonfatal_exit_preserves_temperature(code):
    with patch.object(
        status.subprocess,
        "check_output",
        side_effect=subprocess.CalledProcessError(
            code,
            ["smartctl"],
            output=NVME,
        ),
    ):
        assert status.get_disk_temperature(
            "/dev/nvme0n1"
        ) == "42"


@pytest.mark.parametrize("code", [1, 2, 3, 10, -9])
def test_fatal_exit_discards_temperature(code):
    with patch.object(
        status.subprocess,
        "check_output",
        side_effect=subprocess.CalledProcessError(
            code,
            ["smartctl"],
            output=NVME,
        ),
    ):
        assert status.get_disk_temperature(
            "/dev/nvme0n1"
        ) is None


@pytest.mark.parametrize("error", [
    FileNotFoundError("smartctl"),
    PermissionError("smartctl"),
    subprocess.TimeoutExpired("smartctl", 5),
])
def test_external_command_failure(error):
    with patch.object(
        status.subprocess,
        "check_output",
        side_effect=error,
    ):
        assert status.get_disk_temperature(
            "/dev/nvme0n1"
        ) is None


def test_invalid_utf8():
    assert temperature(b"\xff\xfe") is None


def test_nonfatal_exit_without_output():
    with patch.object(
        status.subprocess,
        "check_output",
        side_effect=subprocess.CalledProcessError(
            4,
            ["smartctl"],
        ),
    ):
        assert status.get_disk_temperature(
            "/dev/nvme0n1"
        ) is None


def test_read_only_command_and_timeout():
    with patch.object(
        status.subprocess,
        "check_output",
        return_value=NVME,
    ) as command:
        status.get_disk_temperature("/dev/nvme0n1")

    assert command.call_args[0][0] == [
        "smartctl",
        "-a",
        "/dev/nvme0n1",
    ]

    assert command.call_args[1]["timeout"] == 5
