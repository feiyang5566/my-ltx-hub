# -*- coding: utf-8 -*-
import json, re, sys, io, requests
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
cks=json.load(open('work/uaa47_intro2.cookies.json',encoding='utf-8'))
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
for c in cks:
    if 'uaa' in c['domain']:
        s.cookies.set(c['name'],c['value'],domain=c['domain'],path=c['path'])
h=open('work/uaa47_intro2.html',encoding='utf-8').read()
doc=LH.fromstring(h)
links=[]
for a in doc.xpath('//a[contains(@href,"/novel/chapter?id=")]'):
    href=a.get('href'); t=''.join(a.itertext()).strip()
    if href not in [x[0] for x in links]:
        links.append((href,t))
print('chapter links',len(links))
for x in links[:5]: print(x)
for x in links[-3:]: print(x)
# fetch a few chapters
for idx in [0,1,9,54]:
    if idx>=len(links): continue
    href=links[idx][0]
    u='https://www.uaa.com'+href if href.startswith('/') else href
    r=s.get(u,timeout=30)
    print('---',idx,u,r.status_code,len(r.text))
    d=LH.fromstring(r.text)
    bodies=d.xpath('//div[contains(@class,"reader-body")]')
    print('bodies',len(bodies))
    for b in bodies[:2]:
        ps=b.xpath('./p')
        txt='\n'.join(''.join(p.itertext()).strip() for p in ps)
        print('paras',len(ps),'chars',len(txt),'head',txt[:120].replace('\n',' '),'tail',txt[-120:].replace('\n',' '))
    # look for gate
    for kw in ['登录后','VIP','本章为','试读','购买','继续阅读','游客']:
        if kw in r.text: print('KW',kw)
