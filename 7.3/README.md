# Build klee on Linux 7.3

`android18-7.3-lts` with Linux 7.3.11, the klee device modules and the MediaTek vendor modules. Plain make, no Bazel. The Bazel steps of
6.18 do not apply here.

## 1. Get the sources

```sh
mkdir klee && cd klee
repo init -u https://github.com/KazeTheLight/android_manifest -b experimental-7.3 -m 7.3/default.xml --depth=1
repo sync --no-clone-bundle --no-tags
```

These are the sources of the version called v6. The cleaned-up commits, without the hang recorder, are in the branches `pr/klee-7.3` and were
merged into `lineage-25.0` of `xiaomi-klee-devs`.

## 2. Install the packages (Ubuntu 24.04)

```sh
sudo apt install bc bison flex build-essential cargo libdw-dev libelf-dev libssl-dev lz4 xz-utils zlib1g-dev zstd cpio rsync kmod
```

## 3. Build

```sh
.repo/manifests/7.3/build.sh
```

This downloads LLVM 23.1.8 with Rust 1.100.1 from kernel.org and checks its checksum. `build.sh kernel`, `build.sh device` and
`build.sh vendor` build one part, in this order. The results are in `out-7.3/`, the logs in `out-7.3/log/`.

- The script stops at the first part that fails. Do not pack after an error: old `.ko` files stay in `out-7.3/`.
- `zram` and `zsmalloc` exist twice. Take the ones of the common kernel.
- Kernel, device modules and vendor modules belong together. Flash them together too.

## 4. Pack, test, flash

| Step | Where |
|---|---|
| Pack and run the QEMU tests | branch [`ci/qemu-7.3`](https://github.com/KazeTheLight/android_manifest/tree/ci/qemu-7.3) |
| Make the images, flash, go back | [packaging.md](https://github.com/KazeTheLight/android_manifest/blob/experimental-7.4/docs/packaging.md) of 7.4, the same steps |
| Zip for `adb sideload` | [tools/sideload](https://github.com/KazeTheLight/android_manifest/tree/experimental-7.4/tools/sideload), works for any version |
| Root module | build one for this kernel, see the skill `klee-root-lkm` on the branch [`skills`](https://github.com/KazeTheLight/android_manifest/tree/skills) |

What was changed for 7.3 and why: [docs/porting-7.3.md](../docs/porting-7.3.md).
