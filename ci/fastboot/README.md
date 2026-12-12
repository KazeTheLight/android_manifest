# Klee 6.18 fastboot CI

This workflow is hosted in the `android_manifest` fork because that repo is
the entry point for the full BSP sync. It is intentionally gated:

1. Verify the pinned Repo launcher by full commit and SHA-256.
2. Init the AOSP kernel manifest at an immutable commit and sync with the
   full pinned overlay in `local-manifest.xml`. The overlay rewrites
   `klee-blobs` to `KazeTheLight`, extends the untouched AOSP projects to
   their superproject gitlink SHAs, and pins the klee projects to full SHAs;
   it does not use runtime superproject resolution or silently fall back to
   upstream branches. (The first run failed in Repo's explicit-superproject
   path, so the overlay now carries the pins directly.) One deliberate
   deviation: `prebuilts/clang/host/linux-x86` is pinned to a specific
   `main-kernel-2027` commit instead of the superproject gitlink (r596125),
   because the pinned klee `build/kernel` Kleaf loads
   `kleaf/python_toolchain_repository.bzl`, which does not exist at the
   superproject clang pin. Run 48880623366 passed sync and the revision gate,
   then failed Bazel analysis on exactly that load. The chosen commit
   contains that file and the `clang-r596125` toolchain directory.
3. Compare the resolved manifest and every project HEAD against
   `expected-projects.json`. Any missing, extra, moved, or dirty project fails.
4. Replay `./kernel_device_modules-6.18/build.sh` from the sync root and
   inventory `out/dist`. Note that upstream `build.sh` itself passes
   `--nokmi_symbol_list_violations_check`; a green dist from this CI must not
   be described as full KMI/ABI compliance.
5. Package fastboot partition images only if `config.json` is `ready: true`
   and the Halcyon template validates. Until then the package stage writes
   `fastboot-report.json` with `blocked_missing_template` and fails closed.

## Checkpoints

The workflow is split into two jobs:

- `build` — sync, gate, build, stage. On success it uploads `out/dist` as
  artifact `klee618-dist-<run_id>-<run_attempt>` (7-day retention).
- `package` — restores that artifact (or, with `mode=package_only`, one
  from a previous run given by `build_run_id`/`build_artifact`),
  normalizes it into `out/dist`, re-stages, packages, and signs. Packaging
  changes therefore do not require a rebuild: dispatch the workflow with
  `mode=package_only` and no other inputs to auto-select the newest
  `klee618-dist-*` artifact (falling back to the newest `kernel-*` zip
  artifact, ultimately the first build `kernel-202612120421`), or pass
  `build_run_id`/`build_artifact` to pin a specific checkpoint (empty
  artifact name with a run id means the newest `klee618-dist-<run id>-*`).
  Re-running only the failed `package` job also reuses the same run's
  checkpoint.

## Template inputs still required

Do not guess these values. Fill them from a real Halcyon Android 17 device
tree / BoardConfig and stock template for klee: kernel page size, boot header
version, base/offsets, partition sizes, the AVB testkey algorithm and boot
rollback index, and the vendor bootconfig now come from the
maintainer-supplied klee BoardConfig. OS version/patch level (17.0.0 /
2026-11) and the vendor_boot header version (4) were read from stock
Halcyon images, as were the two vendor ramdisk fragments and the DTB in
`template/`; the stock `boot.img` carries no ramdisk (the generic ramdisk
lives in the separate `init_boot` partition), so `boot.ramdisk` is null
and CI packages that generic ramdisk as `init_boot.img` (header v4,
kernel empty) from `template/generic_ramdisk.cpio.lz4`. No `dtbo` image
is produced: klee `dtbo` is verified by the LK MediaTek cert chain and
must remain stock. The template ramdisk fragments are skeletons taken
from the known-good recovery package: at packaging time the platform
fragment is unpacked, its `lib/modules/*.ko` are replaced from
`out/dist` (duplicate basenames across the dist build/install trees are
resolved by vermagic, then install-tree preference; modules are
`--strip-debug`ped because dist carries unstripped build outputs), and
it is recompressed as legacy LZ4 with the prebuilt
`lz4` from the synced tree (`prebuilts/kernel-build-tools/.../bin/lz4`,
the same path LineageOS passes as `LZ4=`) or the CI runner's `lz4`;
the recovery fragment is used as-is. CI also builds an unsigned flat
`vendor_dlkm.img` (erofs) following the upstream flatten layout: the
stripped dist modules named in `template/modules.vendor_dlkm.txt`
(stock partition file set, minus protected GKI modules from
`template/protected_gki_modules.txt`) are staged under
`lib/modules/` with `lib/modules/modules.load` from
`template/modules.load.vendor_dlkm` (the exact stock load list,
trimmed against the vendor_boot ramdisk load list), depmod
artifacts (`modules.dep` rewritten to `/vendor/lib/modules/...`
paths, `modules.alias`,
`modules.softdep`) regenerated with `depmod`, and SELinux file
contexts applied when `mkfs.erofs` supports them; it is flashed
via fastbootd. The load list is the exact stock
`lib/modules/modules.load` extracted from the backup stock image,
every entry is checked against the staged files, and the vendor_boot
ramdisk load list plus vendor_dlkm load list are disjoint by design.
AVB signing now uses the pinned AOSP
testkey at packaging time (see below), so no template input remains
blocking and `ready` is true.

- kernel page size, boot header version, base and offsets, OS version and
  patch level;
- vendor_boot header version, board id or bootconfig, and the vendor ramdisk
  fragment table with files under `ci/fastboot/template/`;
- boot ramdisk file under the template directory (none for this GKI layout);
- partition sizes for `boot`, `vendor_boot`, and `init_boot`;
- AVB mode `signed` with `source: aosp-testkey`: `avbtool.py` and the AOSP
  test key are downloaded at packaging time from a pinned `external/avb`
  commit, SHA-256-verified, and `boot` gets a standalone hash footer
  (`SHA256_RSA4096`). This matches how the stock Halcyon `boot.img`
  is signed (its vbmeta public key is the AOSP test key). Like the stock
  Halcyon images, only `boot` gets the RSA4096 signature; `vendor_boot`
  and `init_boot` get hash-only `NONE` footers (rollback location 0).
  Testkey-signed images are for unlocked/test setups
  only; a real signing key must never be committed to this public repo.

Even a packaged result would be a host-built candidate only. Device flashing
or rebooting still needs explicit approval, a recovery plan, and hash-bound
known-good stock images. Compile/package success does not prove recovery,
Android boot, or Halcyon compatibility.
