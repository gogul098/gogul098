"""Tiny pixel-art canvas: palette, 5x7 font and drawing helpers."""
import numpy as np
from PIL import Image, ImageDraw

C = {"ink": [20, 18, 31], "night": [27, 26, 53], "dusk": [43, 39, 86], "indigo": [61, 58, 124], "blue": [63, 99, 184], "sky": [91, 155, 224], "ice": [169, 220, 242], "white": [244, 241, 228], "cream": [232, 213, 169], "sand": [201, 162, 106], "tan": [165, 116, 74], "brown": [113, 71, 47], "dark": [70, 41, 42], "red": [200, 57, 63], "crim": [140, 36, 55], "rose": [238, 122, 120], "pink": [244, 169, 168], "orange": [232, 128, 58], "gold": [244, 182, 63], "lemon": [251, 226, 122], "green": [79, 154, 74], "leaf": [140, 198, 83], "teal": [47, 125, 122], "mint": [111, 208, 174], "grey": [125, 127, 151], "steel": [179, 183, 201], "slate": [77, 79, 107], "coal": [44, 44, 66], "plum": [106, 59, 116], "lilac": [168, 124, 192], "brick": [164, 80, 63], "brickd": [127, 58, 54], "brickl": [192, 106, 82], "hair": [23, 19, 31], "hairl": [79, 61, 76], "beard": [43, 31, 38], "skin": [185, 122, 80], "skind": [143, 88, 57], "skinl": [213, 154, 108], "shirt": [200, 57, 63], "shirtd": [140, 36, 55], "pant": [47, 58, 99], "shoe": [20, 18, 31], "eye": [20, 18, 31]}
C = {k: tuple(v) for k, v in C.items()}
F57 = {",": [0, 0, 96, 32, 0], " ": [0, 0, 0, 0, 0], "-": [8, 8, 8, 8, 8], ".": [0, 96, 96, 0, 0], "?": [2, 1, 81, 9, 6], ":": [0, 54, 54, 0, 0], "%": [35, 19, 8, 100, 98], "#": [20, 127, 20, 127, 20], "0": [62, 81, 73, 69, 62], "1": [0, 66, 127, 64, 0], "2": [66, 97, 81, 73, 70], "3": [33, 65, 69, 75, 49], "4": [24, 20, 18, 127, 16], "5": [39, 69, 69, 69, 57], "6": [60, 74, 73, 73, 48], "7": [1, 113, 9, 5, 3], "8": [54, 73, 73, 73, 54], "9": [6, 73, 73, 41, 30], "A": [126, 17, 17, 17, 126], "B": [127, 73, 73, 73, 54], "C": [62, 65, 65, 65, 34], "D": [127, 65, 65, 34, 28], "E": [127, 73, 73, 73, 65], "F": [127, 9, 9, 9, 1], "G": [62, 65, 73, 73, 122], "H": [127, 8, 8, 8, 127], "I": [0, 65, 127, 65, 0], "J": [32, 64, 65, 63, 1], "K": [127, 8, 20, 34, 65], "L": [127, 64, 64, 64, 64], "M": [127, 2, 12, 2, 127], "N": [127, 4, 8, 16, 127], "O": [62, 65, 65, 65, 62], "P": [127, 9, 9, 9, 6], "Q": [62, 65, 81, 33, 94], "R": [127, 9, 25, 41, 70], "S": [70, 73, 73, 73, 49], "T": [1, 1, 127, 1, 1], "U": [63, 64, 64, 64, 63], "V": [31, 32, 64, 32, 31], "W": [63, 64, 56, 64, 63], "X": [99, 20, 8, 20, 99], "Y": [7, 8, 112, 8, 7], "Z": [97, 81, 73, 69, 67], "&": [54, 73, 85, 34, 80], "'": [0, 5, 3, 0, 0], "!": [0, 0, 95, 0, 0], "/": [32, 16, 8, 4, 2], "+": [8, 8, 62, 8, 8], ">": [0, 65, 34, 20, 8], "*": [20, 8, 62, 8, 20], "\"": [0, 7, 0, 7, 0]}
B4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + .5) / 16


class I:
    def __init__(s,w,h,bg='ink'):s.w,s.h=w,h;s.oy=0;s.a=np.zeros((h,w,3),np.uint8);s.a[:]=C[bg] if isinstance(bg,str) else bg
    def copy(s):q=I(s.w,s.h);q.a=s.a.copy();return q
    def c(s,c):return C[c] if isinstance(c,str) else c
    def r(s,x,y,w,h,c):
        x,y,w,h=map(int,(x,y+s.oy,w,h));x0,y0,x1,y1=max(0,x),max(0,y),min(s.w,x+w),min(s.h,y+h)
        if x1>x0 and y1>y0:s.a[y0:y1,x0:x1]=s.c(c)
    def p(s,x,y,c):
        x,y=int(x),int(y+s.oy)
        if 0<=x<s.w and 0<=y<s.h:s.a[y,x]=s.c(c)
    def box(s,x,y,w,h,c,o='ink',hi=None,lo=None):
        s.r(x,y,w,h,o);s.r(x+1,y+1,w-2,h-2,c)
        if hi:s.r(x+1,y+1,w-2,1,hi);s.r(x+1,y+1,1,h-2,hi)
        if lo:s.r(x+1,y+h-2,w-2,1,lo);s.r(x+w-2,y+1,1,h-2,lo)
    def l(s,x0,y0,x1,y1,c):
        x0,y0,x1,y1=map(int,(x0,y0,x1,y1));dx,dy=abs(x1-x0),-abs(y1-y0);sx=1 if x0<x1 else -1;sy=1 if y0<y1 else -1;e=dx+dy
        while 1:
            s.p(x0,y0,c)
            if x0==x1 and y0==y1:break
            q=2*e
            if q>=dy:e+=dy;x0+=sx
            if q<=dx:e+=dx;y0+=sy
    def poly(s,pts,c):
        im=Image.new('1',(s.w,s.h));ImageDraw.Draw(im).polygon([(int(a),int(b)+s.oy) for a,b in pts],fill=1);s.a[np.array(im)]=s.c(c)
    def t(s,t,x,y,c='white',k=1,sh=None,anchor='l',sp=1):
        W=len(t)*(5+sp)*k-sp*k;x=int(x-(W//2 if anchor=='m' else W if anchor=='r' else 0))
        for d,cc in((k,sh),(0,c)):
            if cc is None:continue
            for i,ch in enumerate(t.upper()):
                for a,v in enumerate(F57.get(ch,[0]*5)):
                    for b in range(7):
                        if v>>b&1:s.r(x+(i*(5+sp)+a)*k+d,y+b*k+d,k,k,cc)
        return x,W


def dsky(w,h,cs):
    g=I(w,h);yy,xx=np.mgrid[0:h,0:w];t=yy/h*(len(cs)-1);i=np.clip(np.floor(t).astype(int),0,len(cs)-2);f=t-i;q=i+(f>B4[yy%4,xx%4]);P=np.array([C[c] for c in cs],np.uint8);g.a[:]=P[q];return g


def crop(frames, x0, y0, x1, y1):
    o = []
    for f in frames:
        q = I(x1 - x0, y1 - y0)
        q.a = f.a[y0:y1, x0:x1].copy()
        o.append(q)
    return o


def save(path, frames, ms, k=5):
    """Write an animated webp and a still of the first frame, scaled up k times."""
    o = [Image.fromarray(np.kron(f.a, np.ones((k, k, 1), np.uint8))) for f in frames]
    o[0].save(f'{path}-still.webp', lossless=True, method=4)
    o[0].save(f'{path}.webp', save_all=True, append_images=o[1:], duration=ms, loop=0, lossless=True, method=3)
