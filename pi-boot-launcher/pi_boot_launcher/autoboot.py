"""Read and update Raspberry Pi autoboot.txt."""

from __future__ import annotations

import re

_SECTION = re.compile(r"^\[(.+)\]$")
_BOOT_PARTITION = re.compile(r"^boot_partition\s*=")


def read_boot_partition(text: str) -> int | None:
    """Return the [all] boot_partition, or a global one before any section."""
    section = "all"
    found: int | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        header = _SECTION.match(line)
        if header:
            section = header.group(1).strip().lower()
            continue
        if section not in {"all", ""}:
            continue
        if _BOOT_PARTITION.match(line):
            value = line.split("=", 1)[1].strip()
            if value.isdigit():
                found = int(value)
    return found


def set_boot_partition(text: str, partition: int) -> str:
    """Set boot_partition in [all], preserving other keys and sections."""
    if partition < 1:
        raise ValueError("boot partition must be 1 or greater")

    lines = text.splitlines()
    section = ""
    saw_section = False
    replaced = False
    output: list[str] = []

    def in_default_scope() -> bool:
        return section in {"", "all"}

    def flush_missing() -> None:
        nonlocal replaced
        if in_default_scope() and not replaced:
            output.append(f"boot_partition={partition}")
            replaced = True

    for raw_line in lines:
        stripped = raw_line.strip()
        header = _SECTION.match(stripped)
        if header:
            if saw_section or replaced:
                flush_missing()
            section = header.group(1).strip().lower()
            saw_section = True
            replaced = False
            output.append(raw_line)
            continue
        if in_default_scope() and _BOOT_PARTITION.match(stripped):
            if not replaced:
                output.append(f"boot_partition={partition}")
                replaced = True
            continue
        output.append(raw_line)

    flush_missing()

    if not saw_section:
        body = [line for line in output if not _BOOT_PARTITION.match(line.strip())]
        output = ["[all]", f"boot_partition={partition}", *body]

    rendered = "\n".join(output).rstrip() + "\n"
    if read_boot_partition(rendered) != partition:
        rendered = f"[all]\nboot_partition={partition}\n" + rendered
    return rendered
