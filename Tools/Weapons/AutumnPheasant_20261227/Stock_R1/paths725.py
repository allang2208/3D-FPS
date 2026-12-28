from pathlib import Path
import os,sys,json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
ART=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/HERE.parent.name
WORK=ROOT/'Work'/HERE.parent.name/HERE.name
OUT=WORK/'Source'
for p in [OUT,OUT/'Meshes',OUT/'FramedFirearms']:p.mkdir(parents=True,exist_ok=True)
def read(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def write(f,obj):f.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
sys.dont_write_bytecode=True
OPTS=['725_xuanyu','skeleton','core_stock','qr_performance','tactical_telescopic','legendary_adjustable_tactical_stock','725_stockless']
MESHES=['SM_725_Stock_Xuanyu','SM_725_Stock_Frame','SM_725_Stock_Core','SM_725_Stock_QR','SM_725_Stock_VKT','SM_725_Stock_V5','SM_725_GripOnly']
HOSTS=['SK_725_Carrier','SK_725_Carrier_Short']
PKG='/Game/Weapons/OverUnder725'
FOLDER=PKG+'/Stocks'
