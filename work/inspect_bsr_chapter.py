# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('probe_bsr_chapter.html',encoding='utf-8').read()
print('len',len(h))
# strip scripts/styles and show first 5000 chars of text
t=re.sub(r'<script.*?</script>','',h,flags=re.S)
t=re.sub(r'<style.*?</style>','',t,flags=re.S)
t=re.sub(r'<[^>]+>','\n',t)
t=re.sub(r'\n\s*\n+','\n',t)
print(t[:6000])
