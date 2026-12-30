# -*- coding: utf-8 -*-
import requests, re, json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
uids=['搬山人:1265292091642875904','搬山人:1240013177220550656','搬山人:1311379322428002304','搬山人:1279757254495006720','搬山人:1256376929305235456','搬山人:1308811298372567040']
for uid in uids:
    r=s.get('https://chunshuge.com/go/'+requests.utils.quote(uid,safe=''), allow_redirects=False, timeout=20)
    loc=r.headers.get('Location'); print(uid, r.status_code, loc)
    if loc:
        rr=s.get(loc, timeout=25)
        print('  page',rr.status_code,len(rr.text),rr.url)
        m=re.search(r'<title[^>]*>(.*?)</title>',rr.text,re.S); print('  title', (m.group(1).strip()[:120] if m else ''))
        links=re.findall(r'href="([^"]+)"',rr.text)
        ch=[x for x in links if '/novel/' in x or '/chapter' in x or '/read' in x]
        print('  novel links', len(ch), ch[:5])
        # save sample
        name=uid.split(':')[1]
        open('probe_bsr_%s.html'%name,'w',encoding='utf-8').write(rr.text)
