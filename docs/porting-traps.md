# 6.6 to 6.18: compiles, then breaks

Each of these was met on klee. None gives a compiler error.

## A private header beside the one of the kernel

A driver in this tree may carry its own copy of a kernel header, and other modules may include the public one. When the kernel adds a field, the two disagree about the layout. Module versions do not catch it, because the exporter was built with its own copy.

Known case: `ffa_v11/arm_ffa.h` against `<linux/arm_ffa.h>`. A user of `ffa_v11.ko` must include `ffa_v11/arm_ffa.h`.

To check: compare the offsets in the machine code of both modules (`llvm-objdump -dr`).

## Tracepoint probes registered by name

`tracepoint_probe_register()` with a tracepoint found by name takes any function. If the prototype changed, KCFI stops the kernel when the event fires.

| Tracepoint | Change |
|---|---|
| `sched_process_exit` | new `bool group_dead` |
| `ufshcd_*` | `struct ufs_hba *` instead of the device name; `ufshcd_command` also the `scsi_device` |
| `pm_qos_update_request`, `pm_qos_update_target` | the probes in `met` do not match |

Run [tools/tpsrc.py](tools/tpsrc.py) and [tools/tpcek.py](tools/tpcek.py) on every build. They compare the type hash of each probe with the one the tracepoint expects.

## V4L2 ioctl handlers

The core passes NULL instead of the file handle. `fh_to_ctx(fh)` then gives a bogus pointer. Use `file_to_v4l2_fh(file)`. A driver that opens without a `v4l2_fh` is refused.

## Scheduler

- A sleeping fair task can stay on the runqueue (`se.sched_delayed`), and with proxy execution a blocked task can stay the donor. Both are still `TASK_ON_RQ_QUEUED`. Code that moves or counts tasks by hand must skip them.
- `sched_proxy_exec` is on by default. The test builds boot with `sched_proxy_exec=0`. Whether klee needs that was never isolated.

## The rest

| Change | Effect |
|---|---|
| SCMI vendor protocols need `vendor_id` | Protocol is not registered. The firmware of klee reports `mtk` |
| `register_sysctl()` uses the size of the table | The empty last entry makes the whole table fail |
| `kthread_create_worker()` does not wake the thread | Worker stays in state D until its first work. Use `kthread_run_worker()` |
| `dpcm_playback` / `dpcm_capture` became `playback_only` / `capture_only` | A link with both is refused, and the card with it |
| IOMMU users are attached while the IOMMU is probed | Registers written to a block without power are lost |
| `CONFIG_CFI_CLANG` became `CONFIG_CFI` | Makefiles that test the old name pick the wrong prebuilt object |
| kallsyms lengths can take two bytes | Decoders in crash dump code go wrong, for example with Rust symbols |

## Configuration

- `ASHMEM` depends on `RUST`. The MGK rules did not register the Rust toolchain, so both vanished without a message. `patches/mgk-rust.patch` fixes that. Halcyon 17 needs `/dev/ashmem`.
- **Check the configuration inside the built `Image`, not the defconfig.**
- `RUST` forces `CFI_ICALL_NORMALIZE_INTEGERS`. Prebuilt `.o_shipped` objects have the old hashes and cannot be used.
- Left out on purpose because they are or need prebuilt objects: `scheduler_ext`, `cpuqos_ext`, `eas_ext`, `mtk_em`, `task_turbo_v`, `fpsgo`, `game`. Also left out: `mkp`, `pgboost`.
