from pathlib import Path
import os,sys,json
HERE=Path(__file__).resolve().parent
PROJ=HERE.parents[3]
WORK=PROJ/'Work'/HERE.parent.name/HERE.name
OLD=WORK.parent/'Motion_R1'
LIB=HERE.parent/'Motion_R1'
FINAL=WORK/'Master'
MOV=WORK/'Review'
STUDY=WORK/'Study'
for p in (FINAL,MOV,STUDY,WORK/'Takes'):p.mkdir(exist_ok=True,parents=True)
ART=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')
SRC=ART/HERE.parent.name/'R4'
BODY=PROJ/'SourceAssets/BareSkinV10_20261226'
NATIVE=OLD/'Native'
sys.dont_write_bytecode=True
sys.path.append(str(LIB))
