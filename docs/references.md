# Other trees

| Tree | Why it helps |
|---|---|
| `Artecxyz/android_kernel_device_modules`, `bsp-rodin-c-oss` | rodin has the same MT6899 and runs 6.18. Also `kernel_common` and the vendor modules of the same owner. Checked up to 2026-12-27 |
| `ramabondanp/alps-kernel_device_modules`, `x6871-android17-6.18` | MediaTek drivers on 6.18, scheduler and APU fixes |
| the same, `x6871-android18-7.3` | Audit of MediaTek driver bugs that is not in the 6.18 branch |
| `vlxlxlv/kernel-skills` | Notes from a 6.18 port of MT6877 |

## Rules

- **Reference only.** Build from the tree of klee. A kernel for a sister phone, built on a foreign tree, left its data undecryptable and the phone hard to recover: the modules did not match its firmware and TEE.
- Drivers for the TEE, UFS, inline encryption, RPMB, key installation and GenieZone stay the ones of klee. Take only small fixes for a bug that is proven to be in them.
- Take a patch only when the bug is in the source of klee. Test with `git apply --check`, then read the code. Keep the original author.

## Looked at and not needed

| Patch | Why |
|---|---|
| rodin kernel `30751c2eddd4` (SELinux as in 6.6) | The policy of Halcyon 17 knows the permissions |
| rodin kernel `f1d21cd70ccd` (firmware paths) | Set on the command line |
| rodin `7011696c43d9` (wait for APU power) | Left out on purpose |
| rodin `d0c30290e5bd`, `11fa20b36c20` | Failed attempts at the audio hang, reverted there |
