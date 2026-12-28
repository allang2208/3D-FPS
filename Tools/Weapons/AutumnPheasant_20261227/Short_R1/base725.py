import sys, os, json
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PROJ=HERE.parents[3]
WORK=PROJ/'Work'/HERE.parent.name/HERE.name
SOURCE=WORK/'Source'
SOURCE.mkdir(parents=True,exist_ok=True)
ART=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/HERE.parent.name
def read(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def write(f,d):f.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
SK='SK_725_Manny_Short'
ROOT='/Game/Weapons/OverUnder725'
