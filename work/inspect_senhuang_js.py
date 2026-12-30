# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('work/senhuang_ch1.html',encoding='utf-8',errors='replace').read() if False else None
import requests
r=requests.get('http://136.243.15.95:2323/read/2591/82416.html',headers={'User-Agent':'Mozilla/5.0'},timeout=30)
h=r.text
print('len',len(h))
for m in re.finditer(r'<script([^>]*)>(.*?)</script>',h,re.S):
    attrs=m.group(1); body=m.group(2).strip()
    if body and ('Loading' in body or 'content' in body or 'ajax' in body or 'read' in body or 'get' in body or 'chapter' in body):
        print('SCRIPT',attrs[:200],'len',len(body)); print(body[:2000])
for m in re.finditer(r'<script[^>]+src="([^"]+)"',h):
    print('SRC',m.group(1))
