# klee on Linux 7.4

Kernel sources, build and tests for the POCO X8 Pro (klee, MediaTek MT6899) on Linux 7.4 with Android 17.

**State on 2026-12-29:** boots to Android with root on one phone. Display, touch, Wi-Fi, mobile data and camera came up, and
encrypted data opened. Sleep, battery, calls, GPS, NFC and long use are not tested yet. Keep a working kernel at hand.

| Where | What |
|---|---|
| [7.4/](7.4/README.md) | get the sources and build |
| [docs/packaging.md](docs/packaging.md) | make images, test them, flash them, go back |
| [docs/porting-7.4.md](docs/porting-7.4.md) | what changed from 7.3 to 7.4 and what it broke |
| [tools/](tools) | packing, binary checks, QEMU tests, root module, zip for adb sideload |
| branch [`skills`](https://github.com/KazeTheLight/android_manifest/tree/skills) | the same knowledge as agent skills, for any version |

Sources: `experimental-7.4` of
[android_kernel](https://github.com/KazeTheLight/android_kernel/tree/experimental-7.4),
[android_kernel_device_modules](https://github.com/KazeTheLight/android_kernel_device_modules/tree/experimental-7.4) and
[android_vendor_mediatek_kernel_modules](https://github.com/KazeTheLight/android_vendor_mediatek_kernel_modules/tree/experimental-7.4).

## Credits

- Rama Bondan Prakoso (ramabondanp): Linux 7.4 merged with the Android patches, and the first MediaTek drivers on it.
- kylieeXD, Artecxyz, omajili-manbu: the klee and rodin device trees this is built on.
- Google (Android common kernel), MediaTek, Xiaomi, and the authors of the patches, who are named in the commits.

No images, firmware or logs of a phone are in this repository.
