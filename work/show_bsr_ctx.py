# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('probe_bsr_chapter.html',encoding='utf-8').read()
i=h.find('七月的阳光')
print('idx',i)
print(h[max(0,i-1500):i+2500])
