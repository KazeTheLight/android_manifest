# Pack, test, flash

Run everything from the top of the tree, after `7.4/build.sh`. `T=.repo/manifests/tools`

## 1. Pack and test

```sh
$T/test.sh all
```

| Test | Shows |
|---|---|
| `pack` | no missing symbols, KCFI types match, every module list loads under the rules of Android's libmodprobe, partitions are not too large |
| `base` | boot, Rust binder, ashmem, zram |
| `modules` | every module is loaded. 35 are refused in QEMU for want of hardware. A **new** name in that list is a fault |
| `recovery`, `fastbootd` | the hang recorder stays quiet there |
| `panic`, `oops`, `lock`, `konsol`, `hang` | the phone restarts into recovery by itself and keeps the log |
| `data` | an encrypted `/data` opens and can be written, and the kernel can still read it later |

`test.sh data <Image of the old kernel>` also checks the way back: the old kernel must read what the new one wrote.

The packed modules and the `Image` are in `~/klee-work/t/pack/out`.

## 2. Make the images

You need `boot.img`, `vendor_boot.img` and the unpatched `init_boot.img` of the ROM **that is on the phone** (from its OTA package).
Python needs the module `lz4`.

```sh
python3 $T/boot-image/assemble.py ~/klee-work/t/pack/out stock out-images klee-7.4
```

Only the kernel and the modules are replaced. Recovery, dtb, command line and bootconfig stay. The script reads the result back and compares.

## 3. Load the modules with the phone's own init

```sh
python3 $T/boot-image/first-stage.py out-images/klee-7.4-vendor_boot.img stock/init_boot.img first-stage
$T/boot-image/first-stage.sh out-7.4/kernel/arch/arm64/boot/Image first-stage
```

This is the test that catches a module list that stops init. busybox forgives mistakes that Android does not.

## 4. Flash

Back up your data first. In fastbootd, all of them together:

```sh
fastboot flash vendor_dlkm klee-7.4-vendor_dlkm.img
fastboot flash system_dlkm klee-7.4-system_dlkm.img
fastboot flash init_boot   stock/init_boot.img        # without root for the first boot
fastboot flash vendor_boot klee-7.4-vendor_boot.img
fastboot flash boot        klee-7.4-boot.img
fastboot reboot
```

- Have a full set of images of a working kernel ready, `init_boot` with its own root module included.
- Never flash `dtbo`, `vbmeta`, `super`, `persist`, `seccfg` or `nvram` for this.
- If Android offers a **factory data reset**, do not take it. Go back to the old kernel.
- From the bootloader only `boot`, `init_boot` and `vendor_boot` can be written. To go back: flash those three, start recovery, enter
  fastbootd, then flash both `dlkm` partitions.

## 5. Root, after the kernel has booted once

The module of another kernel version still loads and can cause a boot loop. Build one for this kernel:

```sh
$T/root/build.sh <commit of the manager app> <ksuinit>
python3 $T/boot-image/swap-root-module.py patched_init_boot.img out-7.4/root/kernelsu.ko init_boot-root-7.4.img
```

`ksuinit` is the file `/init` in an `init_boot` that the manager app patched. If the phone loops after this, flash the unpatched
`init_boot`: the kernel stays, root is gone.

## What the tests cannot show

QEMU has no display, touch, modem, Wi-Fi, camera or TEE, and it encrypts in software instead of in the UFS controller. A kernel that
passed every test here has shown noise on the real screen. Say "passed in QEMU", not "tested".
