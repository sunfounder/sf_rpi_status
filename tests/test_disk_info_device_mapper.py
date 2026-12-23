"""Regression tests for disk usage on device-mapper (LUKS/LVM) setups.

A filesystem mounted through device-mapper shows up in lsblk with the
mapper name (``root``) as NAME while its KNAME is ``dm-0``.  The usage
code used to match partitions by NAME prefix, so for a LUKS root only the
remaining partition of the disk (``/boot/firmware``) was counted.
"""

import json
from unittest.mock import patch

from sf_rpi_status import status


def _node(name, kname, mountpoint=None, fssize=None, fsused=None, children=None):
    d = {
        "name": name,
        "kname": kname,
        "mountpoint": mountpoint,
        "fssize": fssize,
        "fsused": fsused,
    }
    if children:
        d["children"] = children
    return d


BOOT = 264241152
BOOT_USED = 76677120
ROOT = 15728640000
ROOT_USED = 5242880000
SRV = 1000000000000
SRV_USED = 200000000000

# The tree the reporter saw on a LUKS-encrypted Debian 13 Pi:
#   mmcblk0
#   |- mmcblk0p1  vfat        /boot/firmware
#   `- mmcblk0p2  crypto_LUKS
#      `- root (dm-0) ext4    /
LSBLK_LUKS = {
    "blockdevices": [
        _node(
            "mmcblk0",
            "mmcblk0",
            children=[
                _node("mmcblk0p1", "mmcblk0p1", "/boot/firmware", BOOT, BOOT_USED),
                _node(
                    "mmcblk0p2",
                    "mmcblk0p2",
                    children=[_node("root", "dm-0", "/", ROOT, ROOT_USED)],
                ),
            ],
        ),
        _node(
            "nvme0n1",
            "nvme0n1",
            children=[_node("nvme0n1p1", "nvme0n1p1", "/srv", SRV, SRV_USED)],
        ),
    ]
}


def _info(disks, mounted=True, tree=None):
    tree = LSBLK_LUKS if tree is None else tree
    with patch.object(
        status.subprocess, "check_output", return_value=json.dumps(tree).encode()
    ), patch.object(status, "is_disk_mounted", return_value=mounted), patch.object(
        status, "get_disk_type", return_value="sd"
    ):
        return status.get_disks_info(disks=disks)


def test_disk_with_luks_root_counts_the_mapper_child():
    info = _info(["/dev/mmcblk0"])["/dev/mmcblk0"]
    assert info.total == BOOT + ROOT
    assert info.used == BOOT_USED + ROOT_USED
    assert info.free == (BOOT + ROOT) - (BOOT_USED + ROOT_USED)
    assert info.percent == round((BOOT_USED + ROOT_USED) / (BOOT + ROOT) * 100, 2)


def test_dm_device_reports_its_usage():
    info = _info(["/dev/dm-0"])["/dev/dm-0"]
    assert info.total == ROOT
    assert info.used == ROOT_USED
    assert info.percent == round(ROOT_USED / ROOT * 100, 2)


def test_plain_disk_unchanged():
    info = _info(["/dev/nvme0n1"])["/dev/nvme0n1"]
    assert info.total == SRV
    assert info.used == SRV_USED
    assert info.percent == 20.0


def test_unmounted_disk_uses_get_disk_total():
    tree = {"blockdevices": [_node("sdb", "sdb", children=[])]}
    with patch.object(
        status.subprocess, "check_output", return_value=json.dumps(tree).encode()
    ), patch.object(status, "is_disk_mounted", return_value=False), patch.object(
        status, "get_disk_type", return_value="usb"
    ), patch.object(status, "get_disk_total", return_value=500000):
        info = status.get_disks_info(disks=["/dev/sdb"])["/dev/sdb"]
    assert info.total == 500000
    assert info.used == 0
    assert info.mounted is False


def test_is_disk_mounted_follows_mapper_name(monkeypatch):
    class Partition:
        device = "/dev/mapper/root"

    real = {"/dev/mapper/root": "/dev/dm-0", "/dev/dm-0": "/dev/dm-0"}

    monkeypatch.setattr(status.os.path, "realpath", lambda p: real.get(p, p))
    monkeypatch.setattr(
        "psutil.disk_partitions", lambda all=False: [Partition()]
    )

    assert status.is_disk_mounted("/dev/dm-0") is True
