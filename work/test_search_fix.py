# -*- coding: utf-8 -*-
import sys, os, io, time, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
PKG = r'C:\Users\henry\Desktop\deepseek\csg_downloader'
sys.path.insert(0, PKG)
from chunshuge_downloader.core import ChunshugeClient, search_books
DATA = os.path.join(PKG, 'chunshuge_downloader', 'data')

c = ChunshugeClient(cookie_file=os.path.join(DATA, 'chunshuge_cookies.json'), log=lambda m: print('LOG:', m), load_browser_cookies=False)
print('main session has csg_in:', 'csg_in' in c.s.cookies.get_dict(), flush=True)
t = time.time()
meta = c.meta()
print('meta ok in %.2fs' % (time.time() - t), type(meta.get('f05')), flush=True)

params = {'include': ['人妻'], 'exclude': [], 'bucket': '必看', 'finish': '', 'sort': 'heat', 'q': '', 'mode': 'main', 'max_results': 60}
t = time.time()
books, total, pages = search_books(c, params, meta, log=lambda m: print('SLOG:', m))
print('人妻 必看 => total', total, 'loaded', len(books), 'pages', pages, 'elapsed %.2fs' % (time.time() - t), flush=True)
for b in books[:5]:
    print('  -', b.get('title'), flush=True)

# also exact original 87 filter check
params2 = {'include': ['母子'], 'exclude': ['父女', '姐弟兄妹', '其他乱伦', '岳母继母这类', '公公叔伯这类'],
           'bucket': '必看', 'finish': '', 'sort': 'heat', 'q': '', 'mode': 'main', 'max_results': 200}
t = time.time()
books2, total2, pages2 = search_books(c, params2, meta)
print('母子筛选 => total', total2, 'loaded', len(books2), 'elapsed %.2fs' % (time.time() - t), flush=True)
