from pathlib import Path
import os,sys,json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
ARCHIVE=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/HERE.parent.name
BASE=ARCHIVE/'Fittings_R1'/'AP725_Fittings.blend'
WORK=ROOT/'Work'/HERE.parent.name/HERE.name
OUT=WORK/'Source'
REV=WORK/'Review'
GEO=WORK/'Draft'
for path in (OUT,REV,GEO):path.mkdir(parents=True,exist_ok=True)
sys.dont_write_bytecode=True
