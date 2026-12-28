import os,sys,json
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]
ART=Path(os.getenv('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
AP=ART/HERE.parent.name
WORK=PROJECT/'Work'/HERE.parent.name/HERE.name
OUT=WORK/'Source'
OUT.mkdir(parents=True,exist_ok=True)
ROOT='/Game/Weapons/OverUnder725'
PKG=ROOT+'/Foregrips'
FAMILIES=['vertical','canted','prism','angled']
def write(path,data):path.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
