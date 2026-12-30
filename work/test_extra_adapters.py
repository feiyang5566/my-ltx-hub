# -*- coding: utf-8 -*-
import sys, io, os, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0,'work')
from extra_adapters import BanshanrenAdapter, SenhuangAdapter, GlyphDecoder
b=BanshanrenAdapter('work/cache_extra', log=print, workers=1)
for slug in ['shenmewenwandepiaoliangmamajuran','lvmaofuqinsaomeimufeimuburangwairencao']:
    m=b.get_catalog(slug, force=True)
    print('BSR',slug,'chapters',len(m['chapters']),'first',m['chapters'][0],'last',m['chapters'][-1])
    obj=b._fetch_one(slug,m['chapters'][0]['cid'],m['chapters'][0]['title'],force=True)
    print('  len',len(obj['content']),'head',obj['content'][:80].replace('\n',' '))
s=SenhuangAdapter('work/cache_extra', log=print, workers=1)
m=s.get_catalog('2591', force=True)
print('SH chapters',len(m['chapters']),'first',m['chapters'][0],'last',m['chapters'][-1])
obj=s._fetch_one(m['chapters'][0]['cid'],m['chapters'][0]['title'],force=True)
print('  len',len(obj['content']),'head',obj['content'][:200].replace('\n',' '))
