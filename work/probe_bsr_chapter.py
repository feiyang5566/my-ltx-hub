# -*- coding: utf-8 -*-
import requests, re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
url='https://www.banshanren.com/novel/lvmaofuqinsaomeimufeimuburangwairencao/1265677225554871090'
r=s.get(url, timeout=25)
print(r.status_code, len(r.text), r.url)
open('probe_bsr_chapter.html','w',encoding='utf-8').write(r.text)
h=r.text
for pat in ['id="content"','class="content"','chapter-content','read-content','article','正文','章']:
    idx=[m.start() for m in re.finditer(re.escape(pat),h)]
    print(pat, len(idx), idx[:5])
# print text around likely content
for pat in ['id="content"','class="content"','chapter-content','read-content']:
    i=h.find(pat)
    if i>=0:
        print('---',pat,i); print(h[max(0,i-300):i+1500])
