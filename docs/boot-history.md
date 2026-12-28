# From "stuck at the logo" to a full boot

The test builds v1 to v11 each got further than the one before. Commits are in `android_kernel_device_modules`, branch `bsp-klee-c-oss`, unless noted.

| Build | What the phone did | Cause | Fix |
|---|---|---|---|
| v1 | Panic at 7.4 s in `sspm_plt_init` | SCMI core refuses vendor protocol 0x80 without a `vendor_id`, so `get_scmi_tinysys_info()` is NULL. Proven | `c701bf334ae3`, `1a5b0c014c07` |
| v2 to v6 | Hang at the logo, no adb | Not isolated. Several real bugs, see below | `d605039d3f49` and others |
| v7 | Hardware reset about 43 s after power on | Bus read of `0x1105000C` never answered. Proven | `b18ac911feaf` |
| v8 | The hang recorder fired, log lost | Reset through the watchdog. Proven | Reset through PSCI, see [debugging.md](debugging.md) |
| v9 | CFI panic at 9.7 s in `mbraink_sched_process_exit` | Tracepoint got a new argument. Proven | `2c4795e79ce1` |
| v10 | No crash, Android waits forever | KeyMint call into the TEE never returns. Likely the wrong FF-A receiver | `af4c0e4ed23f` |
| v11 | **Boots**, without Wi-Fi and Bluetooth | `modules.dep` without lines for `rfkill` and `bluetooth`. Proven | Packing, see [packaging.md](packaging.md) |
| v12 | **Boots, Wi-Fi and Bluetooth work** | | |

## The bus hang at 0x1105000C

That is `AUDIO_TOP_CON3`. `clk-disable-unused` walks the node `disable-unused-clk-audiosys@8f` and touches the audio ASRC gates while the audio 26M request is off. The bus access never completes and the watchdog resets the phone.

Proof: the bus tracker in `expdb` named the address. After the fix it was gone and `disable_unused` passed every clock. rodin has the same bug.

## The TEE hang

The last fix before the first boot, and the hardest to see.

What waited for what:

```
init -> vdc -> vold, keystore2 -> KeyMint HAL -> mitee.ko -> MiTEE
```

- The KeyMint session opened normally. Its first command, 72 (CONFIGURE), was never answered. `mitee_worker/0` stayed in the loop that asks the TEE to go on.
- On 6.6 the same command takes 9 ms.
- The FF-A bus on this platform is `ffa_v11.ko`, with its own copy of `arm_ffa.h`. `struct ffa_device` of `<linux/arm_ffa.h>` got a `properties` field in 6.18 that this copy does not have.
- `mitee.ko` was built with the 6.18 header, so it read `vm_id` at offset 8 while the bus stores it at offset 4. `vm_id` is the receiver of every memory share.

Proof of the bug: the offsets in the machine code of both modules. Proof of the fix: with it, shares go to partition `0x8001` and return 0. That this alone caused the hang is likely, not proven, because v11 also restarted `prng_seeder`.

`gz_main_mod.ko` had the same mistake in the other direction (`5dd388f460cd`).

## Real bugs fixed on the way

None of these is proven to have stopped a boot. All were found in the source of klee.

| Area | Problem | Commit |
|---|---|---|
| Scheduler | Vendor balancing moves tasks that are `sched_delayed` or blocked | `d605039d3f49`, `48471ba7b598` |
| Scheduler | `migrate_tasks()` spins with interrupts off | `6d762b152a5c` |
| task_turbo | Renice under the rwsem `wait_lock`, reverse lock order of proxy execution | `869bf221d265` |
| IOMMU | Setup of the APU IOMMU is lost because the APU is still off | `2a6810f6199c` |
| APU | Failed firmware boot reported as success, APU stays powered | `a82919b92c85`, `73d212d241ed` |
| Charger | `smart_chg` sized by the pointer, written past its end on every boot | `c33f2feed36f` |
| VCP | A firmware crash panics the kernel | `288eb0de3a4b` |
| Audio | 29 DAI links with both `playback_only` and `capture_only`: whole card refused | `280a34fbf058` |
| Video, JPEG, MML | ioctl handlers use a file handle that is now NULL | `00c1f99405b1`, `3169c97817fe`, `d83df1af2fd3` |
| Heaps | Buffer dump follows the private data of other exporters | `4ef5b6bb5f42` |

In `android_kernel`: `8b3ca17c28a6` (SELinux `firmware_load`), `baab2634f9df` (baseband_guard not counted in `MAX_LSM_COUNT`, so the bpf LSM got no slot).

## Suspects that were cleared

- **Trusty/GenieZone**: 6.6 loads the same modules.
- **RCU stall**: the recorder listed RCU threads as runnable, but they slept.
- **`can't request region` of mmlsys**: 6.6 prints the same ten lines.
- **Protected symbols** (Wi-Fi, Bluetooth): `CONFIG_MODULE_SIG_PROTECT_LIST` is empty and unsigned modules load. The cause was `modules.dep`, see [packaging.md](packaging.md).
- **Missing firmware**: the policy of Halcyon 17 has `firmware_load`, and `firmware_class.path` is set on the command line.
