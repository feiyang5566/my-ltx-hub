# -*- coding: utf-8 -*-
import os, sys, io, json, re, glob
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0,'work')
sys.path.insert(0,r'C:\Users\henry\Desktop\deepseek\handoff\源代码')
from extra_adapters import atomic_text
from chunshuge_downloader.engine import safe_filename

CACHE=r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data\cache'
OUT=r'C:\Users\henry\Desktop\书籍'
books=json.load(open(r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge\all87.json',encoding='utf-8'))['books']

def uaa_ch(did, cid):
    f=os.path.join(CACHE,'uaa','chapters',cid+'.json')
    if not os.path.exists(f): return None
    j=json.load(open(f,encoding='utf-8'))
    if len(j.get('content',''))<1000: return None
    return j

def cool18_chapters(fn):
    h=open(fn,encoding='utf-8',errors='replace').read()
    m=re.search(r'<pre[^>]*>(.*?)</pre>',h,re.S)
    if not m: return []
    t=re.sub(r'<[^>]+>','',m.group(1)).replace('&quot;','"').replace('&amp;','&')
    marks=list(re.finditer(r'第\d+章',t))
    out=[]
    for i,mm in enumerate(marks):
        end=marks[i+1].start() if i+1<len(marks) else len(t)
        seg=t[mm.start():end].strip()
        if len(seg)>100: out.append(seg)
    return out

def write_partial(idx,title,source,blocks,expected,got,reason):
    body='《%s》\n来源：%s\n\n【说明：本书未完整取得——%s。以下为已获取的部分。】\n\n'%(title,source,reason)
    body+= '\n\n'.join(blocks)+'\n'
    fname='%02d %s.txt'%(idx,safe_filename(title))
    atomic_text(os.path.join(OUT,fname),body)
    print('WROTE',fname,'chars',len(body),'got',got,'/',expected)

# 47
idx=47; title=books[idx-1]['title']; did='1294009467133890560'
m=json.load(open(os.path.join(CACHE,'uaa','meta',did+'.json'),encoding='utf-8'))
blocks=[]
for c in m['chapters']:
    j=uaa_ch(did,c['cid'])
    if j: blocks.append(j['title']+'\n'+j['content'].strip())
write_partial(idx,title,'UAA',blocks,len(m['chapters']),len(blocks),
              'UAA 每天免费观看 10 章额度已用完，其余章节需 VIP/U 币；已含 UAA 第1-5、54-55 章')

# 51
idx=51; title=books[idx-1]['title']; did='1294954471205507072'
m=json.load(open(os.path.join(CACHE,'uaa','meta',did+'.json'),encoding='utf-8'))
c18=m['chapters'][-1]
u18=uaa_ch(did,c18['cid'])
blocks=cool18_chapters('probe_51_cool18.html')
if u18: blocks.append(u18['title']+'\n'+u18['content'].strip())
write_partial(idx,title,'Cool18 + UAA',blocks,len(m['chapters']),len(blocks),
              'UAA 每天免费观看 10 章额度已用完，其余章节需 VIP/U 币；已含第1-5章及第18章')
