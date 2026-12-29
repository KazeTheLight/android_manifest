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

## 6. Or flash from recovery with adb sideload

One small zip that holds all five images, for the recovery of the ROM. This works without fastboot once the partitions have the right size.

```sh
$T/sideload/build-tools.sh tools-arm64      # static arm64 buka, mkfs.erofs and lpmap. CI keeps them as "sideload-tools-arm64"
$T/sideload/rakit.sh ~/klee-work/t/pack out-7.4/root/kernelsu.ko stock tools-arm64 klee-7.4 out-images
cd out-images/p && python3 $T/sideload/make-zip.py ../klee-7.4-sideload.zip tools-arm64/buka ../padat "Linux 7.4" "with root" 1797433765 \
  boot=boot.img vendor_boot=vendor_boot.img vendor_dlkm=vendor_dlkm.img system_dlkm=system_dlkm.img init_boot=init_boot.img
```

Use absolute paths in the last command. `rakit.sh` assembles the images (steps 2 and 5), and `padat.py` puts the content of all of them
uncompressed into one `xz` stream. That makes 41 MB instead of 81 MB. On the phone `buka` and `mkfs.erofs` build the same images again;
`rakit.sh` checks with the same arm64 programs that all five come out byte for byte the same (`RAKIT 5 dari 5`).

The number is the build of the ROM on the phone: `adb shell getprop ro.build.version.incremental`. Take `boot`, `vendor_boot` and
`init_boot` from that same ROM.

In recovery choose **Apply update**, **Apply from ADB**, then `adb sideload klee-7.4-sideload.zip`. The zip is not signed by the ROM, so
answer **Yes** to "Install anyway?". Do not choose the factory data reset. The messages on the screen are in Indonesian.

What `update-binary` does:

1. Refuses another device, another ROM build, a running Android and an unfinished system update.
2. Builds the images again in memory, then checks the SHA-256 of every image and the size of every partition. Nothing is written before all of this has passed.
3. Copies the present kernel to memory, writes `vendor_dlkm`, `system_dlkm`, `init_boot`, `vendor_boot`, `boot`, and reads each one back.
4. Puts everything back if one of them cannot be written. If it says `TIDAK kembali` (not restored), do not start Android: use fastboot.

- It writes only to the active slot and never touches user data, `vbmeta` or the partition table in `super`.
- It cannot make a partition larger. If a `dlkm` image does not fit, flash that one in fastbootd once, or make the image smaller:
  `mkfs.erofs -zlz4hc,12 -C16384`. Keep the SELinux labels, owners and modes of the files.
- `lpmap` maps `vendor_dlkm` and `system_dlkm` when the recovery has not done so. It only reads the partition table.
- Make a second zip of a kernel that works, with its own `init_boot`, before you need it.

`sideload/test/tes.sh ZIP IMAGES KERNEL DATA` installs the zip in QEMU with the programs of the phone's own recovery: a normal
installation, the same one twice, a write error half way, a damaged file, a partition that is too small, the wrong device, the wrong ROM, a
running Android and an unfinished update. `DATA` comes from the phone and is not in this repository.

## Why the tests say `arm64.nomops`

`-cpu max` offers the MOPS instructions, and the kernel then uses them for `memset`. In QEMU 8.2.2 a long `memset` that is interrupted can
run past its end and clear memory that belongs to others, so any kernel panics now and then ("Insufficient stack space", stack at 0). Found
on 2026-12-30 with a write watchpoint. The Cortex-A725 of klee has no MOPS (its log never shows "Memory Copy and Memory Set instructions"),
so the tests turn it off.

## What the tests cannot show

QEMU has no display, touch, modem, Wi-Fi, camera or TEE, and it encrypts in software instead of in the UFS controller. A kernel that
passed every test here has shown noise on the real screen. Say "passed in QEMU", not "tested".
