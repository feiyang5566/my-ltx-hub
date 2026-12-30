# -*- coding: utf-8 -*-
import sys,io,json
sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding='utf-8')
sys.path.insert(0,'work')
from extra_adapters import UaaAdapter
import requests
from lxml import html as LH
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
b=json.load(open('work/uaa47_intro2.cookies.json',encoding='utf-8'))
cf=[c['value'] for c in b if 'uaa' in c['domain'] and c['name']=='cf_clearance'][0]
s=requests.Session(); s.headers.update({'User-Agent':UA})
s.cookies.set('cf_clearance',cf)
for did,cid in [('1236402735180550144','1269802688921604096'),('1197301132423204864','1262938511196164096'),('1120134711444901888','1120835779132788736'),('1294009467133890560','1297953713348022272')]:
    r=s.get('https://www.uaa.com/novel/intro?id='+did,timeout=30)
    doc=LH.fromstring(r.text)
    found=None
    for a in doc.xpath('//a[contains(@href,"/novel/chapter?id=")]'):
        if cid in a.get('href'):
            found=''.join(a.itertext()).strip(); break
    print(did,cid,repr(found))
