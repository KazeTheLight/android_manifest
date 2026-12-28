# expdb-table.py DUMP... : one line per boot found in a dump of the expdb partition (its log area starts at 0x7c00000)
import re,sys,glob
seen=set()
for d in sys.argv[1:]:
    b=open(d,'rb').read()[0x7c00000:]
    R=[m.start() for m in re.finditer(rb'\[RGU\] rst from',b)]
    for v in [m.start() for m in re.finditer(rb'img vfy\.\.\.',b)]:
        r=[x for x in R if x<v]
        if not r: continue
        t=b[r[-1]:v+200]; g=lambda p:(lambda m:m[1].decode() if m else '-')(re.search(p,t))
        key=g(rb'RTC time:\[([^\]]+)')
        if key in seen: continue
        seen.add(key)
        print(d[-20:],key,'OK   ' if b'auth ok' in t[-200:] else 'FAIL ','from',g(rb'rst from: *(\w+)'),'STA',g(rb'STA: *(\w+)'),'REG2',g(rb'NONRST_REG2: *(\w+)'),'DRM',g(rb'DRM_MODE : (\w+)'),'CTL',g(rb'DRM_DEBUG_CTL : (\w+)'),'CTL2',g(rb'DRM_DEBUG_CTL2 : (\w+)'),'L',g(rb'DRM_LATCH_CTL : (\w+)'),'L2',g(rb'DRM_LATCH_CTL2 : (\w+)'),'DFD' if b'DFD_muc' in t else '   ','RL2',g(rb'\[RGU\] LATCH_CTL2: *(\w+)'),'REQ',g(rb'REQ_MODE: *(\w+)'),g(rb'REQ_IRQ_EN: *(\w+)'),'rsv',g(rb'DDR RESERVE Success (\d)'),'load',g(rb'load speed: (\d+)'))
