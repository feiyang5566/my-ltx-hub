# -*- coding: utf-8 -*-
import requests, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
hosts=['8chashu.com','www.8chashu.com','8chashu.net','www.8chashu.net','8chashu.org','www.8chashu.org','8chashu.cc','8chashu.vip','8chashu.xyz','8cha.com','www.8cha.com','8chashu.top','8chashu.io','8chashu.cn','www.8chashu.cn']
for h in hosts:
    for scheme in ['https','http']:
        u=scheme+'://'+h+'/'
        try:
            r=requests.get(u,headers={'User-Agent':UA},timeout=8,allow_redirects=True)
            print(u,'->',r.status_code,len(r.content),r.url,r.text[:80].replace('\n',' '))
            break
        except Exception as e:
            print(u,'ERR',type(e).__name__,str(e)[:60])
