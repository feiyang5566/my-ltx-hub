# -*- coding: utf-8 -*-
import requests, re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
url='https://www.banshanren.com/novel/lvmaofuqinsaomeimufeimuburangwairencao/1265677225672311620'
r=requests.get(url,headers={'User-Agent':UA},timeout=30)
h=r.text
print('status',r.status_code,'len',len(h))
open('work/bsr_ch19.html','w',encoding='utf-8').write(h)
doc=LH.fromstring(h)
box=doc.xpath('//div[contains(@class,"chapter_content_box")]')
print('boxes',len(box))
for b in box:
    ps=b.xpath('.//p')
    print('paras',len(ps),'chars',len(''.join(b.itertext())))
    for p in ps[:10]: print(' ',''.join(p.itertext()).strip()[:120])
print('--- links with cid')
for a in doc.xpath('//a[@href]'):
    href=a.get('href')
    if '1265677225672311620' in href or '_2' in href or 'page' in href:
        print(' ',href[:140],'|',''.join(a.itertext()).strip()[:60])
