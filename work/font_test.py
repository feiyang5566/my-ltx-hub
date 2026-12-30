# -*- coding: utf-8 -*-
import sys, io
from PIL import Image, ImageDraw, ImageFont
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
fonts=['C:/Windows/Fonts/simsun.ttc','C:/Windows/Fonts/msyh.ttc','C:/Windows/Fonts/simhei.ttf','C:/Windows/Fonts/simkai.ttf','C:/Windows/Fonts/simfang.ttf']
for fp in fonts:
    for ch in ['马','道']:
        try:
            f=ImageFont.truetype(fp,16)
        except Exception as e:
            print('ERR',fp,e); continue
        im=Image.new('L',(24,24),255); d=ImageDraw.Draw(im); d.text((2,2),ch,font=f,fill=0)
        bbox=im.getbbox()
        print('---',fp.split('/')[-1],ch,bbox)
        w,h=im.size
        for y in range(0,h,1):
            row=''
            for x in range(0,w,1):
                v=im.getpixel((x,y)); row += '#' if v<80 else ('+' if v<160 else ('.' if v<230 else ' '))
            if row.strip(): print(row)
