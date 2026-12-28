from pathlib import Path
import sys,json,os
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.dont_write_bytecode=True
PROD=Path('F:/FPSGAMEData/ArtProduction')
ART=Path(os.environ.get('FPS_ART_WEAPONS',PROD/'SourceAssets/Weapons'))
HOME=ART/HERE.parent.name
OLD=HOME/'Modern_R1'/'725_X.blend'
WORK=ROOT/'Work'/HERE.parent.name/HERE.name
OUT=WORK/'Source'
REV=WORK/'Review'
for d in (OUT,REV):d.mkdir(parents=True,exist_ok=True)
SRC=ROOT/'SourceAssets'
SK=PROD/'SkeletonFamily_20261218/R1'
VKT=ART/'TelescopicStockUpgrade_20261221/Model_R2'
V5=SRC/'LegendaryStock20261006'
S90=SRC/'Super90CommonStocks20261013'
CORE=SRC/'CoreStock20260914'
QR=SRC/'MeshyPerformanceStock20260913'
OPTIONS=['xuanyu','skeleton','core_stock','qr_performance','tactical_telescopic','legendary_adjustable_tactical_stock']
TITLES=['玄羽竞赛后托','战术骨架枪托','镂空轻型枪托','高性能后托','战术伸缩枪托','可调式战术后托']
SOURCES=[OLD,SK/'SK_Frame_R3.blend',S90/'core_stock_Editable.blend',S90/'qr_performance_Editable.blend',VKT/'VKT68S_GameUV_R2.blend',V5/'Model/TacticalStock_Editable.blend']
SCALE=1/json.loads((HOME/'Fittings_R1'/'Fittings.json').read_text(encoding='utf8'))['art_scale']
