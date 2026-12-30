# -*- coding: utf-8 -*-
import sys,io,json,requests,re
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
for cid in ['1294009467297468416','1294009467377160192','1294954471574605824']:
    r=s.get('https://www.uaa.com/novel/chapter?id='+cid,timeout=30)
    d=LH.fromstring(r.text)
    ps=d.xpath('//div[contains(@class,"reader-body")]/p')
    print('===',cid)
    for p in ps:
        t=''.join(p.itertext()).strip()
        if '隐藏' in t or '登录' in t or 'VIP' in t or '购买' in t:
            print('  MSG',t[:300])
    # look for meta/json flags in page
    for kw in ['vip','pay','unlock','auth','needLogin','login_required','content_hidden','is_vip']:
        m=re.findall(r'.{0,60}%s.{0,60}'%kw,r.text,re.I)
        if m: print('  KW',kw,m[:2])
