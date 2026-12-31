#!/bin/bash
# test.sh IMAGE_DIR : the dual boot in QEMU. IMAGE_DIR holds the kernel Image and, for the run with modules, the
# vendor_boot modules as the pack step lays them out (vb/). Needs tools/setup.sh and sudo (device nodes in the initrd).
#
# The phone is rebuilt in small: a disk with "super" (metadata, a stand-in for Android's system_a, the partition pmos),
# "userdata", a counter, and nvram, nvdata and protect1 for the lock; an initrd laid out like init_boot, with a stand-in for the root tool's init and for Android's;
# and the memory for the kernel log at the sizes of the phone. Every run starts cold, restarts warm, and ends when the stand-in for
# Android has come up a second time. Checked: who starts when, and which bytes of the disk changed.
set -e; HERE=$(cd "$(dirname "$0")" && pwd); art=$(realpath "$1"); W=${KLEE_WORK:-$HOME/klee-work}/dualboot; sudo rm -rf "$W"; mkdir -p "$W"; cd "$W"
img=$(find "$art" -name Image | head -n 1); [ -f "$img" ] || { echo "no Image in $art"; exit 1; }; X=aarch64-linux-gnu
printf '#include <unistd.h>\n#include <sys/syscall.h>\n#include <linux/reboot.h>\nint main(int c, char **v) { sync(); return syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2, LINUX_REBOOT_CMD_RESTART2, c > 1 ? v[1] : ""); }\n' > ulang.c
$X-gcc -static -Os -s -Wall -Werror -o ulang ulang.c	# "reboot WORD", as Android's init does it
$X-gcc -static -Os -s -Wall -Werror -o pilih "$HERE/pilih.c"; $X-gcc -static -Os -s -Wall -Werror -o kone-jaga "$HERE/jaga.c"; $X-gcc -static -O2 -s -o lpmap "$HERE/../sideload/lpmap.c"; ls -l pilih kone-jaga lpmap | awk '{print $5, $9}'

# --- the initrd, like init_boot on the phone: /init, the root tool's init, Android's init, and /pmos ---
mkdir -p rd/pmos/bin rd/dev rd/proc rd/sys rd/lib/modules
cp pilih rd/init; cp ulang rd/ulang; cp /opt/kt/busybox lpmap kone-jaga rd/pmos/; cp "$HERE/pmos-init" rd/pmos/init; chmod 755 rd/pmos/init
for a in $(cat /opt/kt/applets); do [ "$a" = busybox ] || ln -s ../busybox "rd/pmos/bin/$a"; done
echo 6 > rd/pmos/tunggu; echo 400 > rd/pmos/batas-modul; echo 45 > rd/pmos/jaga
sudo mknod rd/dev/console c 5 1; sudo mknod rd/dev/kmsg c 1 11; sudo mknod rd/dev/null c 1 3; sudo mknod rd/dev/urandom c 1 9
# the root tool's init does exactly this after loading its module
printf '#!/pmos/busybox sh\n/pmos/busybox rm /init\n/pmos/busybox ln -s init.real /init\nexec /init\n' > rd/init.ksu
cat > rd/init.real <<'I'
#!/pmos/busybox sh
# stands in for Android: counts its boots, restarts with "reboot pmos" once (if /minta is there), stops at the second boot
export PATH=/pmos/bin
k=BERSIH; [ -e /.kone-pilih ] && k=KOTOR-direktori; [ -e /proc/mounts ] && k=KOTOR-proc
mount -t proc p /proc; [ "$(grep -vc '^rootfs \|^p /proc ' /proc/mounts)" = 0 ] || k="KOTOR-$(tr '\n' ';' < /proc/mounts)"
mount -t sysfs s /sys; mount -t tmpfs d /dev; mknod /dev/console c 5 1; mknod /dev/null c 1 3; exec > /dev/console 2>&1
i=0; u=; while [ $i -lt 40 ]; do mdev -s; for e in /sys/class/block/*/uevent; do grep -qx PARTNAME=uji $e && u=/dev/$(sed -n 's/^DEVNAME=//p' $e); done; [ -n "$u" ] && break; sleep 1; i=$((i+1)); done
[ -b "$u" ] || { echo "@@ANDROID tidak menemukan disk: $(for b in /sys/block/sd*; do echo "${b##*/}:$(cat $b/queue/logical_block_size):$(cat $b/size)"; done | tr '\n' ' ') $(ls /sys/class/block | tr '\n' ' ')"; poweroff -f; sleep 60; }
n=$(dd if=$u bs=1 count=1 2>/dev/null); [ "$n" = 1 ] || n=0
echo "@@ANDROID $n $k"
if [ $n = 0 ]; then
  printf 1 | dd of=$u bs=1 count=1 conv=notrunc 2>/dev/null; sync
  [ -f /minta ] && { /ulang pmos; sleep 60; }
  # the same words earlier in the log, from anybody, are not a request: only the way the boot ended counts
  [ -f /minta-lama ] && { echo "reboot: Restarting system with command 'pmos'" > /dev/kmsg; i=0; while [ $i -lt 150 ]; do echo "<6>uji: baris lain $i ........................................................................" > /dev/kmsg; i=$((i+1)); done; }
  reboot -f; sleep 60
fi
# the lock of the other system must be gone: it lives in the kernel that ran then
printf 2 | dd of=$u bs=1 count=1 conv=notrunc 2>/dev/null && [ "$(dd if=$u bs=1 count=1 2>/dev/null)" = 2 ] && echo "@@ANDROID bisa-menulis"
echo "@@SELESAI"; poweroff -f; sleep 60
I
chmod 755 rd/init rd/init.ksu rd/init.real

# --- the root file system that stands in for postmarketOS ---
mkdir -p root/sbin root/bin root/dev root/proc root/sys root/tmp; cp /opt/kt/busybox root/bin/
for a in sh cat echo grep mount sync reboot tr ps sleep ls kill pidof dd sed mkdir umount; do ln -s busybox root/bin/$a; done
cat > root/sbin/init <<'I'
#!/bin/busybox sh
export PATH=/bin; exec > /dev/console 2>&1 < /dev/null
echo "@@PMOS rootfs pid=$$ akar=$(grep ' / ' /proc/mounts | tr '\n' ';')"
grep -qE "userdata| /data " /proc/mounts && echo "@@PMOS userdata TERPASANG"
case "$(cat /proc/cmdline)" in *uji=macet*) echo "@@PMOS macet, tidak pernah melapor"; while :; do sleep 100; done ;; esac
n=$(cat /boots 2>/dev/null); echo $((n + 1)) > /boots; sync; echo "@@PMOS tulis $(cat /boots) hang=$(ps | grep -c '[r]ecovery')"
kill -USR1 $(pidof kone-jaga) && echo "@@PMOS melapor hidup"; sleep 2
# the lock: every way to write to Android's storage must be refused
k=0; mkdir -p /mnt
for e in /sys/class/block/*/uevent; do n=$(sed -n 's/^DEVNAME=//p' $e); p=$(sed -n 's/^PARTNAME=//p' $e); case $n in dm-*|loop*|ram*) continue ;; esac
  if dd if=/dev/zero of=/dev/$n bs=4096 count=1 conv=notrunc 2>/dev/null; then echo "@@PMOS TEMBUS tulis $n $p"; else k=$((k + 1)); fi
  mount -t ext4 -o rw /dev/$n /mnt 2>/dev/null && { grep -q " /mnt ext4 rw" /proc/mounts && echo "@@PMOS TEMBUS mount $n $p"; umount /mnt; }
done; echo "@@PMOS terkunci $k pid_max=$(cat /proc/sys/kernel/pid_max)"
sleep 1; mount -o remount,ro /; sync; reboot -f; sleep 60
I
chmod 755 root/sbin/init; mke2fs -q -t ext4 -L pmos -d root rootfs.img 24M
head -c 8M /dev/urandom > sys.bin; head -c 8M /dev/urandom > data.bin
python3 "$HERE/mklp.py" super-baik.img 64 system_a:8:sys.bin pmos:24:rootfs.img > lp.txt; cat lp.txt
python3 "$HERE/mklp.py" super-tanpa.img 64 system_a:8:sys.bin > /dev/null
python3 "$HERE/mklp.py" super-kosong.img 64 system_a:8:sys.bin pmos:24 > /dev/null

# MiB: super 1..65, userdata 65..73, uji 73 (the counter), nvram 74, nvdata 75, protect1 76
disk() { truncate -s 80M "disk-$1.img"; python3 "$HERE/mkgpt.py" "disk-$1.img" 4096 super:1:64 userdata:65:8 uji:73:1 nvram:74:1 nvdata:75:1 protect1:76:1
  dd if="super-$2.img" of="disk-$1.img" bs=1M seek=1 conv=notrunc status=none; dd if=data.bin of="disk-$1.img" bs=1M seek=65 conv=notrunc status=none; dd if=sys.bin of="disk-$1.img" bs=1M seek=74 count=3 conv=notrunc status=none; }
sum() { dd if="disk-$1.img" bs=1M skip="$2" count="$3" status=none | sha256sum | cut -c1-16; }
sums() { echo "gpt=$(sum "$1" 0 1) meta=$(sum "$1" 1 1) system_a=$(sum "$1" 2 8) pmos=$(sum "$1" 10 24) sisa=$(sum "$1" 34 31) userdata=$(sum "$1" 65 8) imei=$(sum "$1" 74 3)"; }
CMD="arm64.nomops sched_proxy_exec=0 console=ttyAMA0 loglevel=7 printk.devkmsg=on panic=0 mem=1920M ramoops.mem_address=0xbe000000 ramoops.mem_size=0x410000 ramoops.console_size=0x200000 ramoops.pmsg_size=0x200000 ramoops.record_size=0x1000 ramoops.ftrace_size=0x1000"
run() {	# NAME SUPER FLAG... : FLAG is a file for the initrd (minta, minta-lama), "modul", jaga=SECONDS or cmd=WORD for the kernel
  local n=$1 s=$2 d="rd-$1" c= t0=$SECONDS; shift 2; sudo cp -a rd "$d"
  for f in "$@"; do case $f in
    modul) python3 - "$art/vb" "$d/lib/modules" "$HERE/../boot-image/not-in-qemu.txt" <<'P'
import sys, os, shutil
src, dst, skipf = sys.argv[1:4]; N = lambda x: os.path.basename(x).replace('.ko', '').replace('-', '_')
skip = {N(x) for x in open(skipf).read().split()} | {'log_store', 'aee_hangdet', 'scp', 'cpufreq_sugov_ext', 'mtk_lpm_dbg_common_v2'}
dep = {}
for l in open(src + '/modules.dep'):
    k, v = l.split(':'); dep[N(k)] = {N(x) for x in v.split()}
while True:
    a = {k for k, v in dep.items() if v & skip} - skip
    if not a: break
    skip |= a
load = [x for x in open(src + '/modules.load').read().split() if N(x) not in skip]
open(dst + '/modules.load', 'w').write('\n'.join(load) + '\n'); n = 0
for f in os.listdir(src):
    if f.endswith('.ko') and N(f) not in skip: shutil.copy(os.path.join(src, f), dst); n += 1
    elif f in ('modules.dep', 'modules.softdep'): shutil.copy(os.path.join(src, f), dst)
print('modul: di daftar', len(load), 'berkas', n, 'dilewati', len(skip))
P
      ;;
    jaga=*) echo "${f#jaga=}" | sudo tee "$d/pmos/jaga" > /dev/null ;;
    cmd=*) c=${f#cmd=} ;;
    *) sudo touch "$d/$f" ;; esac; done
  disk "$n" "$s"; sums "$n" > "awal-$n.txt"
  (cd "$d" && sudo find . | sudo cpio -o -H newc --quiet | gzip -1 > "../$d.gz")
  timeout 600 qemu-system-aarch64 -M virt,gic-version=3 -cpu max,pauth-impdef=on -accel tcg,thread=multi -smp 2 -m 2048 -nographic -kernel "$img" -initrd "$d.gz" \
    -device ufs,serial=klee,id=u0 -drive "file=disk-$n.img,format=raw,if=none,id=a" -device ufs-lu,drive=a,bus=u0,lun=0 -append "$CMD $c" < /dev/null > "log-$n.txt" 2>&1 || echo "qemu $n: rc $?" >> "log-$n.txt"
  sums "$n" > "akhir-$n.txt"; echo "run $n: finished after $((SECONDS - t0)) s, $(grep -ac '@@ANDROID [01]' "log-$n.txt") boots of Android"
}
run baik baik minta & run biasa baik & run tanpa tanpa minta & run kosong kosong minta & run lama baik minta-lama & run macet baik minta cmd=uji=macet &
[ -f "$art/vb/modules.load" ] && { run modul baik minta modul jaga=800 & } || echo "no vb/ in $art: the run with modules is skipped"
# ROOTFS=image : one more run, with a real root file system in the partition pmos (see tools/rootfs)
asli() { local pm s t0=$SECONDS; pm=$((($(stat -c %s "$ROOTFS") >> 20) + 1)); s=$((pm + 16))
  python3 "$HERE/mklp.py" super-asli.img $s system_a:8:sys.bin "pmos:$pm:$ROOTFS" > /dev/null; truncate -s $((s + 16))M disk-asli.img
  python3 "$HERE/mkgpt.py" disk-asli.img 4096 super:1:$s userdata:$((s + 1)):8 uji:$((s + 9)):1 nvram:$((s + 10)):1 nvdata:$((s + 11)):1 protect1:$((s + 12)):1
  dd if=super-asli.img of=disk-asli.img bs=1M seek=1 conv=notrunc,sparse status=none; dd if=data.bin of=disk-asli.img bs=1M seek=$((s + 1)) conv=notrunc status=none
  echo "userdata=$(dd if=disk-asli.img bs=1M skip=$((s + 1)) count=8 status=none | sha256sum | cut -c1-16)" > awal-asli.txt
  sudo cp -a rd rd-asli; sudo touch rd-asli/minta; echo 400 | sudo tee rd-asli/pmos/jaga > /dev/null; (cd rd-asli && sudo find . | sudo cpio -o -H newc --quiet | gzip -1 > ../rd-asli.gz)
  timeout 900 qemu-system-aarch64 -M virt,gic-version=3 -cpu max,pauth-impdef=on -accel tcg,thread=multi -smp 2 -m 2048 -nographic -kernel "$img" -initrd rd-asli.gz \
    -device ufs,serial=klee,id=u0 -drive file=disk-asli.img,format=raw,if=none,id=a -device ufs-lu,drive=a,bus=u0,lun=0 -append "$CMD kone.uji=1" < /dev/null > log-asli.txt 2>&1 || echo "qemu asli: rc $?" >> log-asli.txt
  echo "userdata=$(dd if=disk-asli.img bs=1M skip=$((s + 1)) count=8 status=none | sha256sum | cut -c1-16)" > akhir-asli.txt; echo "run asli: finished after $((SECONDS - t0)) s"; }
[ -f "$ROOTFS" ] && { asli & }
wait; python3 "$HERE/cek.py" "$W"
