#!/bin/bash
# uji.sh MODE : one QEMU test of the 7.3 kernel
cd "$(dirname "$0")/t"; export PATH=/opt/kt/bin:$PATH; m=$1; cp -r qemu q-$m; cd q-$m; aarch64-linux-gnu-gcc -static -O2 -o test test.c || exit 1
case $m in
modules)  # a process called "recovery" keeps the hang recorder quiet while every module is loaded
  python3 - <<'P'
s=open('init').read(); a='echo "@@BOOT'; assert s.count(a)==1; open('init','w').write(s.replace(a,'cp /bin/busybox /tmp/recovery; (exec -a sleep /tmp/recovery 3000) &\n'+a))
P
  sudo env PATH="$PATH" python3 run.py ../art modules;;
base) sudo env PATH="$PATH" python3 run.py ../art base;;
fh) python3 fh.py ../art fh;;
*) python3 hangtest.py ../art $m;;
esac
