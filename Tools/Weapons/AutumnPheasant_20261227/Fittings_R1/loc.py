import sys,os,json,math
from pathlib import Path
HERE=Path(__file__).resolve().parent
PROJ=HERE.parents[3]
ART=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
HOME=ART/HERE.parent.name
MOTION=HOME/'Motion_R4'/'AutumnPheasant_Motion.blend'
BASE=HOME/'R6'/'AutumnPheasant.blend'
WORK=PROJ/'Work'/HERE.parent.name/HERE.name
OUT=WORK/'Source'
REV=WORK/'Review'
for d in [OUT,REV]:d.mkdir(exist_ok=True,parents=True)
SOURCES={
'KV':str(PROJ/'SourceAssets/SVCHScopeUniversal20261019/Exports/SM_KVScope_Common.blend'),
'RD01':'PanoramicRedDot_20261220/Model_R2/RD01_Master.blend',
'HX10':'Holographic_20261223/Model_R2/HX10_Master.blend',
'PX20':'PrismScope2X_20261223/Model_R2/PX20_Master.blend',
'EOTH':'EOTech552_20261223/Model_R1/Blends/EOTH_LongGuns_LOD0_Master.blend',
'VX16':'LPVO1to6X_20261223/Model_R1/VX16_Model_R1_Master.blend',
'TX800':'ThermalScope_20261223/Model_R3/TX800R_Model_R3_Master.blend',
'RL01':'RedLaser_20261219/Model_R5/RL01_Master.blend',
'RL02':'RedLaser_20261219/Model_R2/RL01_Master.blend',
'BL01':'BlessedLaser_20261219/Model_R2/BL01_Master.blend',
'FL01':'Flashlight_20261220/Model_R2/FL01_Master.blend'}
def source(k):return MOTION if k=='motion' else BASE if k=='base' else ART/SOURCES[k]
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False),encoding='utf8')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def args():return sys.argv[sys.argv.index('--')+1:]
