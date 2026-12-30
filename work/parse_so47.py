# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('work/so47.html',encoding='utf-8',errors='replace').read()
print('len',len(h))
for m in re.finditer(r'href="([^"]+)"[^>]*>(.*?)</a>',h,re.S):
    u=m.group(1); t=re.sub('<[^>]+>','',m.group(2)).strip()
    if 'fzhl' in u or '魔女' in t or 'test' in t or '长歌' in t:
        print(u[:300],'|',t[:100])
for m in re.finditer(r'https?://[a-z0-9.-]*fzhl[^\s"\'<>]*',h,re.I):
    print('URL',m.group(0)[:200])
