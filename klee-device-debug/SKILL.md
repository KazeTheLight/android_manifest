---
name: klee-device-debug
description: Get logs from a klee phone and find out why a test kernel hangs, reboots, shows a black screen or loses a feature. Covers pstore, expdb, the kernel log without root, the hang recorder, the download mode loop after a crash, and checks on a running phone. Use when a flashed kernel misbehaves.
---

# Finding faults on the phone

## Getting a log

| Situation | Source |
|---|---|
| Android runs, no root | `adb exec-out logcat -b kernel -d` (small buffer, so start it early) |
| Android runs, root | `dmesg`, and `/sys/fs/pstore` for the boot before |
| It hung and restarted cleanly | recovery: `/sys/fs/pstore/console-ramoops-0` |
| pstore is empty | the `expdb` partition, read only: logs of preloader and bootloader for many boots |

- The next boot overwrites pstore. Read it in the first recovery boot, before going back to another kernel.
- Holding the power button cuts the RAM's power and loses the log.
- The kernel buffer fills within seconds after boot. For early messages, wait for adb with a loop, enlarge the buffer
  (`logcat -b kernel -G 16M`) and stream it.
- Logs hold serial numbers, MAC addresses and IMEI data. Never publish them.

## The download mode loop

After some resets the phone falls into download mode again and again until its power is cut. It is not damaged. The hardware
crash dump (DFD) was still armed at the reset, and the preloader then rejects its next stage.

- Restart through the firmware (PSCI `SYSTEM_RESET`), never by writing to the watchdog. PSCI disarms the dump first, and the
  log in RAM survives.
- A bus access that never completes still ends in this loop, because the hardware does that reset. Use `expdb` then; its bus
  tracker names the address.

## The hang recorder

`drivers/misc/mediatek/tinysys_scmi/kone_hang.c` writes the blocked tasks to the log at 45 s and 110 s, restarts into recovery
after about 125 s when Android is not up, and names a CPU that stopped. It is quiet in recovery, fastbootd and charging mode.

A name in its list is where a task waits, not the cause. Look for what all of them wait for.

## On a running phone

1. `uname -r`, uptime, `sys.boot_completed`, number of modules, SELinux state.
2. `dmesg` for `WARNING:`, `BUG:`, `CFI failure`, `Unable to handle`; `/data/tombstones` for crashed services.
3. Crashed service: read the first kernel message of the driver behind it, not only the backtrace.
4. Compare with an older kernel before calling a message a fault. On klee these are harmless or come from the ROM: the
   `fastcharge_mode` SELinux denial, `Awinic ... write data failed`, and a load average near 15 from waiting MediaTek threads.
5. Interrupts per second, `cpuidle` usage and `time_in_state` show whether the scheduler and idle states work.

## Method

- Change one thing per image, and write down before the flash which message will confirm or refute the idea.
- Keep "proven" and "suspected" apart in the notes. Several strong suspicions on the way to 6.18 were wrong.
- Same fault, same chip: search the commits of other MT6899 trees for the register or function name first.
