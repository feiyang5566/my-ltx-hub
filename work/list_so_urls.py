# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
for fn in ['work/so47.html','work/so51.html']:
    h=open(fn,encoding='utf-8',errors='replace').read()
    print('===',fn)
    urls=set(re.findall(r'https?://[a-z0-9.-]+\.[a-z]{2,}/[^\s"<>]*',h,re.I))
    for u in sorted(urls):
        if any(k in u for k in ['so.com','360','bing','google','w3.org','schema.org','baidu','qq.com','jsdelivr','gstatic']): continue
        print(' ',u[:180])
