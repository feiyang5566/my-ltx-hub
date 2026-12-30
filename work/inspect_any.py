# -*- coding: utf-8 -*-
import re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
fn=sys.argv[1]
raw=open(fn,'rb').read()
for enc in ['utf-8','gbk','gb18030','big5']:
    try:
        h=raw.decode(enc)
        print('decoded',enc,len(h))
        break
    except Exception as e:
        print('fail',enc)
doc=LH.fromstring(h)
print('title',doc.xpath('string(//title)')[:120])
# print main text snippets
t=re.sub(r'<script.*?</script>','',h,flags=re.S)
t=re.sub(r'<style.*?</style>','',t,flags=re.S)
t=re.sub(r'<[^>]+>','\n',t)
t=re.sub(r'\n\s*\n+','\n',t)
print(t[:8000])
