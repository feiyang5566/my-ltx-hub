# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('probe_47_cool18.html',encoding='utf-8',errors='replace').read()
for m in re.finditer(r'<form[^>]*>',h):
    print('FORM',m.group(0)[:300])
    print(h[m.start():m.start()+1200].replace('\n',' ')[:1200])
for kw in ['search','搜索','关键字','author','作者']:
    idx=[m.start() for m in re.finditer(kw,h)]
    print(kw,len(idx),idx[:10])
