# -*- coding: utf-8 -*-
import requests, re, sys, io
from urllib.parse import quote
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
s.cookies.set('CONSENT','YES+',domain='.google.com')
r=s.get('https://www.google.com/search?q='+quote('"我的妈妈是魔女" "test old"')+'&num=20&hl=zh-CN',timeout=30)
print(r.status_code,len(r.text))
t=re.sub(r'<script.*?</script>','',r.text,flags=re.S); t=re.sub(r'<style.*?</style>','',t,flags=re.S); t=re.sub(r'<[^>]+>','\n',t); t=re.sub(r'\n\s*\n+','\n',t)
print(t[:3000])
print('urls')
for u in re.findall(r'href="(https?://[^"]+)"',r.text)[:30]: print(u[:160])
