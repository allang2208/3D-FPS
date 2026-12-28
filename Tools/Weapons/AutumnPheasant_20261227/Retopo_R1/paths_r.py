from pathlib import Path
import os,sys,json
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
A=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/HERE.parent.name
W=ROOT/'Work'/HERE.parent.name/HERE.name
OUT=W/'Source'
REV=W/'Review'
for p in (W,OUT,REV,OUT/'Meshes',OUT/'Maps'):p.mkdir(exist_ok=True,parents=True)
def read(f):return json.loads(f.read_text('utf-8-sig'))
def write(f,m):f.write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf8')
stock=A/'Stock_R1'/'Source'
fit=A/'Game_R2'
keys={'Xuanyu':stock/'Meshes/SM_725_Stock_Xuanyu.fbx','QR':stock/'Meshes/SM_725_Stock_QR.fbx','BL01':fit/'Refined/SM_725_BL01.fbx'}
