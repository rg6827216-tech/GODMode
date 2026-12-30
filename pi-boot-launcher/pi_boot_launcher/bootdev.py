"""Locate the Raspberry Pi boot partition that holds autoboot.txt."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path


class BootDeviceError(RuntimeError):
    """The initial boot partition could not be found or mounted."""


def default_autoboot_path(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit
    env_path = os.environ.get("PI_BOOT_AUTOBOOT")
    if env_path:
        return Path(env_path)
    for candidate in (Path("/boot/firmware/autoboot.txt"), Path("/boot/autoboot.txt")):
        if candidate.parent.is_dir():
            return candidate
    return Path("/boot/firmware/autoboot.txt")


def read_autoboot(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def write_autoboot(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def initial_boot_mount() -> Path:
    """Return a mounted directory for partition 1, mounting it if needed.

    The firmware reads autoboot.txt from the first partition. After another
    operating system is booted, /boot/firmware may be that system's boot
    partition instead, so the return-to-menu path mounts partition 1 directly.
    """
    mounted = _mounted_partition_one()
    if mounted is not None:
        return mounted

    device = _partition_one_device()
    mount_point = Path("/mnt/pi-boot-launcher")
    mount_point.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["mount", str(device), str(mount_point)],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "mount failed").strip()
        raise BootDeviceError(f"Could not mount {device} on {mount_point}: {detail}")
    return mount_point


def _mounted_partition_one() -> Path | None:
    for device in _lsblk_partitions():
        if device.get("partn") == 1 and device.get("mountpoint"):
            return Path(device["mountpoint"])
    return None


def _partition_one_device() -> Path:
    for device in _lsblk_partitions():
        if device.get("partn") == 1 and device.get("path"):
            return Path(device["path"])
    raise BootDeviceError("Could not find partition 1 on this Raspberry Pi")


def _lsblk_partitions() -> list[dict]:
    result = subprocess.run(
        ["lsblk", "-J", "-o", "PATH,PARTN,MOUNTPOINT,TYPE"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise BootDeviceError("lsblk is required to find the boot partition")
    payload = json.loads(result.stdout or "{}")
    found: list[dict] = []

    def walk(nodes: list[dict]) -> None:
        for node in nodes:
            partn = node.get("partn")
            if isinstance(partn, str) and partn.isdigit():
                partn = int(partn)
            found.append(
                {
                    "path": node.get("path"),
                    "partn": partn,
                    "mountpoint": node.get("mountpoint"),
                    "type": node.get("type"),
                }
            )
            children = node.get("children") or []
            if children:
                walk(children)

    walk(payload.get("blockdevices") or [])
    return found
