import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
exec(open('pixel_verify.py').read().split("L=np.asarray")[0])
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',18)
imL=Image.open('p15-002.png').convert('RGB'); imT=Image.open('p18-002.png').convert('RGB')
def parse(r):
    i=0
    while r[i].isalpha(): i+=1
    return COLS.index(r[:i]),int(r[i:])
def zoom(reg,K=4,pad=16):
    ci,rj=parse(reg); x0,x1,y0,y1=box(ci,rj)
    crop=(int(x0-pad),int(y0-pad),int(x1+pad),int(y1+pad)); out=[]
    for im in (imL,imT):
        p=im.crop(crop).resize(((crop[2]-crop[0])*K,(crop[3]-crop[1])*K),Image.NEAREST); d=ImageDraw.Draw(p)
        d.rectangle([(x0-crop[0])*K,(y0-crop[1])*K,(x1-crop[0])*K,(y1-crop[1])*K],outline=(255,0,255),width=2)
        # 3-px margin box
        d.rectangle([(x0+3-crop[0])*K,(y0+3-crop[1])*K,(x1-3-crop[0])*K,(y1-3-crop[1])*K],outline=(0,255,255),width=1)
        d.text((4,4),reg,fill=(255,0,255),font=f); out.append(p)
    w=out[0].width; c=Image.new('RGB',(w*2+6,out[0].height),'white'); c.paste(out[0],(0,0)); c.paste(out[1],(w+6,0)); return c
cells=sys.argv[2].split(','); name=sys.argv[1]
ims=[zoom(c) for c in cells]; per=2
rows=[ims[i:i+per] for i in range(0,len(ims),per)]
W2=max(sum(i.width for i in r)+10*(len(r)-1) for r in rows); H2=sum(max(i.height for i in r) for r in rows)+10*(len(rows)-1)
S=Image.new('RGB',(W2,H2),(255,255,255)); y=0
for r in rows:
    x=0
    for i in r: S.paste(i,(x,y)); x+=i.width+10
    y+=max(i.height for i in r)+10
S.save(name); print(S.size)
