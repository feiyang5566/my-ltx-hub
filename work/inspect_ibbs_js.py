# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('probe_26_ibbs.html',encoding='utf-8').read()
for kw in ['加载第','chapter','api','__NEXT','json','thread']:
    idx=[m.start() for m in re.finditer(kw,h)]
    print(kw,len(idx),idx[:10])
for m in re.finditer(r'(fetch|axios|XMLHttpRequest)[^;]{0,200}',h):
    print('FETCH',m.group(0)[:250])
for m in re.finditer(r'["\'](/[^"\']*(?:api|chapter|thread)[^"\']*)["\']',h):
    print('URL',m.group(1)[:200])
print('--- scripts')
for m in re.finditer(r'<script([^>]*)>(.*?)</script>',h,re.S):
    attrs=m.group(1); body=m.group(2).strip()
    if body and ('chapter' in body or 'api' in body or 'fetch' in body):
        print('SCRIPT',attrs[:200],len(body)); print(body[:1500])
