# -*- coding: utf-8 -*-
import sys, os, io, time, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import ChunshugeClient, build_query_payload
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))
c = ChunshugeClient(cookie_file=os.path.join(DATA, 'chunshuge_cookies.json'), log=lambda m: print('LOG:', m), load_browser_cookies=False)
c.auto_verify = True

base = build_query_payload({'include': ['人妻'], 'exclude': [], 'bucket': '必看', 'finish': '', 'sort': 'heat', 'q': '', 'mode': 'main', 'max_results': 20}, meta, page=1)

variants = [
    ('preview_main', dict(base, preview=True)),
    ('mode_any', dict(base, theme=dict(base['theme'], mode='any'))),
    ('sort_new', dict(base, sort='new')),
    ('page_size_20_no_lite', dict(base, lite=False)),
]
for name, p in variants:
    t = time.time()
    try:
        r = c.s.post('https://chunshuge.com/api/query', json=p, timeout=40)
        print(name, r.status_code, '%.1fs' % (time.time()-t), 'len', len(r.content), r.text[:200].replace('\n', ' '), flush=True)
    except Exception as e:
        print(name, 'ERR after %.1fs' % (time.time()-t), type(e).__name__, str(e)[:120], flush=True)
