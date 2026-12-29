#!/bin/bash
# run.sh NEW_IMAGE [OLD_IMAGE] : can the kernel open an encrypted Android /data, and can the old kernel still read it afterwards?
# dm-default-key below f2fs with the mount options of the phone and fscrypt v2 keys, on the UFS device that QEMU emulates.
# The keys are test values. The encryption runs in software here, not in the UFS controller of the phone.
set -e; new=$(realpath "$1"); old=$(realpath "${2:-$1}"); cd "$(dirname "$0")"; W=${KLEE_WORK:-$HOME/klee-work}/encrypted-data; rm -rf "$W"; mkdir -p "$W"
aarch64-linux-gnu-gcc -static -O2 -o "$W/datatest" data.c; cd "$W"
mkdir -p rd/{bin,dev/mapper,proc,sys}; cp /opt/kt/busybox rd/bin/; for x in sh mount mknod cat poweroff dmesg grep sleep; do ln -s busybox rd/bin/$x; done; cp datatest rd/
# The two disks appear in random order, so choose them by size. Taking sda for granted made a good kernel fail.
cat > rd/init <<'I'
#!/bin/sh
export PATH=/bin
mount -t proc p /proc; mount -t sysfs s /sys; mknod /dev/null c 1 3; mknod /dev/console c 5 1 2>/dev/null; exec >/dev/console 2>&1
i=0; while [ ! -e /sys/block/sdb/dev ] && [ $i -lt 40 ]; do sleep 1; i=$((i+1)); done
for d in sda sdb; do n=sdb; [ $(cat /sys/block/$d/size) = 1572864 ] && n=sda; mknod /dev/$n b $(cat /sys/block/$d/dev | busybox tr : ' '); done; mknod /dev/mapper/control c 10 236
/datatest /dev/sda $(cat /mode); dmesg | grep -iE "Magic Mismatch|WARNING:|BUG:|Oops"; sleep 2; poweroff -f
I
chmod +x rd/init; truncate -s 768M data.img; truncate -s 512M fs.img; mkfs.f2fs -q -f -g android -O extra_attr,project_quota,casefold -C utf8 fs.img >/dev/null
b(){ echo "$3 $4" > rd/mode; (cd rd; find . | cpio -o -H newc --quiet | gzip -1 > ../rd.gz)
  timeout 500 qemu-system-aarch64 -M virt,gic-version=3 -cpu max,pauth-impdef=on -smp 4 -m 2048 -nographic -no-reboot -kernel "$1" -initrd rd.gz -device ufs,serial=klee,id=u0 \
    -drive file=data.img,format=raw,if=none,id=a -device ufs-lu,drive=a,bus=u0,lun=0 -drive file=fs.img,format=raw,if=none,id=b -device ufs-lu,drive=b,bus=u0,lun=1 \
    -append "arm64.nomops sched_proxy_exec=0 console=ttyAMA0 loglevel=4 panic=-1" </dev/null > "log-$4.txt" 2>&1 || true
  if grep -aq "@@DATA PASS" "log-$4.txt"; then echo "PASS $2: $(grep -aoE 'read [0-9]+ files' "log-$4.txt")"; else echo "FAIL $2"; tail -n 15 "log-$4.txt"; exit 1; fi; }
b "$old" "old kernel creates" create 0
for g in 1 2 3; do b "$new" "new kernel reads and writes" open $g; done
b "$old" "old kernel reads what the new one wrote" open 4; b "$new" "new kernel once more" open 5
if strings -n 12 data.img | grep -q "file-gen"; then echo "FAIL file names are readable on the disk"; exit 1; fi; echo "PASS nothing readable on the disk"
