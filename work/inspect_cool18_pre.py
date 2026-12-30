# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('probe_51_cool18.html',encoding='utf-8',errors='replace').read()
m=re.search(r'<pre[^>]*>(.*?)</pre>',h,re.S)
t=m.group(1) if m else ''
t=re.sub(r'<[^>]+>','',t)
t=t.replace('&quot;','"').replace('&amp;','&')
print('len',len(t))
for m in re.finditer(r'第[一二三四五六七八九十\d]+章',t):
    print(m.start(),repr(t[m.start():m.start()+80]))
