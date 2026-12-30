# -*- coding: utf-8 -*-
import re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
raw=open('probe_52_sexinsex.html','rb').read()
h=raw.decode('gb18030','replace')
print('len',len(h))
doc=LH.fromstring(h)
print('title',doc.xpath('string(//title)')[:200])
# links containing attachment / tid / txt
for a in doc.xpath('//a[@href]'):
    href=a.get('href'); t=''.join(a.itertext()).strip()
    if any(k in href.lower() for k in ['attachment','tid=','mod=viewthread','forum.php?mod=viewthread','txt','zip','rar']) or '附件' in t or '下载' in t:
        print(href[:160],'|',t[:80])
# text
t=re.sub(r'<script.*?</script>','',h,flags=re.S)
t=re.sub(r'<style.*?</style>','',t,flags=re.S)
t=re.sub(r'<[^>]+>','\n',t)
t=re.sub(r'\n\s*\n+','\n',t)
print(t[:5000])
