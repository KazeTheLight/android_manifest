---
name: klee-boot-speed
description: Measure boot time, module loading, battery drain, app start and scrolling on a klee phone, and decide what a kernel change can improve. Use when asked to make the phone boot faster, last longer or feel quicker, or when mobile data is late after boot.
---

# Boot, battery and speed: measure first

## Boot

`getprop | grep ro.boottime` gives the start of each init stage, `logcat -b events` the `boot_progress_*` and `sf_stop_bootanim` times.
For the first seconds of the kernel log, read the console of the boot before in `/sys/fs/pstore`.

What a boot of 7.3.11 (14.3 s) was made of:

| Part | Time | Can the kernel change it? |
|---|---|---|
| waiting for random numbers before init | 3.3 s | yes: read the firmware's generator early. Done |
| first stage modules | 1.4 s | hardly: half of it is seven drivers |
| second stage modules, one after the other | to about 6 s | only by loading less |
| Android itself | to 9.6 s | no |
| boot animation after the system is ready | 4 s | no, it is part of the ROM |

UFS was not a bottleneck. Do not load modules in parallel, see `klee-hidden-breaks`.

## Mobile data late after boot

The phone was registered at 13.9 s, and data came at 24.7 s. Android's telephony tries three times, 5 s apart, to open a channel to the SIM
for carrier rules, and starts data only after that. The kernel cannot change this.

## Battery

- Unplug, screen off, at least one hour, better a night. Read `dumpsys batterystats` **before** a restart.
- Compare average current with the screen off, not percent. 7.3 v3: about 400 mA. 7.3.11 v6: 99 mA over 343 minutes.
- Then ask what wakes it: wakeup reasons in `batterystats`, `/sys/power/suspend_stats`, `/sys/class/wakeup`. Here it was mobile data.
- With the screen off, `pm_genpd_summary` must show the display, camera, video and audio domains as off.

## Speed

- Switch between the two settings several times (A B A B), do not compare two single runs.
- Useful numbers: `am start -W` after `am force-stop`, `dumpsys gfxinfo <app>` after scrolling with `input swipe`, `time_in_state`.
- Limits may come from the ROM. `mi_thermald` caps the GPU at 702 of 1508 MHz from 37 °C on, whatever the kernel does.
- `sh` on the phone calculates with 32 bits. Nanoseconds overflow after about two seconds.

One change at a time, and none on the day of a battery test.
