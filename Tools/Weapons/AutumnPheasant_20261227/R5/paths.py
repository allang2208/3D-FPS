from pathlib import Path
import sys,os,json
HERE=Path(__file__).resolve().parent
PROJ=HERE.parents[3]
BASE=PROJ/'Work'/HERE.parent.name
WORK=BASE/'R5'
MASTER=WORK/'Master'
MOV=WORK/'Review'
STUDY=WORK/'Study'
FINAL=WORK/'Motion'
ART=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons")/HERE.parent.name
STATIC=ART/'R4'
MOTION=ART/'Motion_R2'
BODY=PROJ/'SourceAssets/BareSkinV10_20261226'
SRC=MASTER
LIB=HERE.parent/'Motion_R1'
for p in (MASTER,FINAL,MOV,STUDY,MASTER/'Textures/Bluing'):p.mkdir(exist_ok=True,parents=True)
sys.path.append(str(LIB))
sys.dont_write_bytecode=True
