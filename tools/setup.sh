#!/bin/bash
# Host tools for the tests: arm64 binutils under their plain names, and an arm64 busybox.
set -e
sudo apt-get update -qq; sudo apt-get install -y -qq qemu-system-arm busybox-static kmod cpio device-tree-compiler f2fs-tools binutils-aarch64-linux-gnu gcc-aarch64-linux-gnu libc6-dev-arm64-cross erofs-utils attr >/dev/null
V=$(dpkg-query -W -f '${Version}' busybox-static); sudo mkdir -p /opt/kt/bin; T=$(mktemp -d); cd "$T"
curl -sSfO "http://ports.ubuntu.com/ubuntu-ports/pool/main/b/busybox/busybox-static_${V#*:}_arm64.deb"; dpkg -x ./*.deb x
sudo cp "$(find x -type f -name busybox)" /opt/kt/busybox; busybox --list | sudo tee /opt/kt/applets >/dev/null
for t in strip objdump; do sudo ln -sf /usr/bin/aarch64-linux-gnu-$t /opt/kt/bin/$t; done
file /opt/kt/busybox | cut -c1-120; wc -l < /opt/kt/applets; mkfs.erofs --version 2>&1 | head -1; qemu-system-aarch64 --version | head -1; echo SETUP-OK
