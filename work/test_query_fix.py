# -*- coding: utf-8 -*-
import sys, os, io, time, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import ChunshugeClient, build_query_payload
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
c = ChunshugeClient(cookie_file=os.path.join(DATA, 'chunshuge_cookies.json'), log=print, load_browser_cookies=False)
c.auto_verify = True
print('site me:', end=' ')
try:
    r = c.s.get('https://chunshuge.com/api/site', timeout=30)
    print(r.status_code, r.json().get('me'))
except Exception as e:
    print('ERR', e)
meta = c.meta()
print('meta loaded, f05 keys:', list((meta.get('f05') or {}).keys())[:5] if isinstance(meta.get('f05'), dict) else type(meta.get('f05')))
params = {'include': ['人妻'], 'exclude': [], 'bucket': '必看', 'finish': '', 'sort': 'heat', 'q': '', 'mode': 'main', 'max_results': 20}
payload = build_query_payload(params, meta, page=1)
t = time.time()
j = c.query(payload)
print('query ok total', j.get('total'), 'books', len(j.get('books') or []), 'elapsed %.1fs' % (time.time() - t))
for b in (j.get('books') or [])[:3]:
    print(' ', b.get('title'))
