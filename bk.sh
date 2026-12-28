cd ~/k73; . ./env.sh; rm -f bk.done; t(){ echo "@@ $(date -u +%H:%M:%S) $*"; }
t bindgen; [ -x pre/bin/bindgen ] || { mkdir -p pre/bin; CARGO_HOME=$PWD/pre/cargo cargo install -q --locked bindgen-cli --version 0.72.1 --root pre || { t GAGAL bindgen; touch bk.done; exit 1; }; }
t config; mkdir -p o; { cat k/arch/arm64/configs/gki_defconfig; echo 'CONFIG_LOCALVERSION="-K-One-Kernel"'; } > o/.config; km -s olddefconfig; grep -E "^CONFIG_(RUST|ASHMEM|ASHMEM_RUST|CFI|DEBUG_INFO_BTF|DEBUG_INFO_BTF_MODULES|LTO_NONE|LTO_CLANG_THIN)=" o/.config
cp -f o/Module.symvers sym.polos 2>/dev/null; t build; if km Image Image.lz4 modules > bk.make 2>&1; then t SUKSES; else t GAGAL; grep -nE "error:|error\[|Error [0-9]" bk.make | head -20; fi; touch bk.done
