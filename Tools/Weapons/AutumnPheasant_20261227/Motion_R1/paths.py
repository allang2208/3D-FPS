from pathlib import Path
import os,sys,json
HERE=Path(__file__).resolve().parent
PROJ=HERE.parents[3]
WORK=PROJ/'Work'/HERE.parent.name/HERE.name
FINAL=WORK/'Master'
MOV=WORK/'Review'
STUDY=WORK/'Study'
for p in (FINAL,MOV,STUDY):p.mkdir(exist_ok=True,parents=True)
ART=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')
SRC=ART/HERE.parent.name/'R4'
BODY=PROJ/'SourceAssets/BareSkinV10_20261226'
NATIVE=WORK/'Native'
NATIVE.mkdir(exist_ok=True)
sys.dont_write_bytecode=True
