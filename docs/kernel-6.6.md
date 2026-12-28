# K-One-Kernel 6.6.166

The stable kernel for daily use and the way back from every 6.18 test. Branch `bsp-klee-w-oss` of `android_kernel`, ThinLTO, only the `boot` partition. It runs with the modules of the ROM: 506 modules, no CRC mismatch and no missing symbol against `vendor_boot`, `vendor_dlkm` and `system_dlkm`.

## Staying compatible with the modules of the ROM

- **`pahole` must be installed** (`dwarves`, `libelf-dev`, `zlib1g-dev`). Without it BTF is off, the CRC of `module_layout` changes, and 226 modules refuse to load.
- **`UBSAN_TRAP` must be off.** With it `__ubsan_handle_out_of_bounds` disappears, and 110 modules need it.
- Compare `Module.symvers` with the modules of the ROM before packing.

## Notes

- The recovery of Halcyon cannot sideload a kernel zip. Flash `boot.img` with fastboot.
- The merge of 6.6.166 had one conflict, in `mm/migrate_device.c`. It needs a full clone.
- Pointless on this ROM: memcg patches (`cgroup_disable=memory`) and THP patches (`transparent_hugepage=never`).
- zram, zsmalloc, the scheduler extensions and the cpuidle governor are modules of the ROM. Patches to them in the `Image` have no effect.
- Mainline commits that apply cleanly and were not tried yet: `52732bb9abc9`, `c9a3019603b8`, `0c40bf47cf2d` (`fs/file.c`), `8a56f2660741` (signal), `ba591801a3df` (xarray). Avoid `0e02ca29a563` (`lib/sort`).
