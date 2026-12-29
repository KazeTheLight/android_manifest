#!/bin/bash
# test.sh : pack and test a finished 7.4 build. Run it from the top of the tree, after 7.4/build.sh.
#   test.sh pack            lay out and pack the modules, check symbols, KCFI types and the Android load rules
#   test.sh MODE...         QEMU: base modules fh recovery fastbootd panic oops lock konsol hang
#   test.sh data [OLD]      encrypted /data; OLD is the Image of the kernel to go back to
#   test.sh all
HERE=$(cd "$(dirname "$0")" && pwd); TOP=$PWD; OUT=${OUT:-$TOP/out-7.4}; W=$HOME/klee-work; export PATH=/opt/kt/bin:$PATH
[ -f "$OUT/kernel/arch/arm64/boot/Image" ] || [ -d "$W/t/art" ] || { echo "no build in $OUT"; exit 1; }
[ -x /opt/kt/busybox ] || bash "$HERE/setup.sh" || exit 1
do_pack() {
	sudo rm -rf "$W"; mkdir -p "$W/t"; cp "$HERE"/checks/*.py "$W/"; cp "$HERE/pack/layout.py" "$W/"; cp -r "$HERE/pack" "$HERE/qemu" "$W/t/"
	ln -s "$OUT/kernel" "$W/o"; ln -s "$OUT/modules" "$W/m"; ln -s "$OUT/device" "$W/md"; ln -s "$OUT/vendor-modules" "$W/mv"
	ln -s "$TOP/kernel_device_modules-7.4" "$W/klee-dm"; ln -s "$TOP/vendor/mediatek/kernel_modules" "$W/klee-vm"
	awk '$3=="vmlinux"' "$W/o/Module.symvers" > "$W/o/vmlinux.symvers"
	python3 "$W/layout.py" || return 1
	(cd "$W/t/pack" && sudo env PATH="$PATH" python3 pack.py ../art) || return 1; sudo chmod -R a+rX "$W/t/pack"
	python3 "$W/tpcek.py" > "$W/kcfi-binary.txt" 2>&1; python3 "$W/tpsrc.py" > "$W/kcfi-source.txt" 2>&1; tail -n 2 "$W/kcfi-binary.txt" "$W/kcfi-source.txt" 2>/dev/null | cut -c1-200
	# met.ko registers two probes for other kernels on purpose
	! grep -h BEDA "$W/kcfi-binary.txt" "$W/kcfi-source.txt" | grep -v ' met.ko '
	local r=$?; echo "packed: $W/t/pack/out"; return $r
}
do_qemu() {
	local m=$1 d=$W/t/q-$1; sudo rm -rf "$d"; cp -r "$HERE/qemu" "$d"; cd "$d" || return 1; chmod +x init; aarch64-linux-gnu-gcc -static -O2 -o test test.c || return 1
	case $m in
	modules) # a process called "recovery" keeps the hang recorder quiet while every module is loaded
		python3 - <<'P'
s=open('init').read(); a='echo "@@BOOT'; assert s.count(a)==1; open('init','w').write(s.replace(a,'cp /bin/busybox /tmp/recovery; (exec -a sleep /tmp/recovery 3000) &\n'+a))
P
		sudo env PATH="$PATH" python3 run.py ../art modules ;;
	base) sudo env PATH="$PATH" python3 run.py ../art base ;;
	fh) python3 fh.py ../art fh ;;
	recovery|fastbootd|panic|oops|lock|konsol|hang) python3 hangtest.py ../art "$m" ;;
	*) echo "unknown mode $m"; false ;;
	esac > "$W/t/out-$m.txt" 2>&1; local r=$?; cd "$TOP" || exit 1
	[ $r = 0 ] && echo "PASS $m" || { echo "FAIL $m"; tail -n 25 "$W/t/out-$m.txt"; }; return $r
}
[ $# -gt 0 ] || { sed -n '2,7p' "$0"; exit 1; }
[ "$1" = all ] && set -- pack base fh recovery fastbootd panic oops lock konsol hang modules data
bad=0
while [ $# -gt 0 ]; do case $1 in
	pack) do_pack || bad=1 ;;
	data) old=; [ -f "$2" ] && { old=$2; shift; }; bash "$HERE/encrypted-data/run.sh" "$(find "$W/t/art" "$OUT/kernel/arch/arm64/boot" -name Image 2>/dev/null | head -1)" $old || bad=1 ;;
	*) do_qemu "$1" || bad=1 ;;
	esac; shift; done
exit $bad
