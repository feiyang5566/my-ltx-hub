# -*- coding: utf-8 -*-
import requests, re, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
raw=open(r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data\sxsy_cookies.txt',encoding='utf-8').read().strip()
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9','Referer':'https://sxsy33.com/'})
for part in raw.replace('\n',';').split(';'):
    if '=' in part:
        k,v=part.split('=',1); s.cookies.set(k.strip(),v.strip())
for tid in ['334765','264053']:
    h=open('work/sxsy_%s.html'%tid,encoding='utf-8').read()
    m=re.search(r'href="(forum\.php\?mod=attachment[^"]+)"',h)
    url='https://sxsy33.com/'+m.group(1).replace('&amp;','&')
    print('URL',url[:160])
    r=s.get(url,timeout=120,headers={'Referer':'https://sxsy33.com/forum.php?mod=viewthread&tid='+tid})
    print('RESP',r.status_code,len(r.content),r.headers.get('content-type'),r.headers.get('content-disposition'))
    open('work/sxsy_%s.bin'%tid,'wb').write(r.content)
