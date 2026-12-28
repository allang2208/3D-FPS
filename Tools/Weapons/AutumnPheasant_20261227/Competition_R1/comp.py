import json,sys,os,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
ART=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
AP=ART/HERE.parent.name
W=ROOT/'Work'/HERE.parent.name/HERE.name
OUT=W/'Source'
FG=AP/'Foregrips_R1/Source'
R=AP/'Retopo_R1'
ORIG=W/'Input'
DATA=ROOT/'Content/ColdSteelData'
icons=DATA/'AttachmentIcons20260913'
icon='ue_725_stock_725_xuanyu'
for p in (W,OUT,ORIG,OUT/'Meshes',OUT/'Raw',OUT/'FramedFirearms'):p.mkdir(exist_ok=True,parents=True)
def read(f):return json.loads(f.read_text('utf-8-sig'))
def write(f,m):f.write_text(json.dumps(m,indent=2,ensure_ascii=False),encoding='utf8')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def package(p):return ROOT/'Content'/(p[6:]+'.uasset')
host='/Game/Weapons/OverUnder725/'
catalog={
    'M4':'QRPerformanceStock/Meshy20260913/M4/SM_PerformanceStock',
    'AKM':'QRPerformanceStock/Meshy20260913/AKM/SM_PerformanceStock',
    'QBZ':'QRPerformanceStock/Meshy20260913/QBZ191/SM_PerformanceStock',
    'HK416':'HK416/CommonAttachments20260930/Meshes/SM_HK416_qr_performance',
    'A762':'A762/Accessories05/Meshes/SM_A762_qr_performance',
    'M16':'M16A2/UniversalAttachments20260920/Meshes/SM_M16_qr_performance',
    'LMG201':'LMG201/Accessories22/Meshes/SM_LMG201_qr_performance',
    'M249':'M249/CommonParts20261108/Meshes/SM_M249_qr_performance',
    'PKM':'PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_qr_performance',
    'SVD':'SVDDragunov20260922/StockAdapter20260923/Meshes/SM_SVD_qr_performance',
    'Super90':'Super90/CommonStocks20261013/Meshes/SM_Super90_qr_performance',
    'M870':'M870/CommonFurniture20261016/Meshes/SM_M870_qr_performance',
    'Saiga':'Saiga12K/Detail20261018/Attachments/SM_Saiga12K_qr_performance'}
qr={k:'/Game/Weapons/'+v for k,v in catalog.items()}
stocks={'QR':host+'Stocks/SM_725_Stock_QR','Xuanyu':host+'Stocks/SM_725_Stock_Xuanyu'}
grips={k:host+'Foregrips/SM_725_'+k for k in ('angled','prism','vertical','tactical_vertical','canted')}
all_meshes={**qr,**stocks,**grips}
