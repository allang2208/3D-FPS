import json, os, hashlib
from pathlib import Path

PROJECT=Path(__file__).resolve().parents[3]
PROD=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
KEY='PriestessGuardSet20261222'
SET='priestess_guard'
PREFIX='ue_'+SET+'_'
PARTS=('Helmet','Cuirass','Legs','Gauntlets','Boots')
PIECES=[PREFIX+s.lower() for s in PARTS]
PLAN='craft_plan_tailor_set_'+SET
BASE='/Game/Characters/ModularOutfit20260924/'+KEY
DATA=PROJECT/'Content/ColdSteelData'
SRC=PROD/'SourceAssets/Characters'/KEY
OUT=SRC/'PlayerR1'
BATCH=PROD/KEY/'PlayerR1'
PAGES=PROD/'SourceAssets/Items/EquipmentBlueprint/20261226-PriestessGuard'
AT='ue_arcane_templar_'
def read(p):return json.loads(p.read_bytes())
def write(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def path_of(ref):return PROJECT/'Content'/(ref.split('.')[0].removeprefix('/Game/')+'.uasset')
def first_person(ref):
    return ref.replace('ArcaneTemplarSet20261202',KEY).replace('SK_AT_', 'SK_PG_')
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
