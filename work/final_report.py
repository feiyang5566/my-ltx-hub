# -*- coding: utf-8 -*-
import os, sys, io, json, glob, datetime
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
OUT=r'C:\Users\henry\Desktop\书籍'
SRC=r'C:\Users\henry\Desktop\deepseek\handoff\源代码'
books=json.load(open(os.path.join(SRC,'chunshuge','all87.json'),encoding='utf-8'))['books']
eng=json.load(open(os.path.join(os.path.dirname(SRC),'桌面书籍报告','manifest.json'),encoding='utf-8'))
by_idx={r['index']:r for r in eng['records']}
# override/add records from later downloads
for extra in ['work/extras_records.json','work/bsr_ibbs_records.json','work/final_extras_records.json']:
    if os.path.exists(extra):
        for r in json.load(open(extra,encoding='utf-8')):
            if r.get('file') or r.get('complete'):
                by_idx[r['index']]=r
overrides={
 32:{'source':'第一版主网','complete':True,'got':52,'expected':52,'reason':''},
 38:{'source':'第一版主网','complete':True,'got':22,'expected':22,'reason':''},
 57:{'source':'第一版主网','complete':True,'got':5,'expected':5,'reason':''},
 26:{'source':'iBBS','complete':True,'got':13,'expected':13,'reason':''},
 46:{'source':'尚香书苑（附件）','complete':True,'reason':''},
 85:{'source':'尚香书苑（附件）','complete':True,'reason':''},
 47:{'source':'UAA（部分）','complete':False,'got':7,'expected':55,
     'reason':'UAA 每日 10 章免费额度已用完，其余需 VIP/U 币；已含第1-5、54-55章'},
 51:{'source':'Cool18 + UAA（部分）','complete':False,'got':6,'expected':18,
     'reason':'UAA 每日 10 章免费额度已用完，其余需 VIP/U 币；已含第1-5、18章'},
}
for idx,ov in overrides.items():
    r=by_idx.setdefault(idx,{'index':idx,'title':books[idx-1]['title']})
    r.update(ov)

files=sorted(glob.glob(os.path.join(OUT,'*.txt')))
file_by_idx={}
for f in files:
    bn=os.path.basename(f)
    if bn.startswith('_'): continue
    try: file_by_idx[int(bn.split(' ',1)[0])]=bn
    except Exception: pass

records=[]
for i,b in enumerate(books,1):
    r=by_idx.get(i,{})
    fname=file_by_idx.get(i,r.get('file',''))
    path=os.path.join(OUT,fname) if fname else ''
    chars=0
    if path and os.path.exists(path):
        try: chars=len(open(path,encoding='utf-8-sig',errors='replace').read())
        except Exception: pass
    is_complete = (r.get('complete') is True) or (r.get('status') == 'complete')
    status='complete' if (is_complete and chars>0) else ('partial' if chars>0 else 'missing')
    records.append({'index':i,'title':b['title'],'status':status,
                    'source':r.get('source',''),'expected':r.get('expected'),'got':r.get('got'),
                    'chars':chars,'reason':r.get('reason',''),'file':fname})

ok=[r for r in records if r['status']=='complete']
part=[r for r in records if r['status']=='partial']
miss=[r for r in records if r['status']=='missing']
now=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
lines=['春书阁选书下载报告（最终版）','生成时间：%s'%now,
       '筛选条件：正在看「必看」；必看题材勾选「母子」；「不看」排除 父女、姐弟兄妹、其他乱伦、岳母继母这类（母系长辈）、公公叔伯这类（父系其他）',
       '筛选结果：87 本','',
       '已完整保存：%d 本'%len(ok),'仅部分章节：%d 本'%len(part),'未取得正文：%d 本'%len(miss),'',
       '一、已完整保存清单（%d 本）'%len(ok)]
for r in ok:
    lines.append('%02d | %s | 完整 | %s | %s 字符 | %s'%(r['index'],r['title'],r['source'] or '-',r['chars'],r['file']))
lines+=['','二、部分章节清单（%d 本）'%len(part)]
for r in part:
    lines.append('%02d | %s | 部分 | %s | 取得 %s/%s 章 | %s 字符 | %s | %s'%(r['index'],r['title'],r['source'] or '-',r['got'],r['expected'],r['chars'],r['reason'],r['file']))
lines+=['','三、未取得清单（%d 本）'%len(miss)]
for r in miss:
    lines.append('%02d | %s | 未取得 | %s'%(r['index'],r['title'],r['reason']))
lines+=['','说明：','1. 爱丽丝书屋（登录令牌）、第一版主网、草榴社区、搬山人、森煌、iBBS 为完整正文来源；尚香书苑为已购买附件。',
        '2. UAA 每日免费观看 10 章额度用尽后，剩余章节需 VIP 或 U 币，故 47、51 两本仅保存已取得章节。',
        '3. 每章缓存位于 chunshuge_downloader/data/cache，可断点续传。']
report='\n'.join(lines)+'\n'
open(os.path.join(OUT,'_下载报告.txt'),'w',encoding='utf-8-sig',newline='\r\n').write(report)
json.dump({'generated':now,'total':87,'complete':len(ok),'partial':len(part),'missing':len(miss),'records':records},
          open(os.path.join(OUT,'manifest.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('complete',len(ok),'partial',len(part),'missing',len(miss))
for r in part+miss: print(' ',r['index'],r['title'],r['source'],r['chars'],r['reason'])
