"""4096x4096 atlas packing. Pixel origins top left; rect owns its padding."""
from pathlib import Path
import os
OUT=Path(os.environ['DN_WORK'])
R1=Path(os.environ['DN_SOURCE'])
FAB=Path(os.environ['DN_FAB']).parents[2]/'Monsters/ObeliskCourtLords/ShadowWidow/RigRobe_V3_20261220/Fab'
A=OUT/'Author';P=OUT/'Maps';E=OUT/'Export'
RES=4096
# key, texture group, [x,y,w,h], shader archetype, approximate lengths in m, edge reserve px
table=[
 ('Gown','01_Fall',(0,0,4096,2440),0,(2.02,1.27),12),
 ('Surcoat','01_Fall',(0,2440,4096,1656),1,(1.72,.895),12),
 ('Bodice','02_Habit',(0,0,2816,1504),2,(.922,.395),12),
 ('CuffL','02_Habit',(2816,0,1280,752),4,(.318,.199),12),
 ('CuffR','02_Habit',(2816,752,1280,752),4,(.318,.199),12),
 ('SleeveL','02_Habit',(0,1504,2048,2592),3,(.621,.761),12),
 ('SleeveR','02_Habit',(2048,1504,2048,2592),3,(.621,.761),12),
 ('Veil','03_Mantle',(0,0,2520,2776),5,(.865,.942),12),
 ('Neck','03_Mantle',(2520,0,1576,512),6,(.374,.12),12),
 ('Brow','03_Mantle',(2520,512,1576,416),7,(.492,.084),12),
 ('Sash','03_Mantle',(2520,928,1576,320),8,(.79,.089),12),
 ('Yoke','03_Mantle',(2520,1248,1576,640),9,(1.01,.248),12),
 ('Cap','03_Mantle',(2520,1888,1576,888),7,(.499,.231),12),
 ('Cape','03_Mantle',(0,2776,2416,1320),10,(1.06,.536),12),
 ('Gilt','03_Mantle',(2416,2776,840,576),11,(.112,.084),10),
 ('Jet','03_Mantle',(3256,2776,420,576),12,(.037,.041),10),
 ('Filigree','03_Mantle',(3676,2776,420,576),13,(.043,.060),10),
 ('Braid','03_Mantle',(2416,3352,1008,248),14,(.306,.027),10),
 ('Bark','03_Mantle',(2416,3600,1008,248),15,(.250,.034),10),
 ('Hemp','03_Mantle',(2416,3848,1008,248),16,(.242,.030),10),
 ('Iris','03_Mantle',(3424,3352,336,744),17,(.025,.054),10),
 ('Stem','03_Mantle',(3760,3352,336,744),18,(.026,.061),10)]
groups=list(dict.fromkeys(x[1] for x in table))
tiles={x[0]:x[1:] for x in table}
def clip(name):
    group,(x,y,w,h),typ,metric,p=tiles[name]
    return ((x+p+.5)/RES,1-(y+p+.5)/RES,(w-2*p-1)/RES,(h-2*p-1)/RES)
