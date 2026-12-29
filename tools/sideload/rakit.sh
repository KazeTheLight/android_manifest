#!/bin/bash
# rakit.sh PACK KO BASE TOOLS TAG OUT : the five images on top of a proven base, then the small payload, then back again with the arm64 tools
#   PACK   directory with w/ and out/ of tools/test.sh pack     KO    kernelsu.ko of the same build
#   BASE   boot.img vendor_boot.img init_boot.img that boot      TOOLS buka, mkfs.erofs (build-tools.sh) and lpmap, all static arm64
set -e; P=$(realpath "$1"); KO=$(realpath "$2"); D=$(realpath "$3"); T=$(realpath "$4"); TAG=$5; O=$6; H=$(cd "$(dirname "$0")" && pwd); B=${BOOT_IMAGE:-$H/../boot-image}
rm -rf "$O"; mkdir -p "$O/img" "$O/p"; O=$(realpath "$O"); cd "$B"; python3 -B assemble.py "$P/out" "$D" "$O/img" "$TAG"
python3 -B swap-root-module.py "$D/init_boot.img" "$KO" "$O/img/init_boot-kowsu.img"
cd "$O/p"; for p in boot vendor_boot vendor_dlkm system_dlkm; do ln "$O/img/$TAG-$p.img" $p.img; done; ln "$O/img/init_boot-kowsu.img" init_boot.img
for p in vendor_dlkm system_dlkm; do cp -a "$P/w/$p" x_$p; cp "$P/w/fc_$p" .; done
python3 "$H/padat.py" . ../padat "$T"
# go back with the arm64 tools, the same way as on the phone
cd ../padat; mkdir k; cp isi.xz resep k/; . ./erofs; cd k; qemu-aarch64-static "$T/buka" isi.xz resep; chmod 755 mkfs.erofs; cmp lpmap "$T/lpmap"
for p in vendor_dlkm system_dlkm; do eval "o=\$EROFS_$p"; qemu-aarch64-static ./mkfs.erofs $o --file-contexts=fc_$p $p.img x_$p >/dev/null; done
n=0; for p in boot vendor_boot init_boot vendor_dlkm system_dlkm; do cmp $p.img ../../p/$p.img && { echo "SAMA $p"; n=$((n+1)); }; done; cd ..; ls -l isi.xz; rm -rf k; echo "RAKIT $n dari 5"; [ $n = 5 ]
