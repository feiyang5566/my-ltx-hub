# -*- coding: utf-8 -*-
import sys, os, io, time, json, requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import build_query_payload

DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')
meta = json.load(open(os.path.join(DATA, 'meta_snapshot.json'), encoding='utf-8'))
cks = json.load(open('work/chrome_csg_cookies.json', encoding='utf-8'))

s = requests.Session()
s.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36',
                  'Referer': 'https://chunshuge.com/04%E9%80%89%E4%B9%A6%E5%8F%B0.html', 'Origin': 'https://chunshuge.com'})
for c in cks:
    s.cookies.set(c['name'], c['value'], domain=c['domain'], path=c['path'])
print('site:', s.get('https://chunshuge.com/api/site', timeout=15).json().get('passed'), flush=True)

for label, inc, exc in [('人妻', ['人妻'], []), ('母子87', ['母子'], ['父女', '姐弟兄妹', '其他乱伦', '母系长辈', '父系其他'])]:
    p = build_query_payload({'include': inc, 'exclude': exc, 'bucket': '必看'}, meta, page=1)
    for page in (1, 2, 3):
        p['page'] = page
        t = time.time()
        r = s.post('https://chunshuge.com/api/query', json=p, timeout=30)
        j = r.json() if r.text.startswith('{') else {}
        print(label, 'p', page, r.status_code, '%.2fs' % (time.time()-t), 'total', j.get('total'), 'err', j.get('错误'), flush=True)
        time.sleep(1)
