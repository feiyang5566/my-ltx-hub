# -*- coding: utf-8 -*-
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0,'work')
from extra_adapters import UaaAdapter
cookie=r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data\uaa_cookies.txt'
a=UaaAdapter('work/cache_extra',cookie,'work/uaa47_intro2.cookies.json',log=print,workers=1)
a.min_interval=0.5
for did,label in [('1236402735180550144','06'),('1197301132423204864','17'),('1310446308137504768','24'),('1272962554905366528','26'),('1277960529935208448','43'),('1294009467133890560','47'),('1294954471205507072','51'),('1120134711444901888','80')]:
    m=a.get_catalog(did)
    for i in [0,min(4,len(m['chapters'])-1),len(m['chapters'])-1]:
        ch=m['chapters'][i]
        try:
            o=a._fetch_one(ch['cid'],ch['title'])
            print(label,i,ch['cid'],len(o['content']),'OK')
        except Exception as e:
            print(label,i,ch['cid'],'ERR',e)
