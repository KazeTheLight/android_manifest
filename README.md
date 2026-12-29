# klee on Linux 7.3

Kernel for the POCO X8 Pro (klee, MediaTek MT6899) on Linux 7.3.11 with Android 17. This is the stable one.

| Where | What |
|---|---|
| [7.3/](7.3/README.md) | get the sources, build, pack, flash |
| [docs/porting-7.3.md](docs/porting-7.3.md) | what changed from 6.18, what it broke, what was measured |
| branch [`experimental-7.4`](https://github.com/KazeTheLight/android_manifest/tree/experimental-7.4) | Linux 7.4, and the tools for images and `adb sideload` |
| branch [`skills`](https://github.com/KazeTheLight/android_manifest/tree/skills) | the same knowledge as agent skills |

Credits: ramabondanp (first MediaTek drivers on 7.3), kylieeXD, Artecxyz, omajili-manbu (klee and rodin trees), Google, MediaTek, Xiaomi, and the
authors named in the commits.

Everything below, and the other files in [docs/](docs/README.md), is about **6.18**.

---

Klee Kernel Building
===========

Getting started
---------------

To get started with Android, you'll need to get familiar with [Source Control Tools](https://source.android.com/setup/develop).

To initialize your local repository using the Google kernel manifest, use a command like this:
```
repo init -u https://android.googlesource.com/kernel/manifest -b common-android17-6.18-2026-12 --depth=1 --no-repo-verify
```
Then use a command like this to clone the local manifest at the root of your local repository:
```
git clone https://github.com/xiaomi-klee-devs/android_manifest .repo/local_manifests -b kernel/bsp-klee-c-oss
```
Then to sync up:
```
repo sync --no-clone-bundle --no-tags -j"$(nproc --all)"
```

Building the kernel
-------------------
To build the GKI kernel image and the device kernel modules, use a command like this at the root of your local repository:
```
./kernel_device_modules-6.18/build.sh
```
Then every built artifacts are available at:
```
out/dist/
```

Notes on the 6.18 port
----------------------
What we learned about running Linux 6.18 on klee, what works, and what does not: [docs/](docs/README.md).
