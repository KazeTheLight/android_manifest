#!/bin/bash
# setup.sh : fetch the compiler of the klee kernel. The ROM build has no network, so this runs before it (vendorsetup.sh calls it).
set -e -o pipefail
SRC=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd); B=$SRC/build/7.4/build.sh; P=$SRC/prebuilts; mkdir -p "$P"
VER=$(sed -n 's/^LLVM_VER=//p' "$B"); SHA=$(sed -n 's/^LLVM_SHA=//p' "$B"); BG=0.72.1; say() { echo "klee kernel: $*"; }
miss=(); for t in make bc bison flex perl python3 rsync cpio lz4 flock openssl cc; do command -v $t >/dev/null || miss+=($t); done
for h in openssl/opensslv.h libelf.h zlib.h; do ls /usr/include/$h /usr/include/*/$h >/dev/null 2>&1 || miss+=($h); done
if [ ${#miss[@]} != 0 ]; then say "missing on this machine: ${miss[*]}"; say "sudo apt install build-essential bc bison flex libssl-dev libelf-dev zlib1g-dev rsync cpio lz4 openssl"; exit 1; fi
if [ ! -x "$P/$VER/bin/clang" ]; then
	say "fetching $VER"; T=$(mktemp -d "$P/.tmp.XXXX"); trap 'rm -rf "$T"' EXIT
	curl -fL --retry 5 -o "$T/tc.tar.xz" "https://mirrors.edge.kernel.org/pub/tools/llvm/rust/files/$VER.tar.xz"
	echo "$SHA  $T/tc.tar.xz" | sha256sum -c --quiet || { say "the download is damaged"; exit 1; }
	tar xJf "$T/tc.tar.xz" --no-same-owner -C "$T"; mv "$T/$VER" "$P/$VER"
fi
if ! "$P/klee-tools/bin/bindgen" --version 2>/dev/null | grep -q " $BG$"; then
	say "building bindgen $BG"
	PATH=$P/$VER/bin:$PATH LIBCLANG_PATH=$P/$VER/lib CARGO_HOME=$P/klee-tools/cargo cargo install -q --locked bindgen-cli --version $BG --root "$P/klee-tools"; rm -rf "$P/klee-tools/cargo"
fi
say "ready"
