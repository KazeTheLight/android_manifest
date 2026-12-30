#!/bin/bash
# Build the 7.4 kernel, the klee device modules and the vendor modules.
# Run it from the top of the tree:  .repo/manifests/7.4/build.sh [kernel|device|vendor|dtb]
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
TOP=$PWD
KERNEL=$TOP/kernel-7.4
DM=$TOP/kernel_device_modules-7.4
VENDOR=vendor/mediatek/kernel_modules
OUT=${OUT:-$TOP/out-7.4}
JOBS=${JOBS:-$(nproc)}
LLVM_VER=llvm-23.1.8-rust-1.100.1-x86_64
LLVM_SHA=92b35c974e4c019b867cecf157789bf8b36d64ab593d66621ab3ef0599e16d56
TC=$TOP/prebuilts/$LLVM_VER
STEP=${1:-all}

die() { echo "error: $*" >&2; exit 1; }
say() { echo "[$(date +%H:%M:%S)] $*"; }
for d in "$KERNEL" "$DM" "$TOP/$VENDOR"; do [ -d "$d" ] || die "$d is missing, run repo sync first"; done
mkdir -p "$OUT"/{kernel,modules,device,vendor-modules,log,vendor}
# The vendor Makefiles look for each other in $(OUT_DIR)/../vendor/mediatek.
ln -sfn "$TOP/vendor/mediatek" "$OUT/vendor/mediatek"

if [ ! -x "$TC/bin/clang" ]; then
	say "fetching $LLVM_VER"
	curl -fsSL -o "$OUT/tc.tar.xz" "https://mirrors.edge.kernel.org/pub/tools/llvm/rust/files/$LLVM_VER.tar.xz"
	echo "$LLVM_SHA  $OUT/tc.tar.xz" | sha256sum -c --quiet || die "toolchain checksum"
	mkdir -p "$TOP/prebuilts" && tar xJf "$OUT/tc.tar.xz" --no-same-owner -C "$TOP/prebuilts" && rm "$OUT/tc.tar.xz"
fi
export PATH=$TC/bin:$OUT/tools/bin:$PATH LIBCLANG_PATH=$TC/lib
if [ ! -x "$OUT/tools/bin/bindgen" ]; then
	say "building bindgen"
	CARGO_HOME=$OUT/tools/cargo cargo install -q --locked bindgen-cli --version 0.72.1 --root "$OUT/tools"
fi
PAHOLE=$(ls "$TOP"/prebuilts/kernel-build-tools/linux*/bin/pahole 2>/dev/null | head -1)
[ -n "$PAHOLE" ] || die "pahole is missing"

# With ccache installed, files that did not change are not compiled again. CCACHE=0 turns it off.
# It runs under the name clang, so that make, Kconfig and the vendor Makefiles see the same CC as without it.
rm -rf "$OUT/tools/ccache"
if [ "${CCACHE:-1}" != 0 ] && command -v ccache > /dev/null; then
	mkdir -p "$OUT/tools/ccache" && ln -s "$(command -v ccache)" "$OUT/tools/ccache/clang"
	export PATH=$OUT/tools/ccache:$PATH CCACHE_COMPILERCHECK=string:$LLVM_SHA CCACHE_MAXSIZE=${CCACHE_MAXSIZE:-4G}
	say "using $(ccache --version | head -1)"
fi

export TZ=UTC KBUILD_BUILD_VERSION=1
export ARCH=arm64 LC_ALL=C KCFLAGS=-D__ANDROID_COMMON_KERNEL__ KBUILD_GENDWARFKSYMS_STABLE=1
export RUSTC_FORCE_RUSTC_VERSION=rustc-android TARGET_BUILD_VARIANT=user
VARS=(LLVM=1 PAHOLE="$PAHOLE")

fail() { grep -E "error:|error\[|ERROR|undefined!" "$1" | sort -u | head -20 >&2; die "see $1"; }

kmake() { GIT_DIR=/nonexistent make -C "$KERNEL" O="$OUT/kernel" -j"$JOBS" "${VARS[@]}" "$@"; }

# The variables that the MediaTek module build expects.
mmake() {
	DEVICE_MODULES_DIR=kernel_device_modules-7.4 DEVICE_MODULES_REL_DIR=../kernel_device_modules-7.4 \
	KCONFIG_EXT_PREFIX=$DM/ GIT_DIR=/nonexistent make -C "$KERNEL" O="$OUT/modules" -j"$JOBS" "${VARS[@]}" \
		DEVICE_MODULES_PATH="$DM" DEVCIE_MODULES_INCLUDE="-I$DM/include" \
		KERNELRELEASE="$(cat "$OUT/kernel/include/config/kernel.release")" "$@"
}

build_kernel() {
	say "kernel"
	cp "$KERNEL/arch/arm64/configs/gki_defconfig" "$OUT/kernel/.config"
	echo "CONFIG_LOCALVERSION=\"${LOCALVERSION_NAME--K-One-Kernel}\"" >> "$OUT/kernel/.config"
	# Google's profile of app launches moves the hot code together. It covers the common kernel, not the device modules. AFDO=0 builds without it.
	local afdo=$KERNEL/gki/aarch64/afdo/kernel.afdo
	if [ "${AFDO:-1}" != 0 ] && [ -f "$afdo" ]; then
		echo "CONFIG_AUTOFDO_CLANG=y" >> "$OUT/kernel/.config"; VARS+=(CLANG_AUTOFDO_PROFILE="$afdo"); say "using $(basename "$afdo")"
	fi
	kmake -s olddefconfig
	grep -q '^CONFIG_ASHMEM_RUST=y' "$OUT/kernel/.config" || die "ashmem is off, Rust was not found"
	kmake Image Image.lz4 modules > "$OUT/log/kernel.log" 2>&1 || fail "$OUT/log/kernel.log"
}

build_device() {
	local cfg=$DM/kernel/configs log=$OUT/log
	say "device modules"
	mkdir -p "$OUT/modules/arch/arm64/configs" "$OUT/modules/certs"
	(cd "$OUT" && KCONFIG_CONFIG=modules/.config "$KERNEL/scripts/kconfig/merge_config.sh" -m -r \
		"$KERNEL/arch/arm64/configs/gki_defconfig" "$DM/arch/arm64/configs/mgk_64_k66_defconfig" \
		"$cfg/klee.config" "$cfg/sign.config" "$cfg/klee_73.config") > "$log/config.log" 2>&1
	cp "$cfg/mtk_signing_key.x509" "$OUT/modules/certs/signing_key.x509"
	mmake -s olddefconfig
	# Without Kconfig.ext in the kernel nearly every driver is skipped, and nothing fails
	[ "$(grep -cE "^CONFIG_(MTK|MEDIATEK)_|MEDIATEK" "$OUT/modules/.config")" -gt 200 ] || die "the options of the device modules were not read"
	awk '$3=="vmlinux"' "$OUT/kernel/Module.symvers" > "$OUT/modules/vmlinux.symvers"
	ln -sfn "$OUT/kernel/vmlinux" "$OUT/modules/vmlinux"
	mmake modules_prepare > "$log/prepare.log" 2>&1 || fail "$log/prepare.log"
	mmake KBUILD_MIXED_TREE="$OUT/kernel" modules > "$log/in-tree.log" 2>&1 || fail "$log/in-tree.log"
	cat "$OUT/modules/vmlinux.symvers" "$OUT/modules/modules-only.symvers" > "$OUT/modules/Module.symvers"
	mmake M="$DM" MO="$OUT/device" modules > "$log/device.log" 2>&1 || fail "$log/device.log"
}

# One package after the other: each needs the symbols of the ones before it.
build_vendor() {
	local sym=$OUT/device/Module.symvers p log dir
	say "vendor modules"
	while read -r p; do
		log=$OUT/log/vendor-${p//\//_}.log; mkdir -p "$OUT/vendor-modules/$p"
		if grep -qE '^modules\b|^include .*/Makefile$' "$VENDOR/$p/Makefile" 2>/dev/null; then dir=$VENDOR/$p; else dir=$KERNEL; fi
		DEVICE_MODULES_DIR=kernel_device_modules-7.4 DEVICE_MODULES_REL_DIR=../kernel_device_modules-7.4 \
		KCONFIG_EXT_PREFIX=$DM/ GIT_DIR=/nonexistent EXTRA_SYMBOLS="$sym" KBUILD_EXTRA_SYMBOLS="$sym" \
		make -C "$dir" KERNEL_SRC="$KERNEL" O="$OUT/modules" OUT_DIR="$OUT/modules" M="../$VENDOR/$p" MO="$OUT/vendor-modules/$p" \
			"${VARS[@]}" DEVICE_MODULES_PATH="$DM" DEVCIE_MODULES_INCLUDE="-I$DM/include" -j"$JOBS" modules > "$log" 2>&1 || fail "$log"
		if [ -f "$OUT/vendor-modules/$p/Module.symvers" ]; then
			cp "$OUT/vendor-modules/$p/Module.symvers" "$VENDOR/$p/"; sym="$sym $OUT/vendor-modules/$p/Module.symvers"
		fi
	done < "$HERE/vendor-modules.txt"
}

# The device trees of klee: the dtb of vendor_boot and the one that the bootloader takes from the dtbo partition.
build_dtb() {
	local t=../kernel_device_modules-7.4/arch/arm64/boot/dts d; say "device trees"
	mkdir -p "$OUT/dtb"; mmake dtstree="$t" mediatek/xiaomi_mt6899_common.dtb mediatek/klee.dtb > "$OUT/log/dtb.log" 2>&1 || fail "$OUT/log/dtb.log"
	for d in xiaomi_mt6899_common klee; do cp "$OUT/modules/$t/mediatek/$d.dtb" "$OUT/dtb/"; done
}

case $STEP in
all) build_kernel; build_device; build_vendor ;;
kernel|device|vendor|dtb) "build_$STEP" ;;
*) die "unknown step $STEP" ;;
esac
say "done: $(find "$OUT"/{kernel,modules,device,vendor-modules} -name '*.ko' | wc -l) modules, image in $OUT/kernel/arch/arm64/boot"
