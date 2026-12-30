# -*- coding: utf-8 -*-
import sys, os, io, time, json, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import ChunshugeClient, build_query_payload
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))
c = ChunshugeClient(cookie_file=os.path.join(DATA, 'chunshuge_cookies.json'), log=lambda m: print('LOG:', m), load_browser_cookies=False)

s = requests.Session()
s.headers.update(dict(c.s.headers))
params2 = {'include': ['母子'], 'exclude': ['父女', '姐弟兄妹', '其他乱伦', '岳母继母这类', '公公叔伯这类'],
           'bucket': '必看', 'sort': 'heat', 'max_results': 200}
p = build_query_payload(params2, meta, page=1)
for page in range(1, 6):
    p['page'] = page
    r = s.post('https://chunshuge.com/api/query', json=p, timeout=40)
    print('page', page, 'status', r.status_code, 'body', r.text[:200].replace('\n', ' '), 'cookies', [(ck.name, ck.domain) for ck in s.cookies], flush=True)
    try:
        j = r.json()
        if j.get('needPass'):
            print(' solving pow...', flush=True)
            c.s = s  # reuse session so _save_cookies works
            ok = c._pass_pow(s)
            print(' pow ok?', ok, flush=True)
        elif j.get('needVerify'):
            c.s = s
            ok = c._pass_slide(s)
            print(' slide ok?', ok, flush=True)
    except Exception as e:
        print(' parse err', e, flush=True)
    time.sleep(1.5)
