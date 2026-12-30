# -*- coding: utf-8 -*-
import re, sys, io, json, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
report=open(r'C:\Users\henry\Desktop\deepseek\handoff\桌面书籍报告\_下载报告.txt',encoding='utf-8').read()
old={}
for line in report.splitlines():
    m=re.match(r'^(\d{2}) \| (.+?) \| 完整 \| (.+?) \| (.+?) \| (\d+) 字符',line)
    if m:
        old[int(m.group(1))]={'title':m.group(2),'source':m.group(3),'sections':m.group(4),'chars':int(m.group(5))}
man=json.load(open(r'C:\Users\henry\Desktop\书籍\manifest.json',encoding='utf-8'))
cur={r['index']:r for r in man['records']}
print('total old',len(old),'cur',len(cur))
for i in range(1,88):
    o=old.get(i); c=cur.get(i)
    if not o:
        print('MISSING IN OLD',i,c['title'] if c else '')
        continue
    if not c or c['status']!='complete':
        print('NOT COMPLETE',i,o['title'],'old',o['chars'],'cur',c['status'] if c else None)
        continue
    ratio=c['chars']/o['chars'] if o['chars'] else 0
    if ratio < 0.85:
        print('SMALLER',i,o['title'],'old',o['chars'],o['source'],o['sections'],'cur',c['chars'],c['source'])
