# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
fn = sys.argv[1]
h = open(fn, encoding='utf-8', errors='replace').read()
print('len', len(h))
for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', h, re.S):
    t = re.sub('<[^>]+>', '', m.group(2)); t = re.sub(r'\s+', ' ', t).strip()
    href = m.group(1)
    if '/chapter' in href or '/read' in href or '/novel/' in href or '章' in t or '目录' in t:
        print(href[:140], '|', t[:90])
