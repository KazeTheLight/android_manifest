ShinkaiProject for klee with Linux 7.4
===========

POCO X8 Pro (klee). The ROM build also builds the kernel, its modules, `dtb` and `dtbo` from source:

| Part | Source |
|---|---|
| Kernel, device modules, vendor modules | `KazeTheLight/android_kernel*`, `android_vendor_mediatek_kernel_modules`, branch `rom/klee-7.4` |
| Build script and the hook for the ROM | `KazeTheLight/android_manifest`, branch `rom/klee-7.4`, folders `7.4/` and `rom/` |
| Device tree | `KazeTheLight/android_device_xiaomi_klee`, branch `shinkai-7.4` |
| Everything else | `xiaomi-klee-devs` |

Getting started
---------------
The host needs these packages for the kernel, besides those of Android:
```
sudo apt install build-essential bc bison flex libssl-dev libelf-dev zlib1g-dev rsync cpio lz4 openssl
```
The device tree is private, so git on the build machine must be signed in to an account that can read it:
```
gh auth login --hostname github.com --git-protocol https
gh auth setup-git
git ls-remote https://github.com/KazeTheLight/android_device_xiaomi_klee shinkai-7.4     # must print one line
```
```
repo init --depth=1 -u https://github.com/ShinkaiProject/shinkai_manifest.git -b heptakaideka-deuteros --git-lfs --no-repo-verify
git clone https://github.com/KazeTheLight/android_manifest .repo/local_manifests -b android/shinkai-7.4
repo sync --no-clone-bundle --no-tags -j"$(nproc --all)"
```

Building
--------
```
source build/envsetup.sh     # the first time this also fetches the kernel's compiler, about 1 GB
breakfast klee
m shinkai
```
Only the kernel: `m kernel`. Its log is `out/target/product/klee/obj/KERNEL_BAZEL_OUT/build.log`.

How it works
------------
- `vendor/lineage/build/tasks/kernel.mk` builds an external kernel platform by calling `kernel/platform/kernel-7.4/tools/bazel`.
  Ours is a small script. It runs the same `7.4/build.sh` that builds and tests this kernel outside the ROM, with the same compiler.
- The ROM build has no network and must not write to the sources, so the kernel is built in a copy below `out/`.
- `kernels/7.4/` in the device tree has the settings and the module lists. Delete its `include` line in `BoardConfig.mk` to go back to the
  older kernels, and take the kernel projects of `xiaomi-klee-devs` again.
- Do not add `timer-mediatek.ko` to a module list: it is part of this kernel, and loading it as a module stops init.
