# -*- coding: utf-8 -*-
import sys, os, io, time, json, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import build_query_payload, UA
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))
acc = json.load(open(os.path.join(DATA, 'account.json'), encoding='utf-8'))

s = requests.Session()
s.headers.update({'User-Agent': UA, 'Referer': 'https://chunshuge.com/04%E9%80%89%E4%B9%A6%E5%8F%B0.html', 'Origin': 'https://chunshuge.com'})
r = s.post('https://chunshuge.com/api/account/login', json={'mail': acc['mail'], 'password': acc['password']}, timeout=20)
print('login', r.status_code, r.text[:100], 'csg_in?', bool(s.cookies.get('csg_in')), flush=True)

for label, inc, exc in [('人妻 必看', ['人妻'], []), ('母子 87', ['母子'], ['父女', '姐弟兄妹', '其他乱伦', '岳母继母这类', '公公叔伯这类'])]:
    p = build_query_payload({'include': inc, 'exclude': exc, 'bucket': '必看', 'sort': 'heat', 'max_results': 20}, meta, page=1)
    for page in (1, 2):
        p['page'] = page
        t = time.time()
        try:
            r = s.post('https://chunshuge.com/api/query', json=p, timeout=30)
            print(label, 'page', page, r.status_code, '%.1fs' % (time.time()-t), r.text[:160].replace('\n', ' '), flush=True)
        except Exception as e:
            print(label, 'page', page, 'ERR %.1fs' % (time.time()-t), type(e).__name__, flush=True)
        time.sleep(1.5)
