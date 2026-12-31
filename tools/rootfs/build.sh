#!/bin/sh
# build.sh OUTDIR : the root file system of the dual boot's other system, built inside an arm64 alpine:edge container.
# Alpine edge is the base of postmarketOS. Only Alpine's own repositories and keys are used.
# The system is started by tools/dualboot/pmos-init: / is mounted already, /dev is a tmpfs with nodes (the kernel has no
# devtmpfs yet), Android's storage is read only. What it owes the dual boot: report to kone-jaga, keep pid_max at 32768.
# No password works anywhere: the owner adds his public key to /root/.ssh/authorized_keys before flashing.
set -e; OUT=$1; R=/r; HERE=$(cd "$(dirname "$0")" && pwd)
apk update -q; apk add -q e2fsprogs zstd
echo "postmarketOS packages in Alpine's repositories: $(apk search -q postmarketos | tr '\n' ' ')"
mkdir -p $R/etc/apk; cp /etc/apk/repositories $R/etc/apk/; cp -r /etc/apk/keys $R/etc/apk/
apk add -q --root $R --initdb --no-cache alpine-base openrc busybox-mdev-openrc busybox-extras openssh e2fsprogs e2fsprogs-extra kmod iproute2 dnsmasq nano htop usbutils
cp -r "$HERE/overlay/." $R/; chmod 755 $R/etc/init.d/kone-hidup; chmod 700 $R/root/.ssh; chmod 600 $R/root/.ssh/authorized_keys
sed -i 's/^root:[^:]*:/root:*:/' $R/etc/shadow		# no password, but not locked: keys only
for s in sysfs procfs mdev; do chroot $R rc-update -q add $s sysinit; done
for s in bootmisc hostname sysctl networking; do chroot $R rc-update -q add $s boot; done
for s in sshd dnsmasq kone-hidup; do chroot $R rc-update -q add $s default; done
for s in killprocs mount-ro savecache; do chroot $R rc-update -q add $s shutdown; done
chroot $R rc-update show | sed 's/  */ /g' | tr '\n' ';'; echo
echo "release: $(. $R/etc/os-release; echo "$PRETTY_NAME") | packages: $(chroot $R apk info | wc -l) | size: $(du -sm $R | cut -f1) MiB"
mkdir -p "$OUT"; mke2fs -q -t ext4 -L pmos -d $R "$OUT/rootfs.ext4" 640M; zstd -q -10 -T0 --rm "$OUT/rootfs.ext4"; ls -l "$OUT"
