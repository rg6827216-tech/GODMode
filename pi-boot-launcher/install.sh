#!/bin/sh
# Install the boot menu on a Raspberry Pi. This script does not partition disks,
# install operating systems, or reboot.
set -eu

if [ "$(id -u)" -ne 0 ]; then
    echo "Run install.sh with sudo." >&2
    exit 1
fi

SRC_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DEST=/opt/pi-boot-launcher

mkdir -p "$DEST"
cp -R "$SRC_DIR/pi_boot_launcher" "$DEST/"
cp "$SRC_DIR/entries.json" "$DEST/entries.json"
cp "$SRC_DIR/systemd/pi-boot-launcher.service" /etc/systemd/system/pi-boot-launcher.service

systemctl daemon-reload
echo "Installed to $DEST."
echo "Edit $DEST/entries.json so each boot_partition matches this card."
echo "Start the menu with: sudo systemctl enable --now pi-boot-launcher"
echo "Then open http://127.0.0.1:8765 on the Pi."
echo "This installer did not change autoboot.txt and did not reboot."
