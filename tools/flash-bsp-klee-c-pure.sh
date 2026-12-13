#!/usr/bin/env bash
# Flash the pure bsp-klee-c fastboot image set (boot + vendor_boot +
# init_boot + vendor_dlkm) from one same build. Run this from the
# extracted package directory with the device in fastboot mode.
# DRY_RUN=1 prints the commands without executing them.
set -euo pipefail

cd "$(dirname "$0")"

for f in boot.img vendor_boot.img init_boot.img vendor_dlkm.img; do
  [ -f "${f}" ] || { echo "ERROR: missing ${f}" >&2; exit 1; }
done

command -v fastboot >/dev/null 2>&1 || { echo "ERROR: fastboot not found in PATH" >&2; exit 1; }
devices="$(fastboot devices)"
[ -n "${devices}" ] || { echo "ERROR: no device in fastboot mode (fastboot devices is empty)" >&2; exit 1; }
echo "Device(s): ${devices}"

if [ -f "SHA256SUMS.txt" ] && command -v sha256sum >/dev/null 2>&1; then
  sha256sum -c SHA256SUMS.txt || { echo "ERROR: checksum verification failed, aborting" >&2; exit 1; }
  echo "Checksums OK"
fi

if [ "${DRY_RUN:-0}" != "1" ]; then
  read -r -p "Flash boot/vendor_boot/init_boot/vendor_dlkm from this package? [y/N] " ans
  [ "${ans}" = "y" ] || [ "${ans}" = "Y" ] || { echo "Aborted."; exit 0; }
fi

for part in boot vendor_boot init_boot vendor_dlkm; do
  echo "==> fastboot flash ${part} ${part}.img"
  if [ "${DRY_RUN:-0}" != "1" ]; then
    fastboot flash "${part}" "${part}.img"
  fi
done

echo "==> fastboot reboot"
if [ "${DRY_RUN:-0}" != "1" ]; then
  fastboot reboot
fi
echo "Done. First boot may take a few minutes."
