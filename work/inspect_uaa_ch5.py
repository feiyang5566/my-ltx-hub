# -*- coding: utf-8 -*-
import json, re, sys, io, requests
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
cks=json.load(open('work/uaa47_intro2.cookies.json',encoding='utf-8'))
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
for c in cks:
    if 'uaa' in c['domain']: s.cookies.set(c['name'],c['value'],domain=c['domain'],path=c['path'])
# chapter 5 id from probe
cid='1294009467280691200'
r=s.get('https://www.uaa.com/novel/chapter?id='+cid,timeout=30)
print(r.status_code,len(r.text))
open('work/uaa47_ch5.html','w',encoding='utf-8').write(r.text)
h=r.text
for kw in ['想要入社','reader-body','content','chapterContent','__NEXT','data-','script']:
    idx=[m.start() for m in re.finditer(re.escape(kw),h)]
    print(kw,len(idx),idx[:8])
# find reader-body and print surrounding
i=h.find('reader-body')
print('reader-body at',i)
print(h[i-500:i+3000])
