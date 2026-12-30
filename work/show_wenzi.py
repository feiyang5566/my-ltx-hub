# -*- coding: utf-8 -*-
import requests, sys, io
from PIL import Image
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0'
for fn in ['ECYzPT','nbFts0']:
    r=requests.get('http://136.243.15.95:2323/wenzi/%s.png'%fn,headers={'User-Agent':UA},timeout=20)
    print(fn,r.status_code,len(r.content),r.headers.get('content-type'))
    open('wenzi_%s.png'%fn,'wb').write(r.content)
    im=Image.open(io.BytesIO(r.content)).convert('L')
    print(im.size, im.getextrema())
    # ascii
    w,h=im.size
    for y in range(0,h,2):
        row=''
        for x in range(0,w,1):
            v=im.getpixel((x,y))
            row += '#' if v<128 else ('.' if v<220 else ' ')
        print(row)
