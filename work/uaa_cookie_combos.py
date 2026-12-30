# -*- coding: utf-8 -*-
import sys, io, json, requests, time
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
raw=open(r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data\uaa_cookies.txt',encoding='utf-8').read()
saved={}
for part in raw.replace('\n',';').split(';'):
    if '=' in part:
        k,v=part.split('=',1); saved[k.strip()]=v.strip()
b=json.load(open('work/uaa47_intro2.cookies.json',encoding='utf-8'))
browser={c['name']:c['value'] for c in b if 'uaa' in c['domain']}
cid='1120835779132788736'
for label,ck in [('saved+browser',dict(saved,**browser)),('browser_only',browser),('saved_only',saved),('cf+session',{'cf_clearance':browser.get('cf_clearance'),'SESSION':saved.get('SESSION')}),('cf_only',{'cf_clearance':browser.get('cf_clearance')})]:
    s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
    for k,v in ck.items(): s.cookies.set(k,v)
    r=s.get('https://www.uaa.com/novel/chapter?id='+cid,timeout=30)
    d=LH.fromstring(r.text)
    ps=d.xpath('//div[contains(@class,"reader-body")]/p')
    txt='\n'.join(''.join(p.itertext()).strip() for p in ps)
    print(label,r.status_code,len(r.text),'paras',len(ps),'chars',len(txt),'hidden','以下正文内容已隐藏' in r.text,'head',txt[:50].replace('\n',' '))
