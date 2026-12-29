#!/bin/bash
# first-stage.sh IMAGE DIR : boot the initrds of first-stage.py. Every module must load; init then stops for want of partitions.
r(){ timeout 60 qemu-system-aarch64 -M virt,gic-version=3 -cpu max,pauth-impdef=on -smp 4 -m 3072 -nographic -no-reboot -kernel "$1" -initrd "$2/initrd-$3" \
  -append "arm64.nomops bootconfig sched_proxy_exec=0 console=ttyAMA0 loglevel=7 printk.devkmsg=on panic=-1" </dev/null > "$2/log-$3.txt" 2>&1; }
r "$1" "$2" normal & r "$1" "$2" recovery & wait; bad=0
for m in normal recovery; do f=$2/log-$m.txt; n=$(grep -aoE 'Loaded [0-9]+ kernel modules' "$f"); echo "$m: ${n:-no modules loaded}"; [ -n "$n" ] || bad=1
  grep -aE "unable to load|Failed to (insmod|load)|already loaded|Unable to handle|CFI failure|BUG:|WARNING: [a-z]|Oops" "$f" && bad=1; done; exit $bad
