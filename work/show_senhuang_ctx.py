# -*- coding: utf-8 -*-
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
h=open('probe_senhuang_ch1.html',encoding='utf-8').read()
i=h.find('class="content"')
print(h[i-500:i+3000])
