# -*- coding: utf-8 -*-
import sys, os, io, time, json, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import ChunshugeClient, build_query_payload
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'
def mk():
    s = requests.Session()
    s.headers.update({'User-Agent': UA, 'Referer': 'https://chunshuge.com/04%E9%80%89%E4%B9%A6%E5%8F%B0.html', 'Origin': 'https://chunshuge.com'})
    return s

s_anon = mk()
acc = json.load(open(os.path.join(DATA, 'account.json'), encoding='utf-8'))
r = s_anon.post('https://chunshuge.com/api/account/login', json={'mail': acc['mail'], 'password': acc['password']}, timeout=20)
csg_in = s_anon.cookies.get('csg_in')
print('login csg_in?', bool(csg_in), flush=True)

s_login = mk()
s_login.cookies.set('csg_in', csg_in, domain='.chunshuge.com', path='/')

for name, sess in [('anon', mk()), ('with_csg_in', s_login), ('anon2', mk())]:
    if name.startswith('anon'):
        # remove cookies for anon2
        s_clean = mk()
    else:
        s_clean = sess
    for label, inc in [('人妻 必看', ['人妻']), ('母子 必看', ['母子'])]:
        p = build_query_payload({'include': inc, 'exclude': [], 'bucket': '必看', 'sort': 'heat', 'max_results': 20}, meta, page=1)
        t = time.time()
        try:
            r = s_clean.post('https://chunshuge.com/api/query', json=p, timeout=50)
            print(name, label, r.status_code, '%.1fs' % (time.time()-t), r.text[:120].replace('\n',' '), flush=True)
        except Exception as e:
            print(name, label, 'ERR %.1fs' % (time.time()-t), type(e).__name__, flush=True)
