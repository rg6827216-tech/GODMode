"""Choose an operating system and reboot into it."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from .autoboot import read_boot_partition, set_boot_partition
from .bootdev import (
    BootDeviceError,
    default_autoboot_path,
    initial_boot_mount,
    read_autoboot,
    write_autoboot,
)
from .config import MenuConfig


@dataclass(frozen=True)
class BootResult:
    system: SystemEntry
    partition: int
    autoboot_path: str
    autoboot_text: str
    reboot_command: tuple[str, ...]
    dry_run: bool
    rebooted: bool


def current_partition(autoboot_path: Path) -> int | None:
    return read_boot_partition(read_autoboot(autoboot_path))


def boot_system(
    config: MenuConfig,
    system_id: str,
    *,
    dry_run: bool,
    autoboot_path: Path | None,
    reboot: bool,
) -> BootResult:
    system = config.system(system_id)
    path = _resolve_autoboot_path(dry_run=dry_run, autoboot_path=autoboot_path)
    updated = set_boot_partition(read_autoboot(path), system.boot_partition)
    command = ("reboot", str(system.boot_partition))

    if dry_run:
        write_autoboot(path, updated)
        return BootResult(
            system=system,
            partition=system.boot_partition,
            autoboot_path=str(path),
            autoboot_text=updated,
            reboot_command=command,
            dry_run=True,
            rebooted=False,
        )

    write_autoboot(path, updated)
    rebooted = False
    if reboot:
        completed = subprocess.run(command, check=False)
        if completed.returncode != 0:
            raise BootDeviceError(
                "autoboot.txt was updated, but the reboot command failed. "
                f"Run: sudo {' '.join(command)}"
            )
        rebooted = True
    return BootResult(
        system=system,
        partition=system.boot_partition,
        autoboot_path=str(path),
        autoboot_text=updated,
        reboot_command=command,
        dry_run=False,
        rebooted=rebooted,
    )


def return_to_menu(
    config: MenuConfig,
    *,
    dry_run: bool,
    autoboot_path: Path | None,
    reboot: bool,
) -> BootResult:
    menu = config.system_for_partition(config.menu_partition)
    if menu is None:
        raise BootDeviceError(
            f"No configured system uses menu_partition {config.menu_partition}. "
            "Add a boot-menu entry before returning to the selector."
        )
    return boot_system(
        config,
        menu.id,
        dry_run=dry_run,
        autoboot_path=autoboot_path,
        reboot=reboot,
    )


def _resolve_autoboot_path(*, dry_run: bool, autoboot_path: Path | None) -> Path:
    if autoboot_path is not None:
        return autoboot_path
    if dry_run:
        return default_autoboot_path()
    mount = initial_boot_mount()
    return mount / "autoboot.txt"
