export T=$HOME/k73/pre/llvm-23.1.8-rust-1.100.1-x86_64
export PATH=$T/bin:$HOME/k73/pre/bin:$PATH LIBCLANG_PATH=$T/lib
export ARCH=arm64 LC_ALL=C TZ=UTC KCFLAGS=-D__ANDROID_COMMON_KERNEL__ KBUILD_GENDWARFKSYMS_STABLE=1 RUSTC_FORCE_RUSTC_VERSION=rustc-android
export KBUILD_BUILD_USER=KazeTheLight KBUILD_BUILD_HOST=build-host KBUILD_BUILD_VERSION=1
PAHOLE=$(ls $HOME/k73/pre/kernel-build-tools/linux*/bin/pahole | head -1)
km(){ GIT_DIR=/nonexistent make -C $HOME/k73/k O=$HOME/k73/o -j8 LLVM=1 PAHOLE=$PAHOLE "$@"; }
# device modules: the make variables of the MGK build config
#dm export DEVICE_MODULES_DIR=kernel_device_modules-7.3 DEVICE_MODULES_REL_DIR=../klee-dm KCONFIG_EXT_PREFIX=$HOME/k73/klee-dm/
W=$HOME/k73; DM=$W/klee-dm
mk(){ DEVICE_MODULES_DIR=kernel_device_modules-7.3 DEVICE_MODULES_REL_DIR=../klee-dm KCONFIG_EXT_PREFIX=$DM/ GIT_DIR=/nonexistent make -C $W/k O=$W/m -j8 LLVM=1 PAHOLE=$PAHOLE DEVICE_MODULES_PATH=$DM DEVCIE_MODULES_INCLUDE="-I$DM/include" KERNELRELEASE=$(cat $W/o/include/config/kernel.release) "$@"; }
