# -*- coding: utf-8 -*-
import re, sys, io
from lxml import html as LH
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
for fn in ['sxsy_probe_383148.html','sxsy_probe_366555.html','sxsy_probe_367336.html']:
    h=open(fn,encoding='utf-8',errors='replace').read()
    doc=LH.fromstring(h)
    print('=====',fn,doc.xpath('string(//title)')[:120])
    # find post content
    for div in doc.xpath('//td[contains(@class,"t_f")]'):
        txt=' '.join(div.itertext()).strip()
        if len(txt)>100:
            print('POST len',len(txt),txt[:1500])
    print('--- links')
    for a in doc.xpath('//a[@href]'):
        href=a.get('href'); tx=''.join(a.itertext()).strip()
        if any(k in href.lower() for k in ['attachment','aid=','mod=attachment','thread-']) or any(k in tx for k in ['附件','下载','购买','金币']):
            print(href[:160],'|',tx[:80])
