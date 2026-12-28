# Open issues

## Not working or not known

| Topic | What we know |
|---|---|
| Wi-Fi, Bluetooth | The modules were never loaded because of `modules.dep`. Fixed in packing, not tried. The drivers have never run on 6.18 on this phone |
| Speaker | `Awinic ... write data failed`: the amplifier driver cannot write to the DSP. Not in the 6.6 log. Sound itself was not tried |
| Root | `su` is missing. Likely the KernelSU module in `init_boot` is the one for 6.6 |
| `prng_seeder` | See below |
| v2 to v6 | Which fix ended the early hang was never isolated |
| Performance modules | `fpsgo`, `game`, `pgboost` and others are left out |

### prng_seeder

It opens `/dev/hw_random` once, about 7 s after power on, finds nothing and hangs for good:

```
prng_seeder: Hanging forever because setup failed: Timed out opening hwrng /dev/hw_random
```

- Present in every 6.18 log we kept. Absent from the 6.6 log we kept. An older note of ours says 6.6.166 prints it too; that log is gone.
- The random number generator itself works.
- The build that boots restarts the process (test code). Whether Android boots without that is **not known**.
- Why the node comes late is not known.

## Before a release

- Leave out everything in `debug/`.
- `aee_exception_reboot` was disabled in `mrdump_panic.c` for debugging. Turn it back on.
- Decide about `sched_proxy_exec=0`.
- Compile and try `afs_common_utils` (`3e0f1b02977f` of the vendor modules). It was not compiled.

## Known bugs with a reference, not ported

"X6871" is `ramabondanp/alps-kernel_device_modules`, mostly branch `x6871-android18-7.3`.

| Area | Reference |
|---|---|
| Mali r49p1: three workers created with `kthread_create_worker` | same class as `cfc240a8d2a6` |
| `met`: two pm_qos probes with an old prototype, only when MET profiles | X6871 vendor modules `d500e72bea0b` |
| mtk-aie: NULL `fh` in ioctl handlers | same class as `44e96e67b9b0` |
| i2c | X6871 `3140c1056770` |
| rtc | X6871 `01c9b00bcb13` |
| eccci | X6871 `4f846092acbb` |
| tcpc | X6871 `4d54fff51968` |
| mtu3 | X6871 `4a97f9763bc8`, `f7f14007b678` |
| scpsys: domains stay on, costs battery | X6871 `b8b4fa8220d7` |
| MML: register bank mapped several times | rodin `65844fbb4cfb` |
| `cpu_isolate`: wrong check of `snprintf()`, only a false message | rodin `9b211652577b` |
| `ffa_v11`: unwinding after a failed setup | rodin `e868ae7d4e53` |
