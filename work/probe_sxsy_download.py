# -*- coding: utf-8 -*-
import requests, re, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
raw=open(r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data\sxsy_cookies.txt',encoding='utf-8').read().strip()
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9','Referer':'https://sxsy33.com/'})
if '\t' in raw:
    for line in raw.splitlines():
        if line.startswith('#') or not line.strip(): continue
        p=line.split('\t')
        if len(p)>=7: s.cookies.set(p[5],p[6])
else:
    for part in raw.replace('\n',';').split(';'):
        if '=' in part:
            k,v=part.split('=',1); s.cookies.set(k.strip(),v.strip())
for tid in ['334765','264053']:
    r=s.get('https://sxsy33.com/forum.php?mod=viewthread&tid='+tid,timeout=30)
    print('THREAD',tid,r.status_code,len(r.text),r.url)
    open('work/sxsy_%s.html'%tid,'w',encoding='utf-8').write(r.text)
    # find attachment links
    for m in re.finditer(r'href="([^"]*(?:attachpay|attachment)[^"]*)"[^>]*>(.*?)</a>',r.text,re.S):
        print('  ',m.group(1)[:160],'|',re.sub('<[^>]+>','',m.group(2)).strip()[:100])
