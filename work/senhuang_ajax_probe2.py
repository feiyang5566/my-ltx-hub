# -*- coding: utf-8 -*-
import requests,re,sys,io
sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding='utf-8')
UA='Mozilla/5.0'
s=requests.Session(); s.headers.update({'User-Agent':UA})
h=s.get('http://136.243.15.95:2323/read/2591/82416.html',timeout=30).text
m=re.search(r'\$\.get\("([^"]+)"\+"([^"]+)"',h)
print('parts',m.groups() if m else None)
if m:
    path=m.group(1)+m.group(2)
    print('path',path)
    r=s.get('http://136.243.15.95:2323'+path,headers={'Referer':'http://136.243.15.95:2323/read/2591/82416.html'},timeout=30)
    print(r.status_code,len(r.content),r.text[:1200])
    open('work/senhuang_ajax.html','w',encoding='utf-8').write(r.text)
