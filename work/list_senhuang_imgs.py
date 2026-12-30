# -*- coding: utf-8 -*-
import re, collections, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('probe_senhuang_ch1.html',encoding='utf-8').read()
imgs=re.findall(r'<img src="(/wenzi/[^"]+)"',h)
print('count',len(imgs))
c=collections.Counter(imgs)
for k,v in c.most_common(): print(v,k)
