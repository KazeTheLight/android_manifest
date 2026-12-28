---
name: klee-root-lkm
description: Build a KernelSU family module (kernelsu.ko) for a kernel version without an official build, test it in QEMU, and have the owner patch init_boot with it. Use when the manager offers no matching KMI, for example on Linux 7.3, or when root is lost or the phone does not boot after changing the kernel.
---

# Root module for a self-built kernel

For the owner's own unlocked phone.

## Which module fits

- The loader in `init_boot` adjusts the version string of the module and resolves its symbols itself, so a module for
  **another** kernel still loads. That can crash the phone at boot. Matching version numbers prove nothing.
- 6.18.65 on klee works with the `android17-6.18-kg6` module and not with `kg5`.
- For 7.3 there was no official module at the end of 2026: build it.
- The module belongs to one kernel build. Build it again whenever the kernel changes, and change `init_boot` whenever the
  phone goes to another kernel version.

## Build

Use the source revision of the installed manager app, so that the version numbers match.

```sh
CONFIG_KSU=m make -C kernel KDIR=<kernel out> ODIR=<output> CC=clang LLVM=1 ARCH=arm64 KBUILD_MODPOST_WARN=1
```

- Symbols such as `init_mm` or `path_umount` are reported as undefined. The loader resolves them, so a warning is right here.
- Empty the sections `__versions`, `__version_ext_crcs` and `__version_ext_names` with `llvm-objcopy --update-section`, then
  strip the debug data. Otherwise the kernel compares CRCs and refuses the module.
- Run `check_symbol <module> <vmlinux>`; it must return 0.
- Compare the KCFI hash of the `sys_enter` probe with the kernel's.
- Check that each symbol the source looks up by name exists in `System.map`, or belongs to another version or architecture.

## Test in QEMU

Use the real loader: put `ksuinit` as `/init`, the module as `/kernelsu.ko` and a test script as `/init.real` into the ramdisk.
`allow_shell=1` in `/ksu_config` allows uid 2000. Check that

1. the module loads without a warning and the system stays up,
2. uid 2000 is refused without `allow_shell`,
3. with it, `su` and the ioctl give uid 0.

## On the phone

1. In the manager: Install, "Select a file and patch", the **original** `init_boot` of the ROM, then "Use local LKM file".
2. Check the patched image, keep a copy, and flash it to the active slot.
3. Keep the original `init_boot` at hand: flashing it back removes root and is the way out of a boot loop.
