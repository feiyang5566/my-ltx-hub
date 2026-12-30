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
b=json.load(open('work/uaa47_intro2.cookies.json',encoding='utf-8'))
for c in b:
    if 'uaa' in c['domain']: cookies[c['name']]=c['value']
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
for k,v in cookies.items(): s.cookies.set(k,v)
for name,id in [('51','1294954471205507072'),('17','1197301132423204864'),('24','1310446308137504768'),('26','1272962554905366528'),('43','1277960529935208448'),('06','1236402735180550144'),('80','1120134711444901888'),('58','1256376929305235456')]:
    r=s.get('https://www.uaa.com/novel/intro?id='+id,timeout=30)
    print(name,id,r.status_code,len(r.text),'title',re.search(r'<title>(.*?)</title>',r.text,re.S).group(1)[:80] if '<title>' in r.text else '')
    links=[]
    for a in LH.fromstring(r.text).xpath('//a[contains(@href,"/novel/chapter?id=")]'):
        h=a.get('href')
        if h not in [x[0] for x in links]: links.append((h,''.join(a.itertext()).strip()))
    print('  chapters',len(links),'first',links[0][1][:60] if links else None,'last',links[-1][1][:60] if links else None)
