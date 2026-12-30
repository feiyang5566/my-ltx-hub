# -*- coding: utf-8 -*-
import re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
for fn in ['probe_47_cool18.html','probe_51_cool18.html']:
    h=open(fn,encoding='utf-8',errors='replace').read()
    doc=LH.fromstring(h)
    print('=====',fn,'title',doc.xpath('string(//title)')[:120])
    # print text of likely content
    t=re.sub(r'<script.*?</script>','',h,flags=re.S)
    t=re.sub(r'<style.*?</style>','',t,flags=re.S)
    t=re.sub(r'<[^>]+>','\n',t)
    t=re.sub(r'\n\s*\n+','\n',t)
    print(t[:3000])
    print('--- links')
    for a in doc.xpath('//a[@href]'):
        href=a.get('href'); tx=''.join(a.itertext()).strip()
        if any(k in href for k in ['threadview','tid=','author','search']) or any(k in tx for k in ['下一','上一','目录','作者','更多','章']):
            print(href[:160],'|',tx[:80])
