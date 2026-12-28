Klee on Linux 7.3
=================

Sources: `android18-7.3-lts` (7.3.6) with the klee device modules and the MediaTek vendor modules.
This tree is built with plain make. The Bazel build of 6.18 in the main README does not apply to it.

Sync
----
```
repo init -u https://github.com/xiaomi-klee-devs/android_manifest -b kernel/lineage-25.0 -m 7.3/default.xml --depth=1
repo sync --no-clone-bundle --no-tags
```

Build
-----
On Ubuntu 24.04, with
`bc bison flex build-essential cargo libdw-dev libelf-dev libssl-dev lz4 xz-utils zlib1g-dev zstd cpio rsync kmod`:
```
.repo/manifests/7.3/build.sh
```
It downloads LLVM 23.1.8 with Rust 1.100.1 from kernel.org and checks its checksum. One part alone:
`build.sh kernel`, `build.sh device` or `build.sh vendor`. The results are in `out-7.3/`.

Notes
-----
- Kernel, device modules and vendor modules belong together. Flash them together too.
- A module for KernelSU has to be built for this kernel. The ones for 6.18 do not fit.
- Some modules exist twice. `zram` and `zsmalloc` have to come from the common kernel.
