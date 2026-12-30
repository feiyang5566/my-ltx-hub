# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('work/ibbs_testch2.html',encoding='utf-8').read()
i=h.find('第 2 章')
print('len',len(h),'idx',i)
print(h[i-500:i+2500])
