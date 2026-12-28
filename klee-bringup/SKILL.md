---
name: klee-bringup
description: Port a newer Linux kernel (6.18, 7.3 or later) to the POCO X8 Pro / Redmi Turbo 5 (codename klee, MediaTek MT6899), or a phone close to it. Use when starting a new kernel version, choosing a reference tree, resolving rejected hunks, planning the first boot, or deciding what may be flashed.
---

# Bringing a newer kernel up on klee

Three repositories make one kernel: the common kernel, the MediaTek device modules and the vendor modules. A port is done
when Android boots on the phone, not when everything compiles.

## Order of work

1. **Plain kernel first.** Build the untouched Android common kernel with the toolchain its branch names. Fix nothing yet.
2. **Pick references, not a base.** Code that gets built comes from the klee tree. Other trees only show how an API change
   was handled. A foreign tree as the base has made another phone unable to decrypt its data.
   - rodin (`Artecxyz/android_kernel_device_modules`, `bsp-rodin-c-oss`): the same MT6899, on 6.18.
   - X6871 (`ramabondanp/alps-kernel_device_modules`, `x6871-android17-6.18` and `x6871-android18-7.3`): MT6895, both versions.
3. **Apply the reference's adaptation commits** one by one with `git apply --check`. Take what fits, list every rejected hunk,
   and work through that list by hand. For 6.18 to 7.3, 711 of 874 hunks fitted.
4. **Follow up every patch that fits.** A fix that applied cleanly but was only noted, not applied, cost a full test round.
5. **Compile the drivers, then the vendor modules, then klee's own drivers** (mi_disp, mitee, touch, charging).
6. **Look for the breaks the compiler does not report:** see the `klee-hidden-breaks` skill. Do this before the first flash.
7. **Pack, test in QEMU, then flash:** see `klee-build-test`.
8. **Read the log, fix one cause, repeat:** see `klee-device-debug`.

## Rules for the phone

- Flash only `boot`, `vendor_boot`, `init_boot`, `vendor_dlkm` and `system_dlkm`.
  Never `dtbo`, `vbmeta`, `super`, `persist`, `seccfg` or `nvram`.
- Never format or wipe data from a recovery that runs a test kernel. "Factory data reset" there is not a fix: go back to the
  old kernel first.
- Keep a complete set of working images, and a script that puts all of them back, before the first flash.
- Kernel and modules belong together. Restore all of the partitions, not only `boot`.
- Leave the TEE, UFS, inline crypto, RPMB and secure storage drivers as klee has them. Change only what a proven fault needs.
- The person who owns the phone flashes it.

## What was in the way

| Version | Blocker | Cause |
|---|---|---|
| 6.18 | panic in `sspm_plt_init` | SCMI refuses a vendor protocol without `vendor_id` |
| 6.18 | hang, all CPUs waiting | proxy execution against the MediaTek scheduler modules: boot with `sched_proxy_exec=0` |
| 6.18 | bus reset at about 43 s | `clk-disable-unused` touched audio clock gates with their source off |
| 6.18 | KCFI crash at 9.7 s | a tracepoint got a new argument (`sched_process_exit`) |
| 6.18 | Android waits for KeyMint | `mitee.ko` was built with another `arm_ffa.h` than its bus driver |
| 6.18 | no Wi-Fi or Bluetooth | `modules.dep` had no line for the modules in `system_dlkm` |
| 6.18, 7.3 | wrong UFS power management | the kernel's own `ufs_device_wlun` driver took the LUN of the Xiaomi UFS core |
| 7.3 | black screen | `GPIO_SHARED=y` held the reset and supply GPIOs that both panels share |
| 7.3 | no GPU firmware | the kernel takes only one path in `firmware_class.path` |
| 7.3 | camera crash | remoteproc attaches from a worker, so the APU never started |

6.18 v12 and 7.3 v3 boot to Android with display, GPU, touch, Wi-Fi, Bluetooth, mobile network and root.
