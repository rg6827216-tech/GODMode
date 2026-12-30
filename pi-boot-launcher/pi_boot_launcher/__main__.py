"""Command-line entry point for the Raspberry Pi boot menu."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .actions import boot_system, current_partition, return_to_menu
from .bootdev import BootDeviceError, default_autoboot_path
from .config import ConfigError, load_config
from .server import serve

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "entries.json"
DEFAULT_DRY_AUTOBOOT = ROOT / "var" / "autoboot.txt"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Raspberry Pi operating-system boot menu")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--autoboot", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true", help="Write a local autoboot file and skip reboot")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="Show configured operating systems")
    serve_parser = sub.add_parser("serve", help="Open the boot menu web UI")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8765)

    boot_parser = sub.add_parser("boot", help="Select an operating system")
    boot_parser.add_argument("system_id")
    boot_parser.add_argument("--no-reboot", action="store_true")

    menu_parser = sub.add_parser("return-to-menu", help="Boot the selector system next")
    menu_parser.add_argument("--no-reboot", action="store_true")

    sub.add_parser("menu", help="Show a text boot menu")

    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        autoboot = args.autoboot
        if args.dry_run and autoboot is None:
            autoboot = DEFAULT_DRY_AUTOBOOT
        if args.command == "list":
            return _list(config, autoboot)
        if args.command == "serve":
            serve(
                config,
                host=args.host,
                port=args.port,
                dry_run=args.dry_run,
                autoboot_path=autoboot,
            )
            return 0
        if args.command == "boot":
            result = boot_system(
                config,
                args.system_id,
                dry_run=args.dry_run,
                autoboot_path=autoboot,
                reboot=not args.dry_run and not args.no_reboot,
            )
            _print_result(result)
            return 0
        if args.command == "return-to-menu":
            result = return_to_menu(
                config,
                dry_run=args.dry_run,
                autoboot_path=autoboot,
                reboot=not args.dry_run and not args.no_reboot,
            )
            _print_result(result)
            return 0
        if args.command == "menu":
            return _text_menu(config, dry_run=args.dry_run, autoboot=autoboot)
    except (ConfigError, BootDeviceError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 1


def _list(config, autoboot: Path | None) -> int:
    path = autoboot or default_autoboot_path()
    current = current_partition(path)
    print(config.title)
    if current is not None:
        print(f"Current boot partition: {current}")
    for index, entry in enumerate(config.systems, start=1):
        marker = "*" if entry.boot_partition == current else " "
        print(f"{marker} {index}. {entry.name} (partition {entry.boot_partition})")
        if entry.description:
            print(f"    {entry.description}")
    return 0


def _text_menu(config, *, dry_run: bool, autoboot: Path | None) -> int:
    _list(config, autoboot)
    choice = input("Select a number: ").strip()
    if not choice.isdigit() or not (1 <= int(choice) <= len(config.systems)):
        print("No operating system selected", file=sys.stderr)
        return 1
    entry = config.systems[int(choice) - 1]
    confirm = input(f"Boot {entry.name}? [y/N] ").strip().lower()
    if confirm != "y":
        print("Cancelled")
        return 1
    result = boot_system(
        config,
        entry.id,
        dry_run=dry_run,
        autoboot_path=autoboot,
        reboot=not dry_run,
    )
    _print_result(result)
    return 0


def _print_result(result) -> None:
    mode = "Dry run" if result.dry_run else "Selected"
    print(f"{mode}: {result.system.name} (partition {result.partition})")
    print(f"Wrote {result.autoboot_path}")
    print(result.autoboot_text.rstrip())
    if result.dry_run:
        print(f"Reboot skipped. On a Pi this would run: sudo {' '.join(result.reboot_command)}")
    elif result.rebooted:
        print("Rebooting")
    else:
        print(f"Reboot skipped. Run: sudo {' '.join(result.reboot_command)}")


if __name__ == "__main__":
    raise SystemExit(main())
