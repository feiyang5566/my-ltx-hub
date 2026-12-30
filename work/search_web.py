# -*- coding: utf-8 -*-
import requests, re, sys, io
from urllib.parse import quote
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
qs=['我的妈妈是魔女 test old 4','我的妈妈是魔女 1-6','"我的妈妈是魔女" 魔女 4']
for q in qs:
    url='https://www.bing.com/search?q='+quote(q)
    r=s.get(url,timeout=30)
    print('Q',q,r.status_code,len(r.text))
    # extract result titles/links
    for m in re.finditer(r'<li class="b_algo".*?</li>',r.text,re.S):
        block=m.group(0)
        a=re.search(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',block,re.S)
        if a:
            t=re.sub('<[^>]+>','',a.group(2))
            print(' ',a.group(1)[:150],'|',t[:80])
    print('---')
