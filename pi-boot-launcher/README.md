# Raspberry Pi boot launcher

This is an operating-system boot menu for a Raspberry Pi 4 or Raspberry Pi 5. After the selector system starts, the menu lists the installed systems. Choosing one writes `boot_partition` in `autoboot.txt` on the first partition and reboots. The Raspberry Pi firmware then starts that partition.

The menu does not format the card, copy operating systems, or create partitions. Each system already needs its own bootable FAT partition with a matching root filesystem.

## Preview on this computer

```bash
cd pi-boot-launcher
python3 -m pi_boot_launcher --dry-run serve
```

Open http://127.0.0.1:8765. Preview mode writes `var/autoboot.txt` and does not reboot.

```bash
python3 -m pi_boot_launcher --dry-run list
python3 -m pi_boot_launcher --dry-run boot libreelec
python3 -m unittest discover -s tests
```

## Install on the Pi

1. Put the selector system on partition 1, or set `menu_partition` to the partition that runs this menu.
2. Edit `entries.json` so every `boot_partition` matches the card.
3. From this directory, run `sudo ./install.sh`.
4. Start the menu with `sudo systemctl enable --now pi-boot-launcher`.
5. Open http://127.0.0.1:8765 on the Pi.

The choice stays in place across later boots. To show the menu again, run this on the system that is currently running:

```bash
sudo python3 -m pi_boot_launcher return-to-menu
```

That command mounts partition 1 when needed, points `autoboot.txt` back at the menu partition, and reboots.

## Partition layout

A typical card looks like this:

| Partition | Role |
| --- | --- |
| 1 | Selector boot files and `autoboot.txt` |
| 2 | First operating system boot files |
| 3 | Second operating system boot files |
| later | Root filesystems for those systems |

Each boot partition must be FAT and contain the firmware files for that Raspberry Pi model. Each `cmdline.txt` must point at the matching root filesystem.

`sudo reboot 2` can request one partition for a single restart, but some Raspberry Pi 4 boards ignore that argument. This menu uses `autoboot.txt`, which the firmware reads on every boot.
