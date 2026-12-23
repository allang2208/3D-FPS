from pathlib import Path
import json, os
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
KEY = 'PriestessGuardSet20261222'
PROD = Path(os.getenv('FPS_ART_PRODUCTION', 'F:/FPSGAMEData/ArtProduction'))
SOURCE = PROD / 'SourceAssets' / 'Characters' / KEY
V3 = SOURCE / 'HighPolyV3/PriestessGuard_V3_HighPoly_Master.blend'
RUN = 'Stage3Halberd'
WORK = ROOT / 'Work' / KEY / RUN
OUT = SOURCE / RUN
RECEIPTS = PROD / KEY / RUN
RIG = ROOT / 'SourceAssets/ModernTacticalSet20261113'
CATS = ('Helmet','Cuirass','Legs','Gauntlets','Boots')
HP = SOURCE/'Stage2R8' / 'PriestessGuard_Jason_R8_HP.blend'
LP = OUT / 'PriestessGuard_Jason_R9_LP.blend'
CS = np.array([-100.,-100.,100.])
def collections():
    import bpy
    return [bpy.data.collections[f'{i:02d}_{s}_HP'] for i,s in enumerate(CATS,1)]

def store(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False,indent=2),encoding='utf8')

def points(o):
    x = np.empty(len(o.data.vertices)*3, np.float32)
    o.data.vertices.foreach_get('co',x)
    return x.reshape(-1,3)*CS

def edit(o,p):
    o.data.vertices.foreach_set('co', np.asarray(p / CS,np.float32).ravel())
    o.data.update()

def unit(x):
    return x / np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)

def smooth(x):
    x = np.clip(x,0,1)
    return x*x*(3-2*x)

def jason():
    return json.loads((RIG / 'PatrolShirtR2/World/shirt_Jason.json').read_bytes())
BODY=SOURCE/'Stage2R7'
PREV=SOURCE/'Stage2R8'
REFERENCE=PROD.parent/'ArtReviews/HedgeMaze/20261222-PriestessGuard-ArmorConcept/PriestessGuard_Armor_Turnaround_V3.jpg'
R9=SOURCE/'Stage2R9'
MOTION=OUT/'Motion'
WEAPON=OUT/'Halberd'
ANIM=OUT/'Anim60'
ARMED=OUT/'PriestessGuard_Halberd.blend'
FRAMES=dict(Idle=216,Walk=72,Run=44,Hit=46,Stun=144,Knockdown=78,GetUp=136,Death=144)
LOOPS=('Idle','Walk','Run','Stun')
SPEED={'Walk':103.3333333,'Run':304.363636}
for path in (WORK,MOTION,WEAPON,ANIM,RECEIPTS):path.mkdir(parents=True,exist_ok=True)
