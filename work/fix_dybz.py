# -*- coding: utf-8 -*-
import sys, os, io, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
SRC=r'C:\Users\henry\Desktop\deepseek\handoff\源代码'
sys.path.insert(0,SRC)
from chunshuge_downloader.adapters import DybzAdapter
from chunshuge_downloader.engine import safe_filename
from extra_adapters import atomic_text

CACHE=os.path.join(SRC,'chunshuge_downloader','data','cache')
OUT=r'C:\Users\henry\Desktop\书籍'
all87=json.load(open(os.path.join(SRC,'chunshuge','all87.json'),encoding='utf-8'))
books=all87['books']
d=DybzAdapter(CACHE,log=print,workers=2)
for idx in [32,38,57]:
    b=books[idx-1]
    dids=[u.split(':',1)[1] for u in b['entries'] if u.startswith('第一版主:')]
    print('BOOK',idx,b['title'],'dybz ids',dids)
    best=None
    for did in dids:
        r=d.download(did)
        print(' ',did,r['expected'],r['got'],r['chars'],r['complete'],r['reason'][:80])
        if r['chapters'] and (best is None or r['chars']>best['chars']):
            best=r
    if best:
        body='《%s》\n来源：第一版主网\n\n'%b['title']+'\n\n'.join(best['chapters'])+'\n'
        fname='%02d %s.txt'%(idx,safe_filename(b['title']))
        atomic_text(os.path.join(OUT,fname),body)
        print('  WROTE',fname,len(body))
