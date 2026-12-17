import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
exec(open('pixel_verify.py').read().split("L=np.asarray")[0])
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',14)
im=Image.open(sys.argv[2]).convert('RGB')
c0,c1,r0,r1=[int(v) if v.isdigit() else COLS.index(v) for v in sys.argv[3].split(',')]
K=float(sys.argv[4]) if len(sys.argv)>4 else 3
x0,_,y0,_=box(c0,r0); _,x1,_,y1=box(c1,r1); crop=(int(x0-8),int(y0-8),int(x1+8),int(y1+8))
p=im.crop(crop).resize((int((crop[2]-crop[0])*K),int((crop[3]-crop[1])*K)),Image.LANCZOS); d=ImageDraw.Draw(p)
for ci in range(c0,c1+1):
  for rj in range(r0,r1+1):
    b=box(ci,rj); d.text(((b[0]-crop[0])*K+4,(b[2]-crop[1])*K+3),f'{COLS[ci]}{rj}',fill=(255,0,255),font=f)
p.save(sys.argv[1]); print(p.size)
