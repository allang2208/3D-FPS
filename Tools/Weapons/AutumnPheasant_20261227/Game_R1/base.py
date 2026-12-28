from pathlib import Path
import sys,os,json
HERE=Path(__file__).resolve().parent
PROJ=HERE.parents[3]
WORK=PROJ/'Work'/HERE.parent.name/HERE.name
SOURCE=WORK/'Source'
TRACKS=WORK/'Tracks'
OLD=WORK.parent/'R6'
ART=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
R6=ART/HERE.parent.name/'R6'
MOTION=ART/HERE.parent.name/'Motion_R4'
BODY=PROJ/'SourceAssets/BareSkinV10_20261226'
PROBE=ART/'Super90_MW22_20261222/MannyRig/ue_super90_manny_probe.json'
ROOT='/Game/Weapons/OverUnder725'
SK='SK_725_Manny'
for p in [SOURCE,TRACKS,SOURCE/'Audio']:p.mkdir(parents=True,exist_ok=True)
sys.dont_write_bytecode=True
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf8')
