# -*- coding: utf-8 -*-
import json, re, sys, io, requests
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
raw=open(r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data\uaa_cookies.txt',encoding='utf-8').read()
cookies={}
for part in raw.replace('\n',';').split(';'):
    if '=' in part:
        k,v=part.split('=',1); cookies[k.strip()]=v.strip()
# load cf clearance from browser
b=json.load(open('work/uaa47_intro2.cookies.json',encoding='utf-8'))
for c in b:
    if 'uaa' in c['domain']:
        cookies[c['name']]=c['value']
print('cookies',list(cookies.keys()))
url='https://www.uaa.com/novel/chapter?id=1294009467280691200'
for mode in ['cookie','bearer','both']:
    s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
    for k,v in cookies.items(): s.cookies.set(k,v)
    if mode in ('bearer','both'): s.headers['Authorization']='Bearer '+cookies.get('token','')
    r=s.get(url,timeout=30)
    d=LH.fromstring(r.text)
    txt=' '.join(''.join(p.itertext()) for p in d.xpath('//div[contains(@class,"reader-body")]/p'))
    print(mode,r.status_code,len(r.text),'chars',len(txt),'has隐藏','以下正文内容已隐藏' in r.text,'head',txt[:80].replace('\n',' '))
