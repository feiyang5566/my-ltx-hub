# -*- coding: utf-8 -*-
import requests, re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
base='https://www.ibbs.pro/thread/6a54ad56ae23caa351aeac54'
for suffix in ['?view=catalog','?chapter=2']:
    r=s.get(base+suffix,timeout=30)
    print(suffix,r.status_code,len(r.text),r.url)
    open('ibbs_test%s.html'%('cat' if 'catalog' in suffix else 'ch2'),'w',encoding='utf-8').write(r.text)
    doc=LH.fromstring(r.text)
    print('title',doc.xpath('string(//title)')[:100])
    # text
    t=re.sub(r'<script.*?</script>','',r.text,flags=re.S)
    t=re.sub(r'<style.*?</style>','',t,flags=re.S)
    t=re.sub(r'<[^>]+>','\n',t)
    t=re.sub(r'\n\s*\n+','\n',t)
    print(t[:2500])
    print('---')
