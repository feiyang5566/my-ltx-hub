# -*- coding: utf-8 -*-
import re, sys, io, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('work/so51.html',encoding='utf-8',errors='replace').read()
urls=set(re.findall(r'https?://[a-z0-9.-]*srnkyy[^\s"<>]*',h,re.I))
for u in urls: print('URL',u[:200])
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/159.0.0.0 Safari/537.36'
for u in list(urls)[:2]:
    try:
        r=requests.get(u,headers={'User-Agent':UA},timeout=20)
        print('TEST',u,r.status_code,len(r.content),r.text[:100].replace('\n',' '))
    except Exception as e: print('ERR',e)
