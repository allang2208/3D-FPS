"""Plot the measured survey. Run with the same argument as forest_sites.py."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from scipy import ndimage as nd
from forest_sites import grid,road,water,tree,lo,sites,table,summary,picks,dest,footprint
W,H=1560,1248
left,top,N=64,133,1040
unit=N/1024
def xy(x,y):
    return (left+(y-lo[1])*unit,top+N-(x-lo[0])*unit)
def box(x,y,r):
    a,b=xy(x,y)
    return (a-r*unit,b-r*unit,a+r*unit,b+r*unit)
page=Image.new('RGB',(W,H),'#f7f4eb')
ink='#203833';sub='#597069'
font_path='C:/Windows/Fonts/msyh'
def font(size,b=False):
    return ImageFont.truetype(font_path+('bd' if b else '')+'.ttc',size)
def label(x,y,t,size,color=ink,b=False,anchor='lm',stroke=0):
    draw.text((x,y),t,font=font(size,b),fill=color,anchor=anchor,stroke_width=stroke,stroke_fill='#17352e')
def rule(x0,y,x1):
    draw.line((x0,y,x1,y),fill='#c9d0c4',width=1)
# In-game orientation has positive X up, positive Y right.
z=nd.gaussian_filter(grid['z'].astype(float)/100.,1.8)
dy,dx=np.gradient(z)
shade=np.clip((dx-dy)*.54,-.38,.38)+np.clip((z-np.median(z))*.002,-.1,.14)
canopy=np.zeros_like(z)
for x,y in np.floor(tree-lo).astype(int):
    if 0<=x<1024 and 0<=y<1024:canopy[y,x]=1
cover=np.clip(nd.gaussian_filter(canopy,11)*195,0,1)
rgb=(np.array([78,99,80])-cover[...,None]*[42,23,18])*(1+shade[...,None])
rgb[road]=[232,197,137]
rgb[water]=[72,158,182]
raw=Image.fromarray(np.clip(rgb,0,255).astype('uint8').transpose((1,0,2))[::-1])
page.paste(raw.resize((N,N),Image.Resampling.LANCZOS),(left,top))
draw=ImageDraw.Draw(page,'RGBA')
label(64,51,'丘陵灰熊   /   固定领地与避让范围',35,b=True)
label(66,94,'林道村庄 · 1,024 米 × 1,024 米林区      |      坐标单位为米，X 向上，Y 向右',19,sub)
label(W-60,61,'野外生态     R11',22,sub,True,'rm')
for i in range(5):
    p=left+i*N/4
    q=top+N-i*N/4
    draw.line((p,top,p,top+N),fill=(245,247,225,95),width=1)
    draw.line((left,q,left+N,q),fill=(245,247,225,95),width=1)
    label(p,top+N+23,str(int(lo[1]+i*256)),16,sub,False,'mm')
    label(left-10,q,str(int(lo[0]+i*256)),16,sub,False,'rm')
for i,q in enumerate(picks):
    x=left+(i//4)*N/4+10
    y=top+(3-i%4)*N/4+9
    if i==6:y+=N/4-43
    draw.rounded_rectangle((x,y,x+36,y+26),radius=4,fill=(14,32,27,158))
    label(x+18,y+12,f'{i+1:02}',15,'#f5f4d7',True,'mm')
for x,y in tree:
    a,b=xy(x,y)
    draw.ellipse((a-1.1,b-1.1,a+1.1,b+1.1),fill=(173,203,140,115))
for name,(x,y,r) in sites.items():
    if r>0:
        draw.ellipse(box(x,y,r+35.5),fill=(190,80,55,39),outline=(251,168,126,178),width=1)
        draw.ellipse(box(x,y,r),fill=(185,84,51,135),outline='#ffae81',width=2)
    if name=='Village':
        a,b=xy(x+55,y-70)
        c,d=xy(x-55,y+70)
        draw.rounded_rectangle((a-40*unit,b-40*unit,c+40*unit,d+40*unit),radius=41,fill=(190,80,55,39),outline=(251,168,126,178))
        draw.rectangle((a,b,c,d),fill=(166,74,46,127),outline='#ffae81',width=2)
for row in reversed(table):
    x,y=row['x_m'],row['y_m']
    main=row['option']==1
    draw.ellipse(box(x,y,footprint),fill=(240,249,169,39 if main else 16),
                outline=(234,255,156,246 if main else 139),width=2 if main else 1)
for row in reversed(table):
    x,y=row['x_m'],row['y_m']
    if row['option']==1:
        draw.ellipse(box(x,y,7),fill='#faff92',outline='#1d3328',width=2)
    else:
        draw.ellipse(box(x,y,4),fill='#fbfff8',outline='#243a2f',width=1)
for name,cn in dict(Village='村庄',LumberMill='伐木场',HunterLodge='猎人小屋',IronMine='铁矿场',SteamWorkshop='蒸汽工坊',WitchHut='女巫小屋',Quarry='采石场',Observatory='观测站',SulfurMine='硫磺矿',FishingCabin='钓鱼小屋').items():
    x,y,_=sites[name]
    label(*xy(x,y),cn,16,'#ffedcd',True,'mm',2)
label(*xy(-450,512),'翠影湖',17,'#d7f8fc',True,'mm',2)
a=left+30;b=top+N-28
draw.line((a,b,a+unit*100,b),fill='#eff7db',width=3)
for x in (a,a+unit*100):draw.line((x,b-4,x,b+4),fill='#eff7db',width=3)
label(a+50,b-17,'100 m',14,'#eff7db',True,'mm',1)
L=1142
label(L,157,'领地分布',25,b=True)
rule(L,189,W-56)
label(L,238,str(summary['occupied']),43,b=True)
label(L+76,241,'片林区可驻留灰熊',19)
label(L,304,str(len(table)),43,b=True)
label(L+76,307,'个主选和备用位置',19)
label(L,360,'每区至多一只，备用点不叠加。',18,sub)
label(L,393,'空白区不强行补刷。',18,sub)
rule(L,434,W-56)
label(L,475,'最近净距',25,b=True)
label(L,519,'已扣除 24 米游荡半径',18,sub)
label(L,549,'和 3.6 米身体前伸余量。',18,sub)
for k,(name,key) in enumerate([('道路边缘','road_m'),('营地保护范围外缘','camp_edge_m'),('村庄地基外缘','village_edge_m'),('水域边缘','water_m')]):
    y=607+k*49
    label(L,y,name if k!=1 else '营地占地外缘',19)
    d=summary['clearance'][key]['outside_patrol_body']
    label(W-57,y,('%.1f 米'%d),21,ink,True,'rm')
rule(L,797,W-56)
label(L,842,'图例',25,b=True)
for i,(color,legend) in enumerate([('#edfa76','主选出生点'),('#ffffff','备用出生点'),('#bedd7a','游荡与体型范围'),('#dea35b','路面与通行路线'),('#da7954','据点及避让缓冲区'),('#4a9db3','河流、湖泊与林间水洼')]):
    y=894+i*47
    draw.ellipse((L,y-8,L+16,y+8),fill=color,outline=ink,width=1)
    label(L+32,y,legend,18)
label(W-56,1200,'仅含自然刷新与非战斗游荡',16,sub,False,'rm')
page.save(dest/'grizzly-territories.png')
page.resize((1092,874), Image.Resampling.LANCZOS).save(dest/'overview.png')
