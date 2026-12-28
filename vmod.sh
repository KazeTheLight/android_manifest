# vendor modules, one package after the other. Output goes to mv/, so $(src) stays absolute.
cd ~/k73; . ./env.sh; t(){ echo "@@ $(date -u +%H:%M:%S) $*"; }; rm -f vmod.done; VR=vendor/mediatek/kernel_modules
[ -L $VR ] && rm $VR; mkdir -p $VR vlog mv; rsync -a --delete --exclude .git --exclude Module.symvers klee-vm/ $VR/
export DEVICE_MODULES_DIR=kernel_device_modules-7.3 DEVICE_MODULES_REL_DIR=../klee-dm KCONFIG_EXT_PREFIX=$DM/ TARGET_BUILD_VARIANT=user
sym=$W/md/Module.symvers; t vendor
one(){ p=$1; l=vlog/$(echo $p | tr / _).log; mkdir -p mv/$p; A="KERNEL_SRC=$W/k O=$W/m OUT_DIR=$W/m M=../$VR/$p MO=$W/mv/$p LLVM=1 PAHOLE=$PAHOLE DEVICE_MODULES_PATH=$DM"
  if grep -qE '^modules\b|^include .*/Makefile$' $VR/$p/Makefile 2>/dev/null; then D=$VR/$p; else D=k; fi
  GIT_DIR=/nonexistent EXTRA_SYMBOLS="$sym" KBUILD_EXTRA_SYMBOLS="$sym" make -k -C $D $A DEVCIE_MODULES_INCLUDE="-I$DM/include" -j8 modules > $l 2>&1; r=$?
  echo "$p rc=$r ko=$(find mv/$p -name '*.ko' | wc -l) err=$(grep -cE 'error:|ERROR|undefined!' $l)"
  if [ -f mv/$p/Module.symvers ]; then cp mv/$p/Module.symvers $VR/$p/; sym="$sym $W/mv/$p/Module.symvers"; fi; }
if [ -n "$1" ]; then for p in $(grep -vxFf $1 vpk.txt); do [ -f mv/$p/Module.symvers ] && sym="$sym $W/mv/$p/Module.symvers"; done; fi
for p in $(cat ${1:-vpk.txt}); do one $p; done
t selesai; touch vmod.done
