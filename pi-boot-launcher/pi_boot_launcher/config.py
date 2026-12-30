"""Load and validate the boot-menu configuration."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


class ConfigError(ValueError):
    """The boot-menu configuration is missing or invalid."""


@dataclass(frozen=True)
class SystemEntry:
    id: str
    name: str
    boot_partition: int
    description: str


@dataclass(frozen=True)
class MenuConfig:
    title: str
    menu_partition: int
    default_id: str | None
    countdown_seconds: int
    systems: tuple[SystemEntry, ...]

    def system(self, system_id: str) -> SystemEntry:
        for entry in self.systems:
            if entry.id == system_id:
                return entry
        raise ConfigError(f"Unknown system id: {system_id}")

    def system_for_partition(self, partition: int) -> SystemEntry | None:
        for entry in self.systems:
            if entry.boot_partition == partition:
                return entry
        return None


def load_config(path: Path) -> MenuConfig:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"Configuration file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Configuration file is not valid JSON: {path}") from exc

    if not isinstance(raw, dict):
        raise ConfigError("Configuration root must be an object")

    systems_raw = raw.get("systems")
    if not isinstance(systems_raw, list) or not systems_raw:
        raise ConfigError("Configuration must list at least one system")

    systems: list[SystemEntry] = []
    seen_ids: set[str] = set()
    seen_partitions: set[int] = set()
    for index, item in enumerate(systems_raw):
        if not isinstance(item, dict):
            raise ConfigError(f"System entry {index} must be an object")
        system_id = _require_text(item, "id", index)
        name = _require_text(item, "name", index)
        partition = item.get("boot_partition")
        if not isinstance(partition, int) or isinstance(partition, bool) or partition < 1:
            raise ConfigError(
                f"System {system_id} needs boot_partition as an integer of 1 or greater"
            )
        if system_id in seen_ids:
            raise ConfigError(f"Duplicate system id: {system_id}")
        if partition in seen_partitions:
            raise ConfigError(f"Duplicate boot_partition: {partition}")
        seen_ids.add(system_id)
        seen_partitions.add(partition)
        description = item.get("description", "")
        if description is None:
            description = ""
        if not isinstance(description, str):
            raise ConfigError(f"System {system_id} description must be text")
        systems.append(
            SystemEntry(
                id=system_id,
                name=name,
                boot_partition=partition,
                description=description.strip(),
            )
        )

    menu_partition = raw.get("menu_partition", 1)
    if not isinstance(menu_partition, int) or isinstance(menu_partition, bool) or menu_partition < 1:
        raise ConfigError("menu_partition must be an integer of 1 or greater")

    countdown = raw.get("countdown_seconds", 0)
    if not isinstance(countdown, int) or isinstance(countdown, bool) or countdown < 0:
        raise ConfigError("countdown_seconds must be an integer of 0 or greater")

    default_id = raw.get("default_id")
    if default_id is not None:
        if not isinstance(default_id, str) or default_id not in seen_ids:
            raise ConfigError("default_id must match a configured system id")

    title = raw.get("title", "Raspberry Pi boot menu")
    if not isinstance(title, str) or not title.strip():
        raise ConfigError("title must be non-empty text")

    return MenuConfig(
        title=title.strip(),
        menu_partition=menu_partition,
        default_id=default_id,
        countdown_seconds=countdown,
        systems=tuple(systems),
    )


def _require_text(item: dict, key: str, index: int) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"System entry {index} needs a non-empty {key}")
    return value.strip()
