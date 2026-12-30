# -*- coding: utf-8 -*-
import sys, os, io, time, json, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import ChunshugeClient, build_query_payload
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
acc = json.load(open(os.path.join(DATA, 'account.json'), encoding='utf-8'))

c = ChunshugeClient(cookie_file=os.path.join(DATA, 'chunshuge_cookies.json'), log=lambda m: print('LOG:', m), load_browser_cookies=False)
c.auto_verify = True
# fresh login in clean session to inspect cookies
s = requests.Session()
s.headers.update({'User-Agent': c.s.headers['User-Agent'], 'Referer': 'https://chunshuge.com/', 'Origin': 'https://chunshuge.com', 'Content-Type': 'application/json'})
r = s.post('https://chunshuge.com/api/account/login', json={'mail': acc['mail'], 'password': acc['password']}, timeout=30)
print('login status', r.status_code, r.text[:200], 'cookies', list(s.cookies.keys()), flush=True)
r2 = s.get('https://chunshuge.com/api/site', timeout=20)
j2 = r2.json()
print('site me', j2.get('me'), 'free', j2.get('free'), 'limits', j2.get('limits'), flush=True)
# copy cookies into client and also keep pass cookie
for k, v in s.cookies.items():
    c.s.cookies.set(k, v, domain='.chunshuge.com', path='/')

meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))
for label, inc, bucket in [('人妻 推荐', ['人妻'], '推荐'), ('人妻 必看', ['人妻'], '必看'), ('母子 必看', ['母子'], '必看')]:
    p = build_query_payload({'include': inc, 'exclude': [], 'bucket': bucket, 'sort': 'heat', 'max_results': 20}, meta, page=1)
    t = time.time()
    try:
        r = c.s.post('https://chunshuge.com/api/query', json=p, timeout=95)
        dt = time.time() - t
        print(label, r.status_code, '%.1fs' % dt, r.text[:200].replace('\n', ' '), flush=True)
    except Exception as e:
        print(label, 'ERR after %.1fs' % (time.time() - t), type(e).__name__, flush=True)
