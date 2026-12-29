# Build klee on Linux 7.4

Plain make, no Bazel. About 20 minutes with 8 cores, and 60 GB of disk.

## 1. Get the sources

```sh
mkdir klee && cd klee
repo init -u https://github.com/KazeTheLight/android_manifest -b experimental-7.4 -m 7.4/default.xml --depth=1
repo sync --no-clone-bundle --no-tags
```

## 2. Install the packages (Ubuntu 24.04)

```sh
sudo apt install bc bison flex build-essential cargo libdw-dev libelf-dev libssl-dev lz4 xz-utils zlib1g-dev zstd cpio rsync kmod
```

## 3. Build

```sh
.repo/manifests/7.4/build.sh
```

This downloads LLVM 23.1.8 with Rust 1.100.1 from kernel.org and checks its checksum. The results are in `out-7.4/`.

| Command | Builds |
|---|---|
| `build.sh kernel` | `Image` and the modules of the common kernel |
| `build.sh device` | the klee and MediaTek drivers |
| `build.sh vendor` | Wi-Fi, Bluetooth, GPS, GPU and camera, one package after the other |

`LOCALVERSION_NAME=-mine build.sh` changes the name of the release. All parts must be built with the same one.

Install `ccache` to make the next builds faster: files that did not change are not compiled again. The first build still takes the full time. `CCACHE=0 build.sh` builds without it.

## Is the build complete?

- `build.sh` stops at the first part that fails. The logs are in `out-7.4/log/`.
- A full build has **796** modules. Far fewer means that the options of the device modules were not read.
- Delete `out-7.4/` after a driver is removed or renamed. An old `.ko` stays there and would be packed.

Next: [make images and test them](../docs/packaging.md).
