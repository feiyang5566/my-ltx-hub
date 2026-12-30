# -*- coding: utf-8 -*-
import sys, os, io, time, json, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import ChunshugeClient, build_query_payload
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')

meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))
print('snapshot f05 type', type(meta.get('f05')))
params = {'include': ['人妻'], 'exclude': [], 'bucket': '必看', 'finish': '', 'sort': 'heat', 'q': '', 'mode': 'main', 'max_results': 20}
payload = build_query_payload(params, meta, page=1)
print('theme payload:', json.dumps(payload['theme'], ensure_ascii=False), 'screen:', payload['screen'])

c = ChunshugeClient(cookie_file=os.path.join(DATA, 'chunshuge_cookies.json'), log=lambda m: print('LOG:', m), load_browser_cookies=False)
c.s.headers['Connection'] = 'close'
r0 = c.s.get('https://chunshuge.com/api/site', timeout=15)
print('site', r0.status_code, r0.json().get('me'), flush=True)

t = time.time()
try:
    r = c.s.post('https://chunshuge.com/api/query', json=payload, timeout=75)
    print('direct status', r.status_code, 'time %.1fs' % (time.time()-t), 'len', len(r.content), flush=True)
    j = r.json()
    print('total', j.get('total'), 'books', len(j.get('books') or []), 'err', j.get('错误'), flush=True)
except Exception as e:
    print('direct failed after %.1fs: %r' % (time.time()-t, e), flush=True)
