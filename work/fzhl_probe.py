# -*- coding: utf-8 -*-
import requests, re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/143.0.0.0 Safari/537.36'
for u in ['http://www.fzhl.net/news/nvdml/mulu_1.html','https://www.fzhl.net/news/nvdml/mulu_1.html']:
    try:
        r=requests.get(u,headers={'User-Agent':UA},timeout=30)
        print(u,r.status_code,len(r.content),r.encoding,r.apparent_encoding,r.url)
        h=r.content.decode('utf-8','replace')
        open('work/fzhl_mulu.html','w',encoding='utf-8').write(h)
        doc=LH.fromstring(h)
        print('title',doc.xpath('string(//title)')[:120])
        links=[(a.get('href'),''.join(a.itertext()).strip()) for a in doc.xpath('//a[@href]')]
        print('links',len(links))
        for x in links[:20]: print(' ',x[0],'|',x[1][:60])
        break
    except Exception as e:
        print(u,'ERR',e)
