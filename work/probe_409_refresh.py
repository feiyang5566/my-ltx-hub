# -*- coding: utf-8 -*-
import sys, os, io, time, json, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import ChunshugeClient, build_query_payload
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))
c = ChunshugeClient(cookie_file=os.path.join(DATA, 'chunshuge_cookies.json'), log=lambda m: print('LOG:', m), load_browser_cookies=False)
c.auto_verify = True

s = requests.Session()
s.headers.update(dict(c.s.headers))

params2 = {'include': ['母子'], 'exclude': ['父女', '姐弟兄妹', '其他乱伦', '岳母继母这类', '公公叔伯这类'],
           'bucket': '必看', 'sort': 'heat', 'max_results': 200}
p = build_query_payload(params2, meta, page=1)
for page in range(1, 8):
    p['page'] = page
    for attempt in range(5):
        r = s.post('https://chunshuge.com/api/query', json=p, timeout=40)
        j = {}
        try: j = r.json()
        except Exception: pass
        print('page', page, 'attempt', attempt, 'status', r.status_code, j.get('total'), j.get('错误'), flush=True)
        if r.status_code == 200:
            break
        if r.status_code == 409:
            print('  -> refreshing session via GET / and /api/site ...', flush=True)
            s.get('https://chunshuge.com/04%E9%80%89%E4%B9%A6%E5%8F%B0.html', timeout=20)
            sr = s.get('https://chunshuge.com/api/site', timeout=20)
            print('  -> site status', sr.status_code, 'cookies now', [(ck.name) for ck in s.cookies], flush=True)
            time.sleep(1)
            continue
        if j.get('needPass') or r.status_code == 403:
            c._pass_pow(s)
            time.sleep(0.6)
            continue
        if j.get('needVerify') or r.status_code == 429:
            c._pass_slide(s)
            time.sleep(0.6)
            continue
        time.sleep(2)
    time.sleep(1.2)
