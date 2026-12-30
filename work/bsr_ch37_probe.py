# -*- coding: utf-8 -*-
import requests, re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/143.0.0.0 Safari/537.36'
u='https://www.banshanren.com/novel/lvmaofuqinsaomeimufeimuburangwairencao/1265677225726837590'
h=requests.get(u,headers={'User-Agent':UA},timeout=30).text
doc=LH.fromstring(h)
box=doc.xpath('//div[contains(@class,"chapter_content_box")]')
print('len',len(h),'paras',len(box[0].xpath('.//p')) if box else 0)
print(re.sub(r'\s+',' ',box[0].text_content())[:1500] if box else '')
print('--- next links')
for a in doc.xpath('//a[@href]'):
    if '1265677225726837590' in a.get('href') or '下一页' in ''.join(a.itertext()) or '下一章' in ''.join(a.itertext()):
        print(a.get('href')[:140],'|',''.join(a.itertext()).strip()[:60])
