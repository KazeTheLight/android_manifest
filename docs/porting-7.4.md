# From 7.3 to 7.4

## The base

Linux 7.4 came out on 2026-12-20. Google's `android-mainline` had merged only a part of it a week later. The kernel here starts from
`x6871-android-mainline` of `ramabondanp/android_kernel_common-7.3` (`55336ee3ff94`): android-mainline, the rest of 7.4, and the vendor
hooks. NoMount, the Droidspaces options and the Transsion binder hooks of that tree were taken out.

Plain Linux without the Android patches is no option on this phone. `/data` is behind `dm-default-key`, which only Android kernels have.

## Would have stopped the boot

| Change | What happens | Fix |
|---|---|---|
| The MediaTek timer is built into the kernel | `timer-mediatek.ko` fails with "module is already loaded" and init stops | do not build it, take it out of all module lists |
| The `KCONFIG_EXT_PREFIX` hook is gone | nearly all drivers are skipped **without an error** | bring back the two lines and `Kconfig.ext` |
| Read-only ashmem cannot be mapped | Android hangs in the boot animation | fixed in the base |
| `select_fallback_rq()` takes the runqueue lock | the CPU locks up when a core is paused, although it compiles | `__select_fallback_rq()` |

## Did not compile

| Change | Drivers |
|---|---|
| `Scsi_Host.host_lock` is a member, not a pointer | Xiaomi UFS core, MediaTek UFS, charger partition |
| `scsi_sense_hdr.asc` and `.ascq` are read with `scsi_sense_asc()` and `scsi_sense_ascq()` | UFS firmware update |
| `gpio_set_value_cansleep()` is gone | speaker amplifiers, haptics, LEDs |
| `serial8250_register_8250_port()` returns the port | 8250_mtk |
| `drm_fb_helper.h` moved to `drm/clients/drm_fbdev_helper.h` | display |
| `cpupri_find_fitness()` takes one task, `blocked_on` is a plain pointer | MediaTek scheduler |
| set_fmt, get_selection and set_selection of V4L2 subdevices get the client info | camera |
| key callbacks of cfg80211 get `enum nl80211_key_type` | WLAN |
| `i3c_bus_{get,set}_addr_slot_status()` are exported | i3c-mtk had its own |
| no C binder headers, no FUSE BPF | mbraink, blocktag |

Exports and hooks of android18-7.3 that the drivers need and that were added again: `cpu_busy_with_softirqs`, `sched_setattr`,
`is_dma_buf_file`, `android_vh_cgroup_set_task`.

## Different on the phone

- FUSE BPF does not exist. Android notices and uses FUSE passthrough. Large files read at about 590 MB/s through shared storage and
  700 MB/s directly. Listing a folder takes longer.
- `ANDROID_BPF_FD_LOADER` does not exist. Nothing in this ROM uses it.
- Power domains that nobody uses are off with the screen off, as on 7.3.
- Boot animation ends after about 13 s (7.3.11: 14.3 s).

## Tried and given up

**`androidboot.load_modules_parallel=true`** (on 7.3.11). It passed twelve boots in QEMU and showed noise on the real screen during the
boot animation. The display driver was loaded before its clocks, power domains, IOMMU and bandwidth provider, and it asks for its
bandwidth only once. All of the first stage takes 1.4 s, so there is little to win.

## Open

- Battery with the screen off. 7.3.11 took 99 mA on average over a night.
- About 220 lines of kernel log per second, mostly from the charger, display and GPU drivers.
- `sched_pelt_multiplier`: the ROM sets 1. On 7.3.11 a value of 2 opened an app about 8 % faster. The effect on the battery is unknown.
- Not tested: calls, GPS, NFC, USB-C audio, video recording.
