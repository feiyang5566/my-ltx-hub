# -*- coding: utf-8 -*-
import sys, os, io, json, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0,'work')
sys.path.insert(0,r'C:\Users\henry\Desktop\deepseek\handoff\源代码')
from extra_adapters import BanshanrenAdapter, UaaAdapter, IbbsAdapter, atomic_text
from chunshuge_downloader.engine import safe_filename

SRC=r'C:\Users\henry\Desktop\deepseek\handoff\源代码'
CACHE=os.path.join(SRC,'chunshuge_downloader','data','cache')
OUT=r'C:\Users\henry\Desktop\书籍'
books=json.load(open(os.path.join(SRC,'chunshuge','all87.json'),encoding='utf-8'))['books']

def log(m): print('[%s] %s'%(time.strftime('%H:%M:%S'),m),flush=True)
def save(idx,title,source,chapters):
    body='《%s》\n来源：%s\n\n'%(title,source)+'\n\n'.join(chapters)+'\n'
    fname='%02d %s.txt'%(idx,safe_filename(title))
    atomic_text(os.path.join(OUT,fname),body)
    return fname,len(body)

bsr=BanshanrenAdapter(CACHE,log=log,workers=2)
bsr_map=[
 (6,'lvmaofuqinsaomeimufeimuburangwairencao'),
 (17,'dayunvzhanshendefeicaierzi'),
 (24,'shimuzaishang'),
 (43,'tongzhuyigewuyanxia'),
 (80,'beixinaochengxingairenoudemama'),
]
recs=[]
for idx,slug in bsr_map:
    title=books[idx-1]['title']
    log('BSR %02d %s'%(idx,title))
    r=bsr.download(slug)
    log('  got %s/%s chars %s complete %s %s'%(r['got'],r['expected'],r['chars'],r['complete'],r['reason']))
    fname,body_len=save(idx,title,r['source_name'],r['chapters'])
    recs.append({'index':idx,'title':title,'source':r['source_name'],'file':fname,'expected':r['expected'],'got':r['got'],'chars':r['chars'],'complete':r['complete'],'reason':r['reason']})

# UAA for 47,51 (member + guest chapters)
uaa=UaaAdapter(CACHE,os.path.join(SRC,'chunshuge_downloader','data','uaa_cookies.txt'),'work/uaa47_intro2.cookies.json',log=log,workers=1)
uaa.min_interval=0.4
for idx,did in [(47,'1294009467133890560'),(51,'1294954471205507072')]:
    title=books[idx-1]['title']
    log('UAA %02d %s'%(idx,title))
    r=uaa.download(did)
    log('  got %s/%s chars %s complete %s %s'%(r['got'],r['expected'],r['chars'],r['complete'],r['reason']))
    if r['chapters']:
        fname,body_len=save(idx,title,r['source_name'],r['chapters'])
        recs.append({'index':idx,'title':title,'source':r['source_name'],'file':fname,'expected':r['expected'],'got':r['got'],'chars':r['chars'],'complete':r['complete'],'reason':r['reason']})

# iBBS for 26
ib=IbbsAdapter(CACHE,log=log,workers=2)
idx=26
title=books[idx-1]['title']
log('IBBS %02d %s'%(idx,title))
r=ib.download('6a54ad56ae23caa351aeac54')
log('  got %s/%s chars %s complete %s %s'%(r['got'],r['expected'],r['chars'],r['complete'],r['reason']))
if r['chapters']:
    fname,body_len=save(idx,title,r['source_name'],r['chapters'])
    recs.append({'index':idx,'title':title,'source':r['source_name'],'file':fname,'expected':r['expected'],'got':r['got'],'chars':r['chars'],'complete':r['complete'],'reason':r['reason']})

json.dump(recs,open('work/final_extras_records.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
log('DONE')
