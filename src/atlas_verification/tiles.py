import numpy as np, pandas as pd, json
from PIL import Image, ImageDraw, ImageFont
exec(open('pixel_verify.py').read().split("L=np.asarray")[0])
A=pd.read_csv('../../EWC26_Stage3_Atlas_512_v3_ORIGINAL.csv').set_index('Region')
flag=set(json.load(open('flags.json')))
LA={"Capital":"CAP","Industrial area":"IND","Bridge":"BRG","City":"CITY","Reservoir":"RES","Airport":"AIR","Rural area":"RUR","Forest":"FOR","Mountain":"MTN","River":"RIV"}
TA={"Very Low":"VL","Low":"L","Medium":"M","High":"H","Very High":"VH"}
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',15)
f2=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',13)
imL=Image.open('p15-002.png').convert('RGBA'); imT=Image.open('p18-002.png').convert('RGBA')
bg=Image.new('RGBA',imL.size,(255,255,255,255)); imL=Image.alpha_composite(bg,imL).convert('RGB'); imT=Image.alpha_composite(bg,imT).convert('RGB')
K=2.0
for tr in range(4):
  for tc in range(4):
    c0,r0=tc*8,tr*4+1
    x0,_,y0,_=box(c0,r0); _,x1,_,y1=box(c0+7,r0+3)
    pad=12; crop=(int(x0-pad),int(y0-pad),int(x1+pad),int(y1+pad))
    panels=[]
    for which,im in (('LAND p15',imL),('THREAT p18',imT)):
      p=im.crop(crop).resize((int((crop[2]-crop[0])*K),int((crop[3]-crop[1])*K)),Image.LANCZOS)
      d=ImageDraw.Draw(p)
      for ci in range(c0,c0+8):
        for rj in range(r0,r0+4):
          bx=box(ci,rj); X0=(bx[0]-crop[0])*K; X1=(bx[1]-crop[0])*K; Y0=(bx[2]-crop[1])*K; Y1=(bx[3]-crop[1])*K
          reg=f'{COLS[ci]}{rj}'; a=A.loc[reg]
          d.rectangle([X0,Y0,X1,Y1],outline=(255,0,255) if reg in flag else (255,255,0),width=3 if reg in flag else 1)
          inc=a['FINAL Country inclusion'][0]
          if which.startswith('LAND'):
            lt=LA.get(a['FINAL Land type'],'—') if isinstance(a['FINAL Land type'],str) else '—'
            ct='c' if a['FINAL Mountain contours']=='Yes' else ''
            txt=f"{reg} {inc}\n{lt} {ct}"
          else:
            tz=TA.get(a['FINAL Threat zone'],'—') if isinstance(a['FINAL Threat zone'],str) else '—'
            imp='*' if a['Threat classification status']=='Imputed assumption' else ''
            txt=f"{reg} {inc}\n{tz}{imp}"
          tb=d.multiline_textbbox((X0+3,Y0+2),txt,font=f2)
          d.rectangle(tb,fill=(255,255,255))
          d.multiline_text((X0+3,Y0+2),txt,fill=(0,0,0),font=f2)
      hdr=Image.new('RGB',(p.width,22),'white'); ImageDraw.Draw(hdr).text((4,2),f'{which}  cols {COLS[c0]}-{COLS[c0+7]} rows {r0}-{r0+3}   (magenta = pixel/atlas disagreement)',fill='black',font=f)
      panels+= [hdr,p]
    W2=max(q.width for q in panels); H2=sum(q.height for q in panels)
    out=Image.new('RGB',(W2,H2),'white'); y=0
    for q in panels: out.paste(q,(0,y)); y+=q.height
    out.save(f'tile_r{tr}_c{tc}.png')
print('ok')
