# -*- coding: utf-8 -*-
import sys, os, io, json, time, threading
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0, 'work')
sys.path.insert(0, r'C:\Users\henry\Desktop\deepseek\handoff\源代码')
from extra_adapters import UaaAdapter, BanshanrenAdapter, SenhuangAdapter, atomic_text
from chunshuge_downloader.engine import safe_filename

SRC = r'C:\Users\henry\Desktop\deepseek\handoff\源代码'
DATA = os.path.join(SRC, 'chunshuge_downloader', 'data')
OUT = r'C:\Users\henry\Desktop\书籍'
CACHE = os.path.join(DATA, 'cache')
os.makedirs(OUT, exist_ok=True)

all87 = json.load(open(os.path.join(SRC, 'chunshuge', 'all87.json'), encoding='utf-8'))
books = all87['books']

def write_book(idx, title, source_name, chapters):
    body = '《%s》\n来源：%s\n' % (title, source_name)
    body += '\n\n' + '\n\n'.join(chapters) + '\n'
    fname = '%02d %s.txt' % (idx, safe_filename(title))
    atomic_text(os.path.join(OUT, fname), body)
    return fname

def log(msg):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), msg), flush=True)

uaa = UaaAdapter(CACHE, os.path.join(DATA, 'uaa_cookies.txt'), 'work/uaa47_intro2.cookies.json', log=log, workers=2)
uaa.min_interval = 0.6
bsr = BanshanrenAdapter(CACHE, log=log, workers=2)
sh = SenhuangAdapter(CACHE, log=log, workers=2)

records = []
# UAA books
uaa_map = [
    (6, '1236402735180550144'),
    (17, '1197301132423204864'),
    (24, '1310446308137504768'),
    (26, '1272962554905366528'),
    (43, '1277960529935208448'),
    (47, '1294009467133890560'),
    (51, '1294954471205507072'),
    (80, '1120134711444901888'),
]
for idx, did in uaa_map:
    b = books[idx-1]
    title = b['title']
    log('UAA start %02d %s' % (idx, title))
    try:
        uaa.get_catalog(did, force=True)
        res = uaa.download(did, progress=lambda d,n,idx=idx: None)
        log('UAA done %02d got %s/%s chars %s complete %s %s' % (idx, res['got'], res['expected'], res['chars'], res['complete'], res['reason']))
        if res['chapters'] and res['complete']:
            fname = write_book(idx, title, res['source_name'], res['chapters'])
            records.append({'index': idx, 'title': title, 'source': res['source_name'], 'file': fname,
                            'expected': res['expected'], 'got': res['got'], 'chars': res['chars'], 'complete': res['complete'], 'reason': res['reason']})
        else:
            records.append({'index': idx, 'title': title, 'source': 'UAA', 'complete': False,
                            'got': res['got'], 'expected': res['expected'], 'reason': res['reason']})
    except Exception as e:
        log('UAA FAIL %02d %s' % (idx, e))
        records.append({'index': idx, 'title': title, 'source': 'UAA', 'error': str(e)})

# Banshanren 58
idx = 58
b = books[idx-1]
log('BSR start 58 %s' % b['title'])
try:
    res = bsr.download('shenmewenwandepiaoliangmamajuran', progress=lambda d,n: None)
    log('BSR done 58 got %s/%s chars %s complete %s %s' % (res['got'], res['expected'], res['chars'], res['complete'], res['reason']))
    fname = write_book(idx, b['title'], res['source_name'], res['chapters'])
    records.append({'index': idx, 'title': b['title'], 'source': res['source_name'], 'file': fname,
                    'expected': res['expected'], 'got': res['got'], 'chars': res['chars'], 'complete': res['complete'], 'reason': res['reason']})
except Exception as e:
    log('BSR FAIL 58 %s' % e)
    records.append({'index': idx, 'title': b['title'], 'source': '搬山人', 'error': str(e)})

# Senhuang 52
idx = 52
b = books[idx-1]
log('SH start 52 %s' % b['title'])
try:
    res = sh.download('2591', progress=lambda d,n: None)
    log('SH done 52 got %s/%s chars %s complete %s %s' % (res['got'], res['expected'], res['chars'], res['complete'], res['reason']))
    fname = write_book(idx, b['title'], res['source_name'], res['chapters'])
    records.append({'index': idx, 'title': b['title'], 'source': res['source_name'], 'file': fname,
                    'expected': res['expected'], 'got': res['got'], 'chars': res['chars'], 'complete': res['complete'], 'reason': res['reason']})
except Exception as e:
    log('SH FAIL 52 %s' % e)
    records.append({'index': idx, 'title': b['title'], 'source': '森煌', 'error': str(e)})

# sxsy 46,85
for idx, fn in [(46, 'work/sxsy_334765.bin'), (85, 'work/sxsy_264053.bin')]:
    b = books[idx-1]
    log('SXSY start %02d %s' % (idx, b['title']))
    try:
        raw = open(fn, 'rb').read()
        text = raw.decode('utf-8-sig')
        # split into paragraphs/blocks for consistency; keep as one body with source header
        fname = '%02d %s.txt' % (idx, safe_filename(b['title']))
        body = '《%s》\n来源：尚香书苑（附件）\n\n' % b['title'] + text
        atomic_text(os.path.join(OUT, fname), body)
        records.append({'index': idx, 'title': b['title'], 'source': '尚香书苑（附件）', 'file': fname,
                        'expected': None, 'got': None, 'chars': len(text), 'complete': True, 'reason': ''})
        log('SXSY done %02d chars %s' % (idx, len(text)))
    except Exception as e:
        log('SXSY FAIL %02d %s' % (idx, e))
        records.append({'index': idx, 'title': b['title'], 'source': '尚香书苑（附件）', 'error': str(e)})

json.dump(records, open('work/extras_records.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
log('ALL EXTRAS DONE')
