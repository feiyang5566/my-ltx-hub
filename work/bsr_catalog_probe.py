# -*- coding: utf-8 -*-
import requests, re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
s=requests.Session(); s.headers.update({'User-Agent':UA,'Accept-Language':'zh-CN,zh;q=0.9'})
slugs={
'06':'lvmaofuqinsaomeimufeimuburangwairencao',
'17':'dayunvzhanshendefeicaierzi',
'24':'shimuzaishang',
'43':'tongzhuyigewuyanxia',
'58':'shenmewenwandepiaoliangmamajuran',
'80':'beixinaochengxingairenoudemama',
}
for k,slug in slugs.items():
    url='https://www.banshanren.com/novel/'+slug
    r=s.get(url,timeout=25)
    doc=LH.fromstring(r.text)
    links=[]
    for a in doc.xpath('//a[contains(@href,"/novel/%s/")]'%slug):
        href=a.get('href'); txt=''.join(a.itertext()).strip()
        if re.search(r'/novel/%s/\d+$'%re.escape(slug),href) and txt:
            links.append((href,txt))
    # dedupe by href
    seen=set(); uniq=[]
    for h,t in links:
        if h in seen: continue
        seen.add(h); uniq.append((h,t))
    print(k, slug, r.status_code, 'links', len(uniq))
    print('  first',uniq[0] if uniq else None)
    print('  last',uniq[-1] if uniq else None)
    # look for total chapters text
    for pat in ['共','章','全本','连载']:
        m=re.search(r'.{0,20}%s.{0,20}'%pat, doc.text_content()[:2000])
    # pagination links
    pages=set()
    for a in doc.xpath('//a[@href]'):
        href=a.get('href')
        if slug in href and ('page' in href or 'list' in href): pages.add(href)
    print('  pager links', list(pages)[:10])
