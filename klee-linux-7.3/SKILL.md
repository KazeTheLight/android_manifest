---
name: klee-linux-7.3
description: State, sources, build, fixes and measurements of Linux 7.3 (7.3.11, "v6") on the POCO X8 Pro (klee, MT6899), the stable kernel to go back to. Use when working on 7.3, updating it to a newer 7.3.x, comparing another kernel with it, or explaining a fault that 7.3 had before.
---

# Linux 7.3 on klee

7.3.11 (v6) is the stable version: seven hours over a night without a kernel crash. Every newer kernel is compared with it, and it is
what the phone goes back to.

## Where it is

| What | Where |
|---|---|
| Sources as flashed | `experimental-7.3` of the three source repositories under `KazeTheLight` |
| Clean commits | `pr/klee-7.3`, merged into `lineage-25.0` of `xiaomi-klee-devs`. They go on working there: look before sending more |
| Build | `7.3/build.sh` on the branch `experimental-7.3` of `android_manifest` |
| Packing and QEMU tests | branch `ci/qemu-7.3` |
| Why each fix is there | `docs/porting-7.3.md` on `experimental-7.3` |

## Before you change it

1. Build from scratch once. A build on top of an old output hides a wrong order: `cam_cal` has to come before `imgsensor`.
2. A new 7.3.x: take the stable patches as one diff and check whether the Android branch has them already.
3. Any change to the kernel needs a new KernelSU module and a new `init_boot`. The v4 module did not fit v6.
4. Keep the v6 images and their `init_boot` untouched. Give a new build a new name.
5. Change one thing per flash.

## Fixes that must not get lost

| Fix | Without it |
|---|---|
| `GPIO_SHARED` off | black screen, in recovery too |
| several paths in `firmware_class.path` | no GPU firmware, Android restarts |
| `rproc_boot()` in the APU driver | camera server crashes |
| `ufs_device_wlun_mi`, and the kernel's driver refuses foreign hosts | power management of the storage works on a wrong structure |
| `sec-rng-early.c` built in | boot waits more than 3 s for random numbers |
| `input_timer` in `aac_haptic` | writes to a wrong address when the phone vibrates |
| `sched_proxy_exec=0` on the command line | CPUs wait for each other |

## Numbers to compare with

- Boot animation ends at 14.3 s, 497 modules loaded.
- Screen off: 99 mA on average over 343 minutes. Compare a whole night, not one hour, and read `batterystats` before a restart.
- `sched_pelt_multiplier` 2 made short tasks about 25 % faster. The ROM sets it back to 1 at every boot.

## Closed questions

- `androidboot.load_modules_parallel`: noise on the screen. Do not try it again.
- `eas_plus_wakeup`: no difference that could be measured. Leave it off.
- Low GPU and CPU clocks when warm: limits of the ROM, not of the kernel.
- Mobile data late after boot, and the crash of the Bluetooth service on switching off: faults of the ROM.
