# -*- coding: utf-8 -*-
import requests, re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
url='http://136.243.15.95:2323/read/2591/82416.html'
r=s.get(url,timeout=30)
print(r.status_code,len(r.content),r.encoding,r.apparent_encoding,r.url)
open('probe_senhuang_ch1.html','wb').write(r.content)
h=r.content.decode('utf-8','replace')
for pat in ['id="content"','class="content"','chapter-content','read-content','content']:
    idx=[m.start() for m in re.finditer(re.escape(pat),h)]
    print(pat,len(idx),idx[:6])
t=re.sub(r'<script.*?</script>','',h,flags=re.S)
t=re.sub(r'<style.*?</style>','',t,flags=re.S)
t=re.sub(r'<[^>]+>','\n',t)
t=re.sub(r'\n\s*\n+','\n',t)
print(t[:4000])
