# -*- coding: utf-8 -*-
import sys,io,json,requests
sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding='utf-8')
from lxml import html as LH
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
b=json.load(open('work/uaa47_intro2.cookies.json',encoding='utf-8'))
cf=[c['value'] for c in b if 'uaa' in c['domain'] and c['name']=='cf_clearance'][0]
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
s.cookies.set('cf_clearance',cf)
for cid in ['1269802688921604096','1262938511196164096']:
    r=s.get('https://www.uaa.com/novel/chapter?id='+cid,timeout=30)
    d=LH.fromstring(r.text); ps=d.xpath('//div[contains(@class,"reader-body")]/p')
    print(cid,r.status_code,len(r.text),'paras',len(ps),'hidden','以下正文内容已隐藏' in r.text)
