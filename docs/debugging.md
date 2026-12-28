# Getting a log out of klee

## Where logs survive

| Source | Contents | Survives |
|---|---|---|
| `/sys/fs/pstore/console-ramoops-0` | Kernel log of the last boot, 2 MB | A normal restart |
| `/sys/fs/pstore/pmsg-ramoops-0` | Android log of the last boot | A normal restart |
| `expdb` partition | Preloader, LK and firmware logs of many boots, bus tracker | Everything, also a power cut |
| `/proc/mitee_log` | Log of the TEE itself | Only while the kernel runs |

- Holding the power key is a cold reset. RAM and pstore are gone. Wait for the phone to restart by itself.
- `expdb` is a ring buffer. Sort its boots by the line "Current RTC time" (UTC). Read it only, never write it.
- These files contain identifiers of the phone. Do not publish them.

## Never reset through the watchdog

A reset while the hardware crash dump (DFD) is armed leads to a loop: the preloader refuses its next stage with `img auth fail(0x101004)` until the power is cut, and pstore is lost. This held for all of about 38 boots found in `expdb`, on a phone with a modified `lk`. Stock was not tested.

| | Clean restart | Loop |
|---|---|---|
| RGU `LATCH_CTL2` | `0x2F` | `0x3A980` |
| Log line | | `DFD_muc is triggered` |

- Restart through the firmware: SMC PSCI `SYSTEM_RESET`, `0x84000009`. It disarms DFD first. Proven for a crash and for a hang.
- A plain `panic()` loses the log on this phone.
- A reset by the hardware itself (bus hang) still ends in the loop. `expdb` is then the only source.

[tools/expdb-table.py](tools/expdb-table.py) prints one line per boot from a dump of `expdb`.

## Hang recorder

`debug/hang-recorder.patch` is for test builds only. It
- lists stuck tasks at about 50 s and 117 s,
- draws the log on the screen, using the frame buffer left by the bootloader,
- restarts to recovery through PSCI after a crash, a dead CPU, or about 133 s without Android,
- prints every request of the TEE, and the log of the TEE when a call takes longer than 8 s,
- restarts a `prng_seeder` that started too early.

It stays quiet in recovery and fastbootd and stops when the system UI runs.

Traps we fell into:
- Its "R" lines include every RCU thread, also sleeping ones. Look at the `state:` that follows.
- Keep it in a file of its own. Inside `tinysys-scmi-drv.c` it changes the CRC of `get_scmi_tinysys_info` and ten modules refuse to load.

## QEMU

Useful for: does the `Image` boot, do ashmem, binderfs and zram work, do modules load without CFI or symbol errors, does the recorder work.

It cannot show anything about: scheduler modules, SCP, sensor hub, audio, APU, the TEE. 34 modules cannot be loaded there because they need the hardware. It also uses the `modprobe` of busybox, which follows other rules than the one of Android.

## How to look for a cause

1. Compare with a log of 6.6 before calling a line an error. Many alarming lines are the same there.
2. Find who waits for whom, starting at `init`, and stop at the first task that waits for hardware or firmware.
3. Prove a suspicion in the machine code when the source allows two readings.
4. When a check of another tree's patches flags one as applicable, look at it. We missed the `mbraink` fix once and lost a test round.
