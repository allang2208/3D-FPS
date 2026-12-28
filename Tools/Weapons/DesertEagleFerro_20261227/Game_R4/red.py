from pathlib import Path
import os,sys,json,math
import numpy as np
here=Path(__file__).parent.resolve()
sys.path.insert(0,str(here.parent/'R5'))
root=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))
a=root/'ArtProduction/SourceAssets/Weapons'
s=a/here.parent.name
out=s/here.name
rev=root/'ArtReviews/Weapons'/here.parent.name/here.name
tex=out/'Textures'
info=out/'Work'
export=out/'FBX'
for f in [out,rev,tex,info,export]:f.mkdir(exist_ok=True,parents=True)
pyre=a/'DesertEagleSovereignPyre_20261227'
stock=a/'DesertEagleArt20261216'
base=s/'Game_R6/F'
r1=s/'Game_R1'
r6=s/'Model_R6/Work/Final'
c=math.cos(math.radians(17.5));d=math.sin(math.radians(17.5))
def back(q,z):return 50.586+(q-d*(z+53.5))/c
def forward(y,z):return (y-50.586)*c+d*(z+53.5)
