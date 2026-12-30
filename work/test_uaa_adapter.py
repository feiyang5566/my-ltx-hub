# -*- coding: utf-8 -*-
import sys, io, os, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0,'work')
from extra_adapters import UaaAdapter
cookie=r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data\uaa_cookies.txt'
browser='work/uaa47_intro2.cookies.json'
a=UaaAdapter('work/cache_extra', cookie, browser, log=print, workers=1)
for did, idxs in [('1294009467133890560',[4,54]),('1294954471205507072',[0,17])]:
    m=a.get_catalog(did, force=True)
    print('BOOK',did,'chapters',len(m['chapters']))
    for i in idxs:
        if i < len(m['chapters']):
            ch=m['chapters'][i]
            obj=a._fetch_one(ch['cid'], ch['title'], force=True)
            print(' ',i,ch['cid'],ch['title'][:50],'len',len(obj['content']),'head',obj['content'][:60].replace('\n',' '))
