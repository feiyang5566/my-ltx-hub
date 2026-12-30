# -*- coding: utf-8 -*-
import sys, io, numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
font_path='C:/Windows/Fonts/msyh.ttc'
def render(ch,size=16):
    f=ImageFont.truetype(font_path,size)
    im=Image.new('L',(32,32),255); d=ImageDraw.Draw(im); d.text((4,4),ch,font=f,fill=0)
    a=255-np.array(im,dtype=np.float32)
    ys,xs=np.where(a>8)
    if len(xs)==0: return None
    return a[ys.min():ys.max()+1, xs.min():xs.max()+1]
def target(fn):
    im=Image.open(fn).convert('L')
    a=255-np.array(im,dtype=np.float32)
    ys,xs=np.where(a>8)
    return a[ys.min():ys.max()+1, xs.min():xs.max()+1]
def sim(a,b):
    H=max(a.shape[0],b.shape[0]); W=max(a.shape[1],b.shape[1])
    A=np.zeros((H,W),np.float32); B=np.zeros((H,W),np.float32)
    A[:a.shape[0],:a.shape[1]]=a; B[:b.shape[0],:b.shape[1]]=b
    A-=A.mean(); B-=B.mean()
    return float((A*B).sum()/(np.sqrt((A*A).sum()*(B*B).sum())+1e-9))
for fn,guess in [('wenzi_ECYzPT.png','马'),('wenzi_nbFts0.png','道')]:
    t=target(fn); print('TARGET',fn,t.shape)
    for ch in [guess,'上','了','的','是','一']:
        c=render(ch,16)
        print(ch,c.shape if c is not None else None, round(sim(t,c),4) if c is not None else None)
