#!/bin/bash
# build.sh KERNELSU_COMMIT [KSUINIT] : build kernelsu.ko for this 7.4 build and test it. Run from the top of the tree, after 7.4/build.sh.
#   KERNELSU_COMMIT  the revision of the manager app on the phone, so that both have the same version number
#   KSUINIT          /init from the owner's patched init_boot. Without it the module is built but not tested.
# For the owner's own unlocked phone. The module fits this one kernel build and no other.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); TOP=$PWD; OUT=${OUT:-$TOP/out-7.4}; O=$OUT/kernel; R=$OUT/root; REPO=${KSU_REPO:-https://github.com/KOWX712/KernelSU}; init=${2:+$(realpath "$2")}
TC=$(ls -d "$TOP"/prebuilts/llvm-*/bin | tail -1); export PATH=$TC:$PATH LIBCLANG_PATH=${TC%/bin}/lib ARCH=arm64 LC_ALL=C TZ=UTC KCFLAGS=-D__ANDROID_COMMON_KERNEL__ KBUILD_GENDWARFKSYMS_STABLE=1 RUSTC_FORCE_RUSTC_VERSION=rustc-android
PAHOLE=$(ls "$TOP"/prebuilts/kernel-build-tools/linux*/bin/pahole | head -1); mkdir -p "$R"
# The whole history is needed: the version number is the number of commits
[ -d "$R/src" ] || git clone -q "$REPO" "$R/src"; cd "$R/src"; git cat-file -e "$1^{commit}" 2>/dev/null || git fetch -q origin "$1"; git checkout -q -f "$1"; git log -1 --format='%h %s'
grep -q restart_before_recv kernel/infra/seccomp_cache.c || patch -p1 -s < "$HERE/seccomp-filter-7.4.patch"
rm -rf "$R/ko"; mkdir -p "$R/ko"
# The loader resolves the symbols itself, so undefined ones and a missing namespace import are only warnings here
KBUILD_MODPOST_WARN=1 CONFIG_KSU=m make -k CONFIG_MODULE_ALLOW_MISSING_NAMESPACE_IMPORTS=y -C kernel KDIR="$O" ODIR="$R/ko" CC=clang LLVM=1 PAHOLE="$PAHOLE" -j"$(nproc)" > "$R/build.log" 2>&1 || true
[ -f "$R/ko/kernelsu.ko" ] || { grep -E "error:" "$R/build.log" | head; exit 1; }
cp "$R/ko/kernelsu.ko" "$R/kernelsu.ko"; : > "$R/empty"
for s in __versions __version_ext_crcs __version_ext_names; do readelf -SW "$R/kernelsu.ko" | grep -q " $s " && llvm-objcopy --update-section $s="$R/empty" "$R/kernelsu.ko"; done; llvm-strip -d "$R/kernelsu.ko"
kernel/check_symbol "$R/kernelsu.ko" "$O/vmlinux"; modinfo "$R/kernelsu.ko" | grep vermagic; echo "module: $R/kernelsu.ko"
[ -n "$init" ] || { echo "not tested: no ksuinit given"; exit 0; }
[ -x /opt/kt/busybox ] || bash "$HERE/../setup.sh"; cd "$R"; clang --target=aarch64-linux-gnu -nostdlib -static -fuse-ld=lld -O1 -ffreestanding -fno-stack-protector -I"$(dirname "$(find src -path "*uapi*" -name app_profile.h | head -1)")" -Isrc/uapi -Isrc/kernel/include -I"$O/usr/include" -o probe "$HERE/probe.c"
rm -rf rd; mkdir -p rd/{bin,dev,proc,sys,tmp,data/adb,system/bin}; cp /opt/kt/busybox rd/bin/; while read -r x; do [ "$x" = busybox ] || ln -sf busybox "rd/bin/$x"; done < /opt/kt/applets; cp probe rd/bin/; cp probe rd/data/adb/ksud; cp /opt/kt/busybox rd/system/bin/sh; cp "$init" rd/init; cp kernelsu.ko rd/
cat > rd/init.real <<'I'
#!/bin/sh
export PATH=/bin
mount -t proc p /proc 2>/dev/null; mount -t sysfs s /sys 2>/dev/null; mount -t tmpfs t /dev 2>/dev/null; mknod /dev/console c 5 1; mknod /dev/null c 1 3; exec >/dev/console 2>&1
grep kernelsu /proc/modules; probe; i=0; while [ $i -lt 20 ]; do sh -c true; cat /proc/version >/dev/null; i=$((i+1)); done; echo "@@ALIVE"; sleep 3; poweroff -f
I
chmod -R 755 rd/init rd/init.real rd/bin/probe rd/data/adb rd/system
q(){ rm -f rd/ksu_config; [ $1 = allowed ] && printf 'allow_shell=1' > rd/ksu_config; (cd rd; find . | cpio -o -H newc --quiet | gzip -1 > ../rd.gz); timeout 90 qemu-system-aarch64 -M virt,gic-version=3 -cpu max,pauth-impdef=on -smp 4 -m 3072 -nographic -no-reboot -kernel "$O/arch/arm64/boot/Image" -initrd rd.gz -append "arm64.nomops sched_proxy_exec=0 console=ttyAMA0 loglevel=7 panic=-1" </dev/null > log-$1.txt 2>&1 || true; }
q allowed; q refused; bad=0; no(){ echo "FAIL $*"; bad=1; }
grep -aq "@@SU uid 0" log-allowed.txt || no "allowed uid got no root"; grep -aq "@@SU uid 0\|@@AFTER ioctl uid 0" log-refused.txt && no "uid without permission got root"
for m in allowed refused; do grep -aq "@@ALIVE" log-$m.txt || no "$m: system died"; grep -aE "WARNING:|BUG:|Oops|CFI failure|Unable to handle" log-$m.txt && no "$m: kernel complained"; done
[ $bad = 0 ] && echo "PASS root is given with permission and refused without"; exit $bad
