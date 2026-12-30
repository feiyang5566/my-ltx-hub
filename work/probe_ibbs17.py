# -*- coding: utf-8 -*-
import requests, re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
for tid in ['694b54c43fbfdf06211a93e4']:
    base='https://www.ibbs.pro/thread/'+tid
    r=s.get(base+'?view=catalog',timeout=30)
    print(tid,r.status_code,len(r.text),r.url)
    open('ibbs_17_cat.html','w',encoding='utf-8').write(r.text)
    t=re.sub(r'<script.*?</script>','',r.text,flags=re.S)
    t=re.sub(r'<style.*?</style>','',t,flags=re.S)
    t=re.sub(r'<[^>]+>','\n',t)
    t=re.sub(r'\n\s*\n+','\n',t)
    print(t[:4000])
