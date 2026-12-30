# -*- coding: utf-8 -*-
import requests, re, sys, io
from urllib.parse import quote
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
for q in ['八叉书库','我的妈妈是魔女 test old','我的妈妈是魔女 第4章']:
    r=s.get('https://www.baidu.com/s?wd='+quote(q),timeout=30)
    print('Q',q,r.status_code,len(r.text),r.url)
    t=re.sub(r'<script.*?</script>','',r.text,flags=re.S); t=re.sub(r'<style.*?</style>','',t,flags=re.S); t=re.sub(r'<[^>]+>','\n',t); t=re.sub(r'\n\s*\n+','\n',t)
    print(t[:1500])
    urls=re.findall(r'href="(https?://[^"]+)"',r.text)
    seen=[]
    for u in urls:
        if 'baidu.com' in u: continue
        if u not in seen: seen.append(u)
    print('urls',seen[:10])
    print('---')
