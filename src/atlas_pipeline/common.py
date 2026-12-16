import numpy as np, json
from PIL import Image
from scipy import ndimage as ndi
from paths import *

COLS=["A","B","C","D","E","F","G","H","I","J","K","L","M","N","O","P","Q","R","S","T","U","V","W","X","Y","Z","AA","AB","AC","AD","AE","AF"]
GRID={"p15":dict(x0=92.988,px=61.772,y0=69.0,py=59.8),"p18":dict(x0=92.988,px=61.772,y0=69.0,py=59.8)}  # p18 raster is co-registered with p15 within 0.25px (phase correlation of country masks)
LAND={"Capital":(195,164,66),"Industrial area":(84,80,75),"Bridge":(216,153,77),"City":(215,206,179),"Reservoir":(31,79,154),"Airport":(182,188,202),"Rural area":(139,139,139),"Forest":(117,137,103),"Mountain":(165,176,196),"River":(74,134,208)}
THREAT={"Very Low":(221,228,215),"Low":(233,218,160),"Medium":(230,174,109),"High":(215,115,71),"Very High":(175,48,41)}
VAL={"Capital":3300,"Industrial area":2300,"Bridge":2100,"City":1600,"Reservoir":1600,"Airport":1200,"Rural area":200,"Forest":100,"Mountain":50,"River":0}
PROB={"Very Low":10,"Low":15,"Medium":25,"High":40,"Very High":80}
def load(page):
    rgb=np.asarray(Image.open(RAW+f"{page}-002.png").convert("RGB")).astype(np.int16)
    al=np.asarray(Image.open(RAW+f"{page}-003.png").convert("L"))
    return rgb,al
def cell_id(ci,rj): return f"{COLS[ci]}{rj}"
def centre(page,ci,rj):
    g=GRID[page]; return g["x0"]+ci*g["px"], g["y0"]+(rj-1)*g["py"]
def cell_box(page,ci,rj):
    g=GRID[page]; cx,cy=centre(page,ci,rj); return cx-g["px"]/2,cx+g["px"]/2,cy-g["py"]/2,cy+g["py"]/2
def parse(r):
    i=0
    while r[i].isalpha(): i+=1
    return COLS.index(r[:i]),int(r[i:])

# Raster-native palette: the embedded map raster renders Capital as (201,162,39), not the legend-page value (195,164,66) (measured from 10 Capital cells, sd<=1.2).
LAND_RASTER=dict(LAND); LAND_RASTER['Capital']=(201,162,39)
