import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pi_boot_launcher.actions import boot_system, return_to_menu
from pi_boot_launcher.autoboot import read_boot_partition, set_boot_partition
from pi_boot_launcher.config import ConfigError, load_config

ROOT = Path(__file__).resolve().parents[1]


class AutobootTests(unittest.TestCase):
    def test_empty_file_gets_all_section(self):
        text = set_boot_partition("", 2)
        self.assertEqual(text, "[all]\nboot_partition=2\n")
        self.assertEqual(read_boot_partition(text), 2)

    def test_replaces_existing_partition_and_keeps_tryboot(self):
        original = "\n".join(
            [
                "[all]",
                "tryboot_a_b=1",
                "boot_partition=2",
                "[tryboot]",
                "boot_partition=3",
                "",
            ]
        )
        updated = set_boot_partition(original, 3)
        self.assertIn("tryboot_a_b=1", updated)
        self.assertIn("[tryboot]\nboot_partition=3", updated)
        self.assertEqual(read_boot_partition(updated), 3)
        self.assertEqual(updated.count("boot_partition=3"), 2)

    def test_adds_all_section_when_only_tryboot_exists(self):
        updated = set_boot_partition("[tryboot]\nboot_partition=3\n", 2)
        self.assertEqual(read_boot_partition(updated), 2)
        self.assertIn("[tryboot]\nboot_partition=3", updated)

    def test_rejects_partition_zero(self):
        with self.assertRaises(ValueError):
            set_boot_partition("", 0)


class ConfigTests(unittest.TestCase):
    def test_example_config_loads(self):
        config = load_config(ROOT / "entries.json")
        self.assertEqual(config.system("libreelec").boot_partition, 3)
        self.assertEqual(config.menu_partition, 1)

    def test_duplicate_partition_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "entries.json"
            path.write_text(
                json.dumps(
                    {
                        "systems": [
                            {"id": "a", "name": "A", "boot_partition": 2},
                            {"id": "b", "name": "B", "boot_partition": 2},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ConfigError):
                load_config(path)


class BootActionTests(unittest.TestCase):
    def test_dry_run_writes_autoboot_and_skips_reboot(self):
        config = load_config(ROOT / "entries.json")
        with tempfile.TemporaryDirectory() as tmp:
            autoboot = Path(tmp) / "autoboot.txt"
            result = boot_system(
                config,
                "libreelec",
                dry_run=True,
                autoboot_path=autoboot,
                reboot=True,
            )
            self.assertTrue(result.dry_run)
            self.assertFalse(result.rebooted)
            self.assertEqual(read_boot_partition(autoboot.read_text(encoding="utf-8")), 3)

    def test_return_to_menu_restores_selector_partition(self):
        config = load_config(ROOT / "entries.json")
        with tempfile.TemporaryDirectory() as tmp:
            autoboot = Path(tmp) / "autoboot.txt"
            boot_system(
                config,
                "libreelec",
                dry_run=True,
                autoboot_path=autoboot,
                reboot=False,
            )
            result = return_to_menu(
                config,
                dry_run=True,
                autoboot_path=autoboot,
                reboot=False,
            )
            self.assertEqual(result.partition, 1)
            self.assertEqual(read_boot_partition(autoboot.read_text(encoding="utf-8")), 1)

    def test_unknown_system_fails(self):
        config = load_config(ROOT / "entries.json")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ConfigError):
                boot_system(
                    config,
                    "missing",
                    dry_run=True,
                    autoboot_path=Path(tmp) / "autoboot.txt",
                    reboot=False,
                )


if __name__ == "__main__":
                unittest.main()
