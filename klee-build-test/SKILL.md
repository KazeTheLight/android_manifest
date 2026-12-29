---
name: klee-build-test
description: Build, pack and test klee kernels without the phone. Covers the plain make build for 7.3 and 7.4, the module packages, vendor_dlkm and vendor_boot packing, the checks to run on the binaries, and the QEMU boot tests and what they cannot show. Use when building images, when modules refuse to load, or before giving someone an image to flash.
---

# Build, pack and test

## Where the scripts are

`KazeTheLight/android_manifest`:

- branch `experimental-7.4`: 7.4 with plain make. `7.4/build.sh` builds, `tools/test.sh all` packs and tests,
  `tools/boot-image/` makes the images, `tools/root/` the root module. Start here for a new version.
- branch `experimental-7.3`: `7.3/build.sh` builds 7.3 in one go.
- branch `ci/qemu-7.3`: the single steps for 7.3, with packing and tests. `bk.sh` kernel, `mcfg.sh` module config, `dmod.sh` device modules, `vmod.sh`
  vendor modules, `art73.py` and `kemas.sh` pack and check, `uji.sh` one QEMU mode. The workflow runs all of it.
- branches `ci/pack-6.18` and `ci/qemu-6.18`: the same for the 6.18 Bazel build.

7.3 uses LLVM 23.1.8, Rust 1.100.1, bindgen 0.72.1 and the pahole of the Android build tools.

## Build rules

- Build the vendor modules after the device modules, each with the `Module.symvers` of the packages before it.
- An empty error list is the only success. If the device modules fail, old `.ko` files stay behind and get packed: stop there.
- A change to a kernel struct or an exported symbol means building everything again, and the root module as well.
- Keep test code in its own `.c` file. Including it in an existing one can change the CRC of an exported symbol.
- ASHMEM needs Rust. Without a registered Rust toolchain it disappears from the config without an error.

## Packing rules

- `vendor_dlkm` and `system_dlkm` must not be larger than the original partitions. Strip the BTF of vendor modules.
- Some modules exist twice (zsmalloc, zram). Take the ones of the common kernel.
- `modules.dep` in `vendor_dlkm` needs a line for **every** module a dependency names, also those in `system_dlkm`.
  Android's libmodprobe refuses a dependency without one; busybox modprobe does not, so QEMU will not show it.
  `t/pack/mpsim.py` follows the Android rules.
- Keep the recovery ramdisk, dtb, command line and bootconfig of the original `vendor_boot`.

## Checks before a flash

1. No unresolved symbols and no CRC differences.
2. KCFI hashes of tracepoint probes (`tpcek.py` on binaries, `tpsrc.py` from source).
3. Load simulation with the Android rules, for each of the module lists.
4. QEMU: `base`, `modules`, `fh`, `recovery`, `fastbootd`, `panic`, `oops`, `lock`, `konsol`, `hang`.
5. The first stage with the phone's own init (`first-stage.py`), normal and recovery. busybox does not stop where init does.
6. Encrypted data (`test.sh data OLD_IMAGE`): the new kernel opens what the old one wrote, and the old one reads it again.
7. The same images that were tested are the ones that get flashed. After a rebuild, test again.
8. The sha256 of each image, checked again by the flash script.

A GKI kernel has no devtmpfs, so the test init creates its own device nodes.

## What QEMU cannot show

There is no display, GPU, modem, Wi-Fi, APU or TEE, and about 34 modules, the scheduler ones among them, do not load.
A pass means "nothing obvious is broken". Say so when handing over an image, and never call it tested on the phone.

## When a test fails

Find out whether the kernel or the test is wrong before touching either. The encrypted data test once failed on a good kernel because
the two emulated disks had come up in the other order. Swapping them on purpose gave the same wrong magic number, which proved it.
Then repeat the fixed test many times (27 boots there): a fault that comes and goes is not gone after one pass.

## Flash scripts

To install from recovery instead, see `klee-sideload`.

- Test a Windows `.bat` with fake `adb` and `fastboot` programs, for every menu entry and every answer.
- Save it with CRLF. With LF, `cmd` fails to find labels, and it fails halfway through.
- Ask before the first write, check all hashes first, and stop without a reboot when a write fails.
