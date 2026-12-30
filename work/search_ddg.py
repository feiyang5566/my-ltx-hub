# -*- coding: utf-8 -*-
import requests, re, sys, io
from urllib.parse import quote
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
for q in ['我的妈妈是魔女 test old','"我的妈妈是魔女" 4-6','我的妈妈是魔女 八叉书库']:
    for base in ['https://html.duckduckgo.com/html/?q=','https://www.google.com/search?q=']:
        try:
            r=s.get(base+quote(q),timeout=30)
            print('Q',q,base,r.status_code,len(r.text))
            # extract result links
            links=re.findall(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>',r.text,re.S)
            seen=set()
            for u,t in links:
                if 'duckduckgo' in u or 'google' in u: continue
                t=re.sub('<[^>]+>','',t).strip()
                if u in seen: continue
                seen.add(u)
                if len(seen)<=10: print(' ',u[:140],'|',t[:80])
        except Exception as e:
            print('ERR',base,e)
    print('---')
