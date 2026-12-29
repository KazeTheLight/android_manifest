#!/system/bin/sh
# runs as init with the userland of the recovery
export PATH=/fake:/system/bin LD_LIBRARY_PATH=/system/lib64; mkdir -p /dev/block/by-name /dev/block/mapper /dev/loops /z; mknod /dev/device-mapper c 10 236; n=0; while [ $n -lt 8 ]; do mknod /dev/block/loop$n b 7 $((n*8)); n=$((n+1)); done
i=0; while [ ! -e /sys/block/sda ] && [ $i -lt 40 ]; do sleep 1; i=$((i+1)); done; sleep 1
for u in /sys/block/sda/sda*/uevent; do d=$(dirname $u); k=$(basename $d); nm=$(sed -n 's/^PARTNAME=//p' $u); mknod /dev/block/$k b $(tr : ' ' < $d/dev); ln -s /dev/block/$k /dev/block/by-name/$nm; done; ls /dev/block/by-name | tr '\n' ' '; echo
mount -t ext4 -o ro /dev/block/by-name/zips /z || echo "@@ zips gagal"
BN=/dev/block/by-name; P="boot_a init_boot_a vendor_boot_a"; /z/lpmap $BN/super 0 vendor_dlkm_a map | tail -n 1; cp /z/lpmap /tmp/lp; 
sums(){ for p in $P; do sha256sum < $BN/$p | cut -c1-16; done; for p in vendor_dlkm_a system_dlkm_a; do /tmp/lp $BN/super 0 $p map > /tmp/m; sha256sum < $(sed -n 's/^device //p' /tmp/m) | cut -c1-16; done; }
run(){ export F_DEV=klee F_BUILD=1797433765 F_ZYG= ; [ -n "$3" ] && eval "$3"; echo "@@ === $1"; T0=$(date +%s); unzip -p /z/$2 META-INF/com/google/android/update-binary > /tmp/update-binary; chmod 755 /tmp/update-binary; /tmp/update-binary 3 1 /z/$2 2>/dev/null | sed -n 's/^ui_print \(..*\)/   \1/p' > /tmp/o; echo "@@ lama $(($(date +%s)-T0)) dtk"; cat /tmp/o; [ -d /tmp/kone ] && echo "@@ sisa file di /tmp"; }
A=$(sums | tr '\n' ' '); echo "@@ awal $A"
n=0; for x in $A; do [ ${#x} = 16 ] && n=$((n+1)); done; E=$(printf "" | sha256sum | cut -c1-16); case "$n $A" in *$E*) n=0 ;; esac; [ $n = 5 ] || { echo "@@ TES TIDAK SAH: $n sidik terbaca"; echo o > /proc/sysrq-trigger; sleep 9; }
same(){ N=$(sums | tr '\n' ' '); if [ "$N" = "$A" ]; then echo "@@ TETAP $1"; else echo "@@ BERUBAH $1: $N"; fi; }
K=$(sed -n "s/.*bagian=\([0-9]\).*/\1/p" /proc/cmdline); if [ $K = 1 ]; then
run "HP lain" ok.zip F_DEV=rodin; same hp; run "ROM lain" ok.zip F_BUILD=1; same rom; run "dari Android" ok.zip F_ZYG=running; same android
run "file rusak" rusak.zip; same rusak; run "partisi kekecilan" besar.zip; same besar
fi; if [ $K = 2 ]; then
mkdir -p /tmp/mm; mount -t ext4 $BN/metadata /tmp/mm; echo x > /tmp/mm/ota/state; umount /tmp/mm; run "update belum selesai" ok.zip; same ota; mount -t ext4 $BN/metadata /tmp/mm; : > /tmp/mm/ota/state; umount /tmp/mm
r=$(readlink $BN/boot_a); losetup -r /dev/block/loop7 /z/boot-lama.img; ln -sf /dev/block/loop7 $BN/boot_a; run "gagal di tengah" siap.zip; ln -sf $r $BN/boot_a; same tengah
fi; if [ $K = 3 ]; then
run "NORMAL" ok.zip; N=$(sums | tr '\n' ' '); echo "@@ akhir $N"; for p in vendor_dlkm system_dlkm init_boot vendor_boot boot; do l=$(unzip -p /z/ok.zip kernel.conf | sed -n "s/^LEN_$p=//p"); w=$(unzip -p /z/ok.zip kernel.conf | sed -n "s/^SHA_$p=//p"); case $p in *dlkm) /tmp/lp $BN/super 0 ${p}_a map > /tmp/m; d=$(sed -n 's/^device //p' /tmp/m); mount -t erofs -o ro $d /mnt/system && { echo "@@ $p isi $(ls /mnt/system/lib/modules | wc -l) file, baca semua: $(cat /mnt/system/lib/modules/*.ko | sha256sum | cut -c1-16)"; umount /mnt/system; } ;; *) d=$BN/${p}_a ;; esac; [ "$(head -c $l $d | sha256sum | cut -c1-64)" = "$w" ] && echo "@@ COCOK $p" || echo "@@ SALAH $p"; done
run "DUA KALI" siap.zip; fi; echo "@@ SELESAI BAGIAN $K"; sync; echo o > /proc/sysrq-trigger; sleep 9
