"""Archive only the V5 visual work and the measurement receipts for this iteration."""
from pathlib import Path
import os,shutil,json,hashlib
Z=Path(__file__).resolve().parent
P=Z.parents[1]
work=P/'Work'/Z.name
job=work/'Photo05'
production=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
assets=production/'SourceAssets/Weapons'/Z.name
out=assets/'Photo05';views=production.parent/'ArtReviews'/Z.name/'Photo05'
logs=production/Z.name/'Photo05'/'Receipts';logs.mkdir(exist_ok=True,parents=True)
def cp(f,to):
 to.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(f,to)
def stamp(p):
 with p.open('rb') as f:return dict(file=str(p),bytes=p.stat().st_size,sha256=hashlib.file_digest(f,'sha256').hexdigest())
for name in ('photo05.py','cover_read.py','cover_read.ps1','cover_projection.py','cover_motion.py','cover_encode.py','archive_cover.py','README.md'):
 cp(Z/name,out/'Recipe'/name)
for name in ('cover_read.log','readonly.json','curves.json','timeline.json','sweep.json','closed_projection.json','main.log','motion.log','motion_frames.json'):
 cp(job/name,logs/name)
for name in ('opening_hits.json','crop_registration.json'):cp(work/'Photo04'/name,logs/'Photo04'/name)
cp(job/'compressed_tracks.json',out/'Inputs/UE_R2_tracks.json')
records=[stamp(out/'S12K_Photo05.blend'),stamp(assets/'Photo04'/'S12K_Photo04.blend')]
for kind in ('Factory','Closed','Open','Returning','Shade'):
 records.append(stamp(views/('S12K_'+kind+'05.png')))
records.append(stamp(views/'S12K_Motion05.mp4'))
receipt=dict(revision='Photo05',role='S12K art preview',source='Photo04',ue_modified=False,runtime=False,files=records,results=str(logs),nas='pending')
for d in (out,logs):(d/'Photo05.json').write_text(json.dumps(receipt,indent=1,ensure_ascii=False),'utf8')
print('COPY',[(Path(k['file']).name,k['bytes'])for k in records])
