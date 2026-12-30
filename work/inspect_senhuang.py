# -*- coding: utf-8 -*-
import re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('probe_52_senhuang.html',encoding='utf-8').read()
print('len',len(h))
doc=LH.fromstring(h)
print('title',doc.xpath('string(//title)')[:200])
# links
links=[]
for a in doc.xpath('//a[@href]'):
    href=a.get('href'); t=''.join(a.itertext()).strip()
    if '/book/2591/' in href or 'chapter' in href.lower() or 'read' in href.lower():
        links.append((href,t[:80]))
print('links',len(links))
for x in links[:20]: print(x)
print('...')
for x in links[-10:]: print(x)
# text
t=re.sub(r'<script.*?</script>','',h,flags=re.S)
t=re.sub(r'<style.*?</style>','',t,flags=re.S)
t=re.sub(r'<[^>]+>','\n',t)
t=re.sub(r'\n\s*\n+','\n',t)
print(t[:3000])
