# -*- coding: utf-8 -*-
import sys, io
from PIL import Image
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
for fn in ['ECYzPT','nbFts0']:
    im=Image.open('wenzi_%s.png'%fn).convert('L')
    w,h=im.size
    print('---',fn,im.size)
    for y in range(h):
        row=''
        for x in range(w):
            v=im.getpixel((x,y))
            row += '#' if v<80 else ('+' if v<160 else ('.' if v<230 else ' '))
        print(row)
