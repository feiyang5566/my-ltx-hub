# -*- coding: utf-8 -*-
import requests,re,sys,io
sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding='utf-8')
UA='Mozilla/5.0'
h=requests.get('http://136.243.15.95:2323/read/2591/82416.html',headers={'User-Agent':UA},timeout=30).text
m=re.search(r'ajaxGetContent\("(\d+)"\)',h)
print('ajax id',m.group(1) if m else None)
m2=re.search(r'\$\.get\("(/getcontent/[^"]+)"',h)
print('url',m2.group(1) if m2 else None)
if m2:
    u='http://136.243.15.95:2323'+m2.group(1)
    r=requests.get(u,headers={'User-Agent':UA,'Referer':'http://136.243.15.95:2323/read/2591/82416.html'},timeout=30)
    print(r.status_code,len(r.content),r.headers.get('content-type'))
    print(r.text[:1500])
    open('work/senhuang_ajax.html','w',encoding='utf-8').write(r.text)
