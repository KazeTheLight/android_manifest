---
name: klee-hidden-breaks
description: Find faults that compile and load without an error but crash, hang or silently disable a feature after a kernel version jump on MediaTek phones (6.6 to 6.18 to 7.3 to 7.4). Use before the first flash of a ported kernel, or when a driver loads but its hardware does nothing.
---

# Breaks the compiler does not report

Go through this list after each version jump. Every item was a real fault on klee.

## Types and layouts

- **Private copies of kernel headers.** A driver that includes its own copy of a kernel struct keeps the old layout. Compare the
  offsets in both binaries, do not trust the source. The Xiaomi UFS core and the kernel disagree on `struct ufs_hba`
  (6.18: `host_sem` at 640 against 632), and `mitee.ko` read `vm_id` four bytes off.
- **Two drivers for one device.** If the kernel already registers a driver of the same name, the module's `driver_register`
  returns `-EBUSY` and the kernel's driver runs on the module's data. Rename the module's driver and make the kernel's one
  refuse a host that is not its own.
- **Header search order.** A private `trace/hooks/*.h` can hide the kernel's file of that name.

## KCFI and tracepoints

A probe with an old argument list crashes when the event first fires. Compare the KCFI hash stored in front of each probe with
the hash its `__traceiter_*` function checks, for every module, in every build. Found this way: `sched_process_exit`,
`hrtimer_expire_entry`, `binder_transaction`.

## Hooks that are gone

- A `register_trace_android_*` call under `#if 0`, or removed to make the build pass, turns a feature off without a word.
- List the hooks the modules use, list the `trace_android_*` calls in the kernel, and look at the difference.
- `android_rvh_find_energy_efficient_cpu` and `android_rvh_find_busiest_group` are gone since 6.18. MediaTek's task placement
  has to be called from `android_rvh_select_task_rq_fair` instead; otherwise it is built but never runs.
- Also look for `LINUX_VERSION_CODE <` gates that now leave a feature out.

## Passing for the wrong reason

- **Drivers that were skipped look like drivers that were built.** Count the MediaTek options in the module `.config` and the `.ko` files,
  and compare the list with `/proc/modules` of the running phone. The first 7.4 build had "no errors" and a dozen drivers.
- **Old `.ko` files.** Switching a module off does not delete the file it left behind. Remove the output directory before the final build.
- **A patch downloaded as `.patch`** breaks when the commit message itself contains a diff. Use `.diff`.
- **A lock that moved into the callee.** `select_fallback_rq()` takes the runqueue lock since 7.4. Old callers compile and dead-lock.

## Behaviour that changed

| Since | Change | What breaks |
|---|---|---|
| 6.18 | SCMI vendor protocols need a matching `vendor_id` | SSPM, tinysys SCMI |
| 6.18 | proxy execution is on, dequeue can be delayed | modules that move tasks between run queues by hand |
| 6.18 | `kthread_create_worker` returns a stopped worker | use `kthread_run_worker` |
| 7.x | `rproc_add()` attaches a detached processor from a worker | drivers that change `rproc->state` right after it; call `rproc_boot()` in probe |
| 7.x | `GPIO_SHARED` puts a proxy on GPIOs used by two nodes | panel probe defers for ever |
| 7.x | `IRQF_ONESHOT` without a thread function warns | parity and error flag drivers |
| 7.x | `EXTRA_CFLAGS` is ignored | defines and include paths vanish; use `ccflags-y` |
| 7.x | `strncpy` is gone | use `strscpy_pad` or a checked replacement |
| 7.3 | the kernel's xhci sideband structure uses `udev` | USB audio offload |
| 7.4 | the MediaTek timer is built in | `timer-mediatek.ko` stops init: remove it from every module list |
| 7.4 | `Scsi_Host.host_lock` is a member | every UFS and SCSI user takes its address |
| 7.4 | `gpio_set_value_cansleep` is gone | `gpiod_set_raw_value_cansleep(gpio_to_desc(n), v)` |
| 7.4 | no FUSE BPF | Android falls back to FUSE passthrough by itself |

## Load order

The display driver needs its clocks, power domains, IOMMU and bandwidth provider before it probes, and it asks for bandwidth only once.
Loading modules in parallel (`androidboot.load_modules_parallel`) breaks that order: noise on the screen during the boot animation, and
not a line in QEMU. Keep the order of `modules.load`.

## A driver is loaded but its hardware is dead

Check in this order: is it bound (`/sys/bus/*/devices/*/driver`), are its interrupts counting (`/proc/interrupts`), did it
register its children (for a remote processor, `/sys/bus/rpmsg/devices`), and is `waiting_for_supplier` set. An interrupt
count of zero since boot means the hardware was never started, whatever the driver says.
