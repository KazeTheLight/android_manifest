---
name: klee-sideload
description: Make and use a zip that installs a complete klee kernel (boot, vendor_boot, init_boot, vendor_dlkm, system_dlkm) from the ROM's recovery with adb sideload. Use when someone wants to flash a kernel without fastboot, when writing an update-binary for a phone with dynamic partitions, or when a sideload is refused or fails.
---

# Kernel zip for adb sideload

The scripts are in `tools/sideload` on the branch `experimental-7.4` of `KazeTheLight/android_manifest`, the steps in `docs/packaging.md`.
They work for every kernel version. Linux 7.4 with root was installed with it from the Halcyon 17.0 recovery and started.

## What makes this phone different

- The recovery accepts an `update-binary` that is a shell script, after "Install anyway?". Test this per ROM: other recoveries refuse it.
- `vendor_dlkm` and `system_dlkm` are logical partitions in `super`. The recovery has no `lptools` or `dmctl`, and need not have mapped
  them. `lpmap` reads the partition table, checks its checksums and makes a device-mapper device. It never writes the table.
- So a partition cannot grow. An image must fit what is there, and the sizes change whenever fastbootd flashes a `dlkm` image. Make the new image
  no larger than the smallest one you want to go back to.
- After an unfinished system update the partitions are partly somewhere else. Refuse to write then (`/metadata/ota/state` is not empty).

## Order that keeps the phone safe

1. Device, ROM build, slot, not in Android, no unfinished update.
2. Unpack everything, check each SHA-256.
3. Find every partition and compare its size.
4. Copy all old contents to memory.
5. Only now write: `vendor_dlkm`, `system_dlkm`, `init_boot`, `vendor_boot`, `boot`. Read each back with the page cache dropped.
6. On a failure put all of them back, and say clearly if one could not be restored: then use fastboot and do not start Android.

Never write `dtbo`, `vbmeta`, `super` itself, `persist`, `seccfg`, `nvram` or user data.

## Test it without the phone

Unpack the recovery ramdisk of the ROM's `vendor_boot`, start it in QEMU with a small static `init` that mounts `/proc`, and give it a disk with
4096-byte sectors, the partition names of the phone, and the first megabyte of its `super`. Run the zip against it:

- normal, and twice in a row
- another device, another ROM, inside Android, unfinished update
- a damaged image, an image that is too large
- a partition that cannot be written, half way through (a read-only loop device in place of `boot`)
- compare `super` outside the two partitions before and after: nothing may change

Two mistakes in these tests that looked like success:

- Every "nothing changed" passed because the checksum program did not run and both sides were empty. Count the checksums first.
- Copying a disk image with `conv=sparse` over an old one leaves old data in the holes. Compare after copying.
