#!/bin/bash
# tes.sh ZIP IMAGES KERNEL DATA : install the zip with the userland of the recovery on a copy of the phone's partition table, 9 cases
#   IMAGES  directory with the five images the zip must give     KERNEL  Image that the recovery runs on
#   DATA    recovery.rd (ramdisk of the ROM's recovery), super-1M.bin (start of super) and lpmap. The first two come from the phone and are not in this repository.
set -e; Z=$(realpath "$1"); G=$(realpath "$2"); IMG=$(realpath "$3"); D=$(realpath "$4"); H=$(cd "$(dirname "$0")" && pwd); W=${WORK:-$HOME/klee-work/sideload}; rm -rf "$W"; mkdir -p "$W"; cd "$W"
cp "$Z" ok.zip; ln -s "$G" gambar; cp "$D"/{recovery.rd,super-1M.bin,lpmap} "$H"/{h.py,cek.py,init.c} .; chmod 755 lpmap; python3 h.py; rm -rf zd
lz4 -dcq recovery.rd > rd.cpio; mkdir -p rx/fake rx/z; cp "$H/uji.sh" rx/; cp "$H/getprop" rx/fake/; aarch64-linux-gnu-gcc -static -Os -o rx/uinit init.c; chmod -R 755 rx; (cd rx && find . -mindepth 1 | cpio -o -H newc --quiet) > rx.cpio
python3 -c "a=open('rd.cpio','rb').read(); a+=b'\\0'*(-len(a)%512); open('ird','wb').write(a+open('rx.cpio','rb').read())"; rm rd.cpio; mv disk.img asal.img; ls -lsh asal.img
one(){ k=$1; cp --sparse=always asal.img disk$k.img; timeout "$2" qemu-system-aarch64 -M virt,gic-version=3 -cpu max,pauth-impdef=on -smp 4 -m 4096 -nographic -no-reboot -kernel "$IMG" -initrd ird -device ufs,serial=k,id=u0 -drive file=disk$k.img,format=raw,if=none,id=a -device ufs-lu,drive=a,bus=u0,lun=0 -append "arm64.nomops sched_proxy_exec=0 console=ttyAMA0 loglevel=3 panic=-1 bagian=$k rdinit=/uinit" </dev/null > log$k.txt 2>&1 || true; python3 cek.py disk$k.img > cek$k.txt 2>&1; rm -f disk$k.img; }
one 3 5400 & (one 1 2700; one 2 2700) & wait
for k in 1 2 3; do echo "--- bagian $k"; tr -d '\r' < log$k.txt | grep -aE '^@@|^   |Oops|BUG:|WARNING:' ; cat cek$k.txt; done; rm -f asal.img
n(){ cat log?.txt | grep -ac "$1" || true; }
r="tetap $(n '^@@ TETAP') berubah $(n '^@@ BERUBAH') cocok $(n '^@@ COCOK') salah $(n '^@@ SALAH') selesai $(n 'SELESAI BAGIAN') pasang $(n '^   SELESAI: ') super $(cat cek?.txt | grep -c 'blok berubah 0$' || true)"; echo "RINGKAS $r"
[ "$r" = "tetap 7 berubah 0 cocok 5 salah 0 selesai 3 pasang 2 super 3" ] && echo "PASS sideload" || { echo "FAIL sideload"; exit 1; }
