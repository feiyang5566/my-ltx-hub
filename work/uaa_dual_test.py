# -*- coding: utf-8 -*-
import sys,io,time
sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding='utf-8')
sys.path.insert(0,'work')
from extra_adapters import UaaAdapter
cookie=r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data\uaa_cookies.txt'
a=UaaAdapter('work/cache_extra',cookie,'work/uaa47_intro2.cookies.json',log=print,workers=1)
a.min_interval=0.2
m=a.get_catalog('1236402735180550144',force=True)
print('chapters',len(m['chapters']),'members',sum(1 for c in m['chapters'] if c['member']))
for i in [0,4,5,9,66,67]:
    ch=m['chapters'][i]
    t=time.time()
    try:
        o=a._fetch_one(ch['cid'],ch['title'],member=ch['member'])
        print(i,ch['member'],ch['cid'],len(o['content']),'OK',round(time.time()-t,1))
    except Exception as e:
        print(i,ch['member'],ch['cid'],'ERR',e,round(time.time()-t,1))
