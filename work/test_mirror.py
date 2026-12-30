# -*- coding: utf-8 -*-
import sys, os, io, time, json, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import ChunshugeClient, build_query_payload
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))
p = build_query_payload({'include': ['母子'], 'exclude': [], 'bucket': '必看', 'sort': 'heat', 'max_results': 20}, meta, page=1)

for host in ['https://chunshuge.com', 'https://chunshuge.org']:
    s = requests.Session()
    s.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36',
                      'Referer': host + '/04%E9%80%89%E4%B9%A6%E5%8F%B0.html', 'Origin': host})
    try:
        r0 = s.get(host + '/api/site', timeout=15)
        print(host, 'site', r0.status_code, r0.json().get('pub'), flush=True)
    except Exception as e:
        print(host, 'site err', e, flush=True)
    t = time.time()
    try:
        r = s.post(host + '/api/query', json=p, timeout=45)
        print(host, 'query', r.status_code, '%.1fs' % (time.time()-t), r.text[:350].replace('\n', ' '), flush=True)
    except Exception as e:
        print(host, 'query err', '%.1fs' % (time.time()-t), type(e).__name__, flush=True)
