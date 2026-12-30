# -*- coding: utf-8 -*-
import sys,io,json,requests,time
sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding='utf-8')
from lxml import html as LH
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
raw=open(r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data\uaa_cookies.txt',encoding='utf-8').read()
saved={}
for part in raw.replace('\n',';').split(';'):
    if '=' in part:
        k,v=part.split('=',1); saved[k.strip()]=v.strip()
b=json.load(open('work/uaa47_intro2.cookies.json',encoding='utf-8'))
browser={c['name']:c['value'] for c in b if 'uaa' in c['domain']}
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
for k,v in dict(saved,**browser).items(): s.cookies.set(k,v)
for did,label in [('1294009467133890560','47'),('1294954471205507072','51')]:
    r=s.get('https://www.uaa.com/novel/intro?id='+did,timeout=30)
    doc=LH.fromstring(r.text)
    links=[]
    for a in doc.xpath('//a[contains(@href,"/novel/chapter?id=")]'):
        cid=a.get('href').split('id=')[-1].split('&')[0]
        if cid not in [x[0] for x in links]:
            links.append((cid,''.join(a.itertext()).strip()))
    print(label,'chapters',len(links))
    for i in [0,3,4,5,10,len(links)-1]:
        if i>=len(links): continue
        cid,t=links[i]
        rr=s.get('https://www.uaa.com/novel/chapter?id='+cid,timeout=30)
        d2=LH.fromstring(rr.text); ps=d2.xpath('//div[contains(@class,"reader-body")]/p')
        txt='\n'.join(''.join(p.itertext()).strip() for p in ps)
        print(' ',i,cid,'member',('注册会员' in t),'paras',len(ps),'chars',len(txt),'hidden','以下正文内容已隐藏' in rr.text)
        time.sleep(1)
