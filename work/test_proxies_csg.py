# -*- coding: utf-8 -*-
import sys, os, io, time, json, concurrent.futures, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import build_query_payload, UA
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))
p = build_query_payload({'include': ['人妻'], 'exclude': [], 'bucket': '必看'}, meta, page=1)
proxies = [x for x in json.load(open(os.path.join(DATA, 'proxies_builtin.json'), encoding='utf-8')) if x.get('status') == 'ok']
print('testing', len(proxies), 'proxies', flush=True)

def test(x):
    u = x['url']
    s = requests.Session()
    s.headers.update({'User-Agent': UA, 'Referer': 'https://chunshuge.com/04%E9%80%89%E4%B9%A6%E5%8F%B0.html', 'Origin': 'https://chunshuge.com'})
    s.proxies.update({'http': u, 'https': u})
    t = time.time()
    try:
        r = s.post('https://chunshuge.com/api/query', json=p, timeout=20)
        dt = time.time() - t
        j = {}
        try: j = r.json()
        except Exception: pass
        return (u, r.status_code, round(dt, 2), j.get('total'), j.get('错误'), j.get('needPass'), j.get('needVerify'), dict(s.cookies))
    except Exception as e:
        return (u, 'ERR', round(time.time()-t, 2), type(e).__name__, None, None, None, {})

with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
    for res in ex.map(test, proxies):
        print(res[:7], flush=True)
