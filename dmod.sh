# klee modules for 7.3: in-tree ones on top of the GKI kernel, then every klee driver
cd ~/k73; . ./env.sh; t(){ echo "@@ $(date -u +%H:%M:%S) $*"; }; rm -f dmod.done
awk '$3=="vmlinux"' o/Module.symvers > o/vmlinux.symvers; ln -sfn $W/o/vmlinux m/vmlinux; cp o/vmlinux.symvers m/vmlinux.symvers
t prepare; mk modules_prepare > prep.make 2>&1 || { t GAGAL; grep -nE "error|Error" prep.make | head; }
t intree; mk -k KBUILD_MIXED_TREE=$W/o modules > in.make 2>&1; echo "rc $?"; grep -E "error:|ERROR|undefined" in.make | sort -u | head -20
cat o/vmlinux.symvers m/modules-only.symvers > m/Module.symvers; wc -l m/Module.symvers
t objek; mk -k ${WARN:+KBUILD_MODPOST_WARN=1} M=$DM MO=$W/md modules > dm.make 2>&1; echo "rc $?"
grep -E "error:|ERROR|undefined!" dm.make | sed "s|$W/||g" | sort -u | cut -c1-220 | tee dm.err | head -60; wc -l < dm.err; find md -name "*.ko" | wc -l
t selesai; touch dmod.done
