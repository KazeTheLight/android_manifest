# Linux 6.18 on klee: what we know

klee is the POCO X8 Pro / Redmi Turbo 5 (MediaTek MT6899). These notes cover the port of its kernel from 6.6 to 6.18.

| File | Contents |
|---|---|
| [boot-history.md](boot-history.md) | Every hang and crash on the way to the first boot, with cause, proof and fix |
| [porting-traps.md](porting-traps.md) | Changes between 6.6 and 6.18 that compile cleanly and break at run time |
| [debugging.md](debugging.md) | How to get a log out of this phone, and how not to lose it |
| [packaging.md](packaging.md) | Which partitions belong together, module lists, checks before flashing |
| [kernel-6.6.md](kernel-6.6.md) | K-One-Kernel 6.6.166, the stable kernel to go back to |
| [open-issues.md](open-issues.md) | What does not work yet, what is only a guess, deferred fixes |
| [references.md](references.md) | Other 6.18 trees and how to use them safely |
| [tools/](tools) | Tracepoint checkers, table of the boots in `expdb` |
| [debug/](debug) | Hang recorder and TEE trace, as a patch. Never for a release |

## Status on 2026-12-28

Android 17 (Halcyon 17.0) boots completely on 6.18.65, with SELinux enforcing and 493 modules loaded.

| Works | Detected, not tried | Does not work |
|---|---|---|
| Display 120 Hz, GPU, touch | 7 cameras | Wi-Fi and Bluetooth: cause found, fix not yet tried on the phone |
| SIM and LTE | Vibration, NFC, GPS, IR | Root: the KernelSU module in `init_boot` is probably the one for 6.6 |
| Fingerprint, encryption | Speaker: new errors in the log | |
| 46 sensors | | |

The build that booted also had the patch in [debug/](debug). **A build from the branches alone has not been tried on a phone.** See `prng_seeder` in [open-issues.md](open-issues.md).

## Branches

| Kernel | `android_kernel`, `android_kernel_device_modules`, `android_vendor_mediatek_kernel_modules` | `android_manifest` |
|---|---|---|
| 6.18 | `bsp-klee-c-oss` | `kernel/bsp-klee-c-oss` |
| 6.6 | `bsp-klee-w-oss` | `kernel/bsp-klee-w-oss` |

`ci/pack-6.18` (packing) and `ci/qemu-6.18` (QEMU tests) of `android_manifest` hold the scripts for those steps.

A push to `bsp-klee-c-oss` of `android_kernel` starts a workflow that **publishes a release**. Put `[skip ci]` in the message of the last commit when that is not wanted.

## Words used here

- **Proven**: seen on the phone, or read from the machine code.
- **Likely**: fits everything we saw, but was not isolated.
- **Guess**: anything else.
