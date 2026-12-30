# -*- coding: utf-8 -*-
import requests, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
data_dir=r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data'
raw=open(os.path.join(data_dir,'uaa_cookies.txt'),encoding='utf-8',errors='replace').read().strip()
print('cookie file len',len(raw),'first',raw[:20])
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
# try parse netscape or header
if '\t' in raw:
    for line in raw.splitlines():
        if line.startswith('#') or not line.strip(): continue
        parts=line.split('\t')
        if len(parts)>=7:
            s.cookies.set(parts[5],parts[6])
else:
    for part in raw.replace('\n',';').split(';'):
        if '=' in part:
            k,v=part.split('=',1); s.cookies.set(k.strip(),v.strip())
print('cookies loaded',len(s.cookies))
for url in ['https://www.uaa.com/novel/intro?id=1294009467133890560','https://www.uaa.com/novel/intro?id=1294954471205507072']:
    try:
        r=s.get(url,timeout=30)
        print(url,r.status_code,len(r.text),r.url)
        print(r.text[:300].replace('\n',' '))
        open('uaa_probe_%s.html'%url.split('=')[-1],'w',encoding='utf-8').write(r.text)
    except Exception as e:
        print('ERR',e)
