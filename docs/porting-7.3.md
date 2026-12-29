# From 6.18 to 7.3

State on 2026-12-29: **7.3.11 (v6) is the version to go back to.** It ran for seven hours over a night on one phone without a kernel crash.
Display at 120 Hz, GPU, touch, Wi-Fi, mobile data, calls, USB-C headset, 7 cameras and root work. NFC has not been tried.

## The base

`android18-7.3-lts`, first 7.3.6, then the stable patches up to 7.3.11, because the Android branch had not got them yet. The reference for changed
kernel interfaces was the MT6895 tree of ramabondanp (`x6871-android18-7.3`). It was read, not used as the base: of 874 hunks 711 fitted
or were there already, and the rest was done by hand.

## Found on the phone

| Seen | Cause | Fix |
|---|---|---|
| Android runs, black screen, in recovery too | `GPIO_SHARED=y` holds the reset and supply GPIOs that both panels share, so the panel never probes | switch it off |
| No GPU firmware, SurfaceFlinger restarts | the kernel takes one path in `firmware_class.path`, the phone passes two | patches for several paths, and `/vendor/firmware,/odm/firmware` |
| Camera server crashes | `rproc_add()` attaches from a worker now, so the APU never starts | `rproc_boot()` in probe |
| Vibration driver writes to a wrong address | `container_of()` with the wrong timer member | use `input_timer` |
| `/init` starts only after 3.3 s | the kernel waits for random numbers, and the hardware generator is a module | `sec-rng-early.c`, built in. Boot went from 17.6 s to 14.2 s |

## Found before the phone

- The Xiaomi UFS core could not register its LUN driver: the kernel has one of the same name, and that one used another layout of
  `struct ufs_hba`. Ours is now `ufs_device_wlun_mi`, and the kernel's refuses a host that is not its own. 6.18 had this fault too.
- KCFI: `hrtimer_expire_entry` and `binder_transaction` got other arguments.
- `EXTRA_CFLAGS` is ignored, so defines and include paths vanish. Use `ccflags-y`.
- A private `trace/hooks/ufshcd.h` hid the one of the kernel.
- `strncpy` is gone.
- MediaTek's energy-aware placement has not run since 6.18 because its hook is gone. It is called from `select_task_rq_fair` again, but is off:
  `/sys/module/scheduler/parameters/eas_plus_wakeup`. Switching it on made no difference that we could measure.
- `cam_cal` must be built before `imgsensor`. Only a build from scratch shows this.
- BTF in the vendor modules makes `vendor_dlkm` too large.

## Measured on v6

| What | Result |
|---|---|
| Boot animation ends | 14.3 s |
| Battery, screen off, 343 minutes | 99 mA on average (v3: about 400 mA over 78 minutes) |
| `sched_pelt_multiplier` 2 instead of 1 | short tasks about 25 % faster, scrolling the same, battery not measured |

The ROM limits CPU and GPU by temperature (`mi_thermald`): the GPU gets 702 of 1508 MHz from 37 °C. That is not a fault of the kernel.

## Do not repeat

**`androidboot.load_modules_parallel=true`** passed every test in QEMU and showed noise on the real screen. The display driver was loaded before
its clocks, power domains, IOMMU and bandwidth provider.

## Not a kernel fault

- Mobile data comes up late after a boot: the telephony part of the ROM tries a channel of the SIM three times, 5 s apart.
- The Bluetooth service crashes when Bluetooth is switched off: a fault in the vendor library, on every kernel.
