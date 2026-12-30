# -*- coding: utf-8 -*-
import requests, re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
uids={
'26_ibbs':'iBBS:6a54ad56ae23caa351aeac54',
'26_cool18':'Cool18:14593922',
'47_cool18':'Cool18:14611802',
'51_cool18':'Cool18:14616381',
'52_sexinsex':'色中色:6279444',
'52_senhuang':'森煌:2591',
'52_sis':'第一会所／SIS:9153073',
'17_ibbs':'iBBS:694b54c43fbfdf06211a93e4',
}
for k,uid in uids.items():
    try:
        r=s.get('https://chunshuge.com/go/'+requests.utils.quote(uid,safe=''),allow_redirects=False,timeout=20)
        loc=r.headers.get('Location'); print(k,uid,r.status_code,loc)
        if not loc: continue
        rr=s.get(loc,timeout=30)
        print('  page',rr.status_code,len(rr.content),rr.url, 'enc',rr.encoding, 'apparent',rr.apparent_encoding)
        m=re.search(r'<title[^>]*>(.*?)</title>',rr.text,re.S|re.I)
        print('  title', (m.group(1).strip()[:120] if m else ''))
        open('probe_%s.html'%k,'wb').write(rr.content)
    except Exception as e:
        print(k,'ERR',type(e).__name__,str(e)[:120])
