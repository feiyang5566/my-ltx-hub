# -*- coding: utf-8 -*-
import sys, os, json, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
src=r'C:\Users\henry\Desktop\deepseek\handoff\源代码'
sys.path.insert(0,src)
from chunshuge_downloader.adapters import DybzAdapter, T66yAdapter
cache=os.path.join(src,'chunshuge_downloader','data','cache_test2')
d=DybzAdapter(cache,log=print,workers=1)
r=d.download('25859',progress=lambda a,b:None)
print('dybz',r['expected'],r['got'],r['chars'],r['complete'],r['reason'][:100])
t=T66yAdapter(cache,log=print,workers=1)
r=t.download({'tid':'1483103'},progress=lambda a,b:None)
print('t66y',r['expected'],r['got'],r['chars'],r['complete'],r['reason'][:100])
