# -*- coding: utf-8 -*-
import sys, os, json, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
src=r'C:\Users\henry\Desktop\deepseek\handoff\源代码'
sys.path.insert(0, src)
from chunshuge_downloader.engine import DownloadEngine
from chunshuge_downloader.core import ChunshugeClient

all87=json.load(open(os.path.join(src,'chunshuge','all87.json'),encoding='utf-8'))
books=all87['books']
out=r'C:\Users\henry\Desktop\书籍'
os.makedirs(out,exist_ok=True)
logf=open('work/engine_run.log','w',encoding='utf-8')
def log(msg):
    line='[%s] %s'%(time.strftime('%H:%M:%S'),msg)
    print(line,flush=True); logf.write(line+'\n'); logf.flush()
client=ChunshugeClient(cookie_file=os.path.join(src,'chunshuge_downloader','data','chunshuge_cookies.json'),log=log,load_browser_cookies=False)
client.auto_verify=True
eng=DownloadEngine(out, cache_dir=os.path.join(src,'chunshuge_downloader','data','cache'), source_mode='auto', max_book_workers=2, per_book_workers=2, log_cb=log, client=client)
items=[(i,b) for i,b in enumerate(books,1)]
recs=eng.run(items)
print('DONE',len(recs))
