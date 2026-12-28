from pathlib import Path
import os,sys,json
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/'Work'/HERE.parent.name/HERE.name
OUT=WORK/'Source'
OUT.mkdir(parents=True,exist_ok=True)
ART=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/HERE.parent.name
DATA=ROOT/'Content'/'ColdSteelData'
ICONS=DATA/'AttachmentIcons20260913'
FRAMES=ICONS/'FramedFirearms'
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf8')
