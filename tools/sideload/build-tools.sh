#!/bin/bash
# build-tools.sh OUTDIR : static arm64 buka and mkfs.erofs for the sideload zip. Needs Ubuntu 24.04 and sudo.
# The versions matter: another liblz4 or mkfs.erofs gives other bytes, and the zip then refuses to install.
set -e; HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p "$1"; OUT=$(realpath "$1"); X=aarch64-linux-gnu; W=$(mktemp -d); cd "$W"
sudo apt-get update -qq; sudo apt-get install -y -qq gcc-$X autoconf automake libtool pkg-config git >/dev/null
echo 'deb [arch=arm64 signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] http://ports.ubuntu.com/ubuntu-ports noble main universe' | sudo tee /etc/apt/sources.list.d/ports.list >/dev/null
sudo dpkg --add-architecture arm64; sudo apt-get update -qq 2>&1 | grep -i ports || true
apt-get download -qq liblz4-dev:arm64=1.9.4-1build1.1 liblzma-dev:arm64 libselinux1-dev:arm64 libsepol-dev:arm64 libpcre2-dev:arm64 uuid-dev:arm64 zlib1g-dev:arm64 2>/dev/null || apt-get download -qq liblz4-dev:arm64 liblzma-dev:arm64 libselinux1-dev:arm64 libsepol-dev:arm64 libpcre2-dev:arm64 uuid-dev:arm64 zlib1g-dev:arm64
ls liblz4-dev_1.9.4-*; for d in *.deb; do dpkg -x "$d" .; done; L=$W/usr
$X-gcc -O2 -static -s -Wall -I"$L/include" -o "$OUT/buka" "$HERE/buka.c" -L"$L/lib/$X" -llzma -llz4 -lpthread
git clone -q --depth 1 -b v1.7.1 https://git.kernel.org/pub/scm/linux/kernel/git/xiang/erofs-utils.git eu; cd eu; ./autogen.sh >/dev/null 2>&1
export PKG_CONFIG_LIBDIR=$L/lib/$X/pkgconfig PKG_CONFIG_SYSROOT_DIR=$W
./configure --host=$X --disable-fuse --disable-lzma --without-zlib --without-libdeflate --with-selinux CFLAGS="-O2 -I$L/include" LDFLAGS="-L$L/lib/$X -static" LIBS="-lselinux -lsepol -lpcre2-8 -llz4 -luuid -lpthread" > c.log 2>&1 || { tail -5 c.log; exit 1; }
make -j"$(nproc)" LDFLAGS="-all-static -L$L/lib/$X" > m.log 2>&1 || { grep -E "error|undefined" m.log | head; exit 1; }
$X-strip -o "$OUT/mkfs.erofs" mkfs/mkfs.erofs; file "$OUT"/* | cut -c1-150; sha256sum "$OUT"/*
