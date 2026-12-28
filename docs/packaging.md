# Packing and flashing

## What belongs together

`boot`, `vendor_boot`, `vendor_dlkm` and `system_dlkm` must come from the same build. `odm_dlkm` of klee is empty.

`init_boot` is not part of the kernel. Leave it alone; it may hold a root solution.

Never needed for a kernel test, and dangerous: `dtbo`, `vbmeta`, `super`, `persist`, `seccfg`, `nvram`, `lk`.

## Module lists

- The lists of the ROM name modules that this build does not have (`fpsgo`, `game`, `pgboost`, `mkp`, `eas_ext`, `cpuqos_ext`, `mtk_em`, `task_turbo_v`, `kheaders`, `diag`, `ptp_kvm`). Remove them from the lists.
- Needed in addition to the lists: `page_pool`, `pwrseq_core`, `crc_ccitt`.
- `zram` and `zsmalloc` must come from the kernel build (`mgk_64_k66_kernel_aarch64`). The `zsmalloc` in the customer modules is the old one and breaks zram. `mtk-socinfo`, `mtk-dvfsrc` and `rt5133-regulator` also exist twice.

## modules.dep and Android's modprobe

libmodprobe refuses a dependency that has no line of its own in `modules.dep`. `cfg80211` and `bluetooth` users in `vendor_dlkm` depend on `rfkill` and `bluetooth` in `system_dlkm`. Without lines for these two, exactly four modules were missing on the phone: `cfg80211`, `mac80211`, `wlan_drv_gen4m_6899`, `bt_drv_6899`.

`pack/mpsim.py` in `ci/pack-6.18` follows the rules of libmodprobe. It predicted those four, and with the two lines added all four load on the phone. Packing now stops when a listed module could not be loaded.

## Root

KernelSU works as a module in `init_boot`. Tried on the phone: KowSU 32805 with the module `android17-6.18-kg6`.

- **Choose `kg6`, not `kg5`.** `kg5` is for 6.18.32. It takes the current task from another register (`SP_EL0`, this kernel uses `TPIDRRO_EL0`) and has other offsets.
- `kg6` was compared with the same source built against this kernel: every type hash is equal, and the larger `task_struct` and LSM table of klee do not matter.
- The loader adapts the version of the module to the kernel, so a wrong module is loaded instead of refused.
- Patch the original `init_boot` of the ROM. When going back to 6.6, `init_boot` has to go back as well.

## Checks before flashing

1. No missing symbols and no CRC mismatch between the modules and the `Image`.
2. `mpsim.py` loads every module of every list.
3. The tracepoint checkers report nothing new.
4. The QEMU tests pass.
5. The images are not larger than the partitions, and the hashes of the copies match.

## Flashing

1. Back up. Battery at 50 % or more.
2. `vendor_dlkm` and `system_dlkm` in fastbootd, then `boot` and `vendor_boot` in the bootloader.
3. To go back: `boot` and `vendor_boot` of 6.6 in the bootloader, then both dlkm images in fastbootd.

- **If recovery offers "Factory data reset" while a test kernel is installed, do not take it.** Go back to 6.6 first. Never format data from a recovery that runs a test kernel.
- Do not switch slots during a test.
- The author of one 6.18 release for rodin warns that it damages units with 12 GB RAM for good. We could not check that. klee was only tested with 8 GB.
