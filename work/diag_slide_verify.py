# -*- coding: utf-8 -*-
import sys, os, io, time, json, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import ChunshugeClient, build_query_payload, UA, BASE
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))

s = requests.Session()
s.headers.update({'User-Agent': UA, 'Referer': 'https://chunshuge.com/04%E9%80%89%E4%B9%A6%E5%8F%B0.html', 'Origin': 'https://chunshuge.com'})
c = ChunshugeClient.__new__(ChunshugeClient)
c.s = s
c.log = lambda m: print('LOG', m, flush=True)
c.cookie_file = None
c.persist_txt = False

p = build_query_payload({'include': ['母子'], 'exclude': ['父女', '姐弟兄妹', '其他乱伦', '母系长辈', '父系其他'], 'bucket': '必看'}, meta, page=1)
r = s.post(BASE + '/api/query', json=p, timeout=20)
print('initial query', r.status_code, r.text[:120], flush=True)
for attempt in range(6):
    rp = s.get(BASE + '/api/slide?n=3', timeout=20)
    print('slide get', rp.status_code, 'cookies in', [(k.name, k.domain, k.path) for k in s.cookies], flush=True)
    if rp.status_code != 200:
        print(' slide body', rp.text[:200], flush=True)
        time.sleep(2)
        continue
    j = rp.json()
    print(' slide kind', j.get('kind'), 'key', j.get('key'), 'x', j.get('x'), 'y', j.get('y'), flush=True)
    cands = c._slide_candidates(j, limit=4)
    print(' cands', cands, flush=True)
    for x, y in cands[:3]:
        tok = 'slide:%s:%d:%d' % (j['key'], x, y)
        rv = s.post(BASE + '/api/verify', json={'turnstile': tok}, timeout=20)
        print('  verify', (x, y), rv.status_code, rv.text[:120], 'set-cookie:', rv.headers.get('set-cookie', '')[:120], flush=True)
        if rv.status_code == 200:
            break
        time.sleep(0.5)
    # test query right after verify
    r2 = s.post(BASE + '/api/query', json=p, timeout=20)
    print(' query after verify:', r2.status_code, r2.text[:120], flush=True)
    if r2.status_code == 200:
        break
    time.sleep(1)
