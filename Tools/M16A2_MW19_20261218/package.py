"""Write a versioned, append-only preview delivery. Does not write Content or Source."""
from pathlib import Path
from hashlib import file_digest
import os,sys,json,shutil
T=Path(__file__).resolve().parent;P=T.parents[1];W=P/'Work'/T.name;R=W/'Review'
data=Path(os.environ.get('FPS_DATA_ROOT','F:/FPSGAMEData'))
A=data/'ArtProduction/SourceAssets/Weapons'/T.name/'Review_R1'
review=data/'ArtReviews/Weapons'/T.name/'R1'
receipt=data/'ArtProduction'/T.name/'Review_R1'
def read(p):return json.loads(p.read_text('utf8'))
def sha(p):
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()
def copy(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    if dst.exists():
        if sha(src)!=sha(dst):raise ValueError('Preserve prior revision '+str(dst))
    else:shutil.copyfile(src,dst)
    hashes[dst.relative_to(data).as_posix()]=dict(bytes=src.stat().st_size,sha256=sha(src))
hashes={}
vs=['OT','DV','AO'];fs=['base','angled','vertical','tactical_vertical','canted','prism']
if 'library' in sys.argv:
    for sub in ['Animation','Clips','Audio','Maps','Fits']:
        for path in sorted((W/sub).rglob('*')):
            if path.is_file():copy(path,A/path.relative_to(W))
    for name in ['surfaces.npz','grips.json','mount_exit.npz','mount_seeds.npz','pieces.json','pivots.json']:
        copy(W/name,A/name)
    (W/'artwork.json').write_text(json.dumps(hashes,indent=1),'utf8')
    copy(W/'artwork.json',receipt/'artwork.json')
else:
    files=['Highlights','Grips']+[v+('_'+f if f!='base' else '') for v in vs for f in fs]
    videos={k:read(R/(k+'.json')) for k in files}
    (R/'Index.html').write_text((T/'review.html').read_text('utf8').replace('__DATA__',json.dumps(videos,ensure_ascii=False)),'utf8')
    for name in ['Overview.jpg','Contact.jpg','M16A2.gif']+[k+'.mp4' for k in files]+[k+'.json' for k in files]+['Index.html']:
        copy(R/name,review/name)
    for p in sorted(T.iterdir()):
        if p.is_file():copy(p,receipt/'Recipe'/p.name)
    for name in ['contacts.json','contact_samples.json','read_contact.log','export_OT.log','export_DV.log','export_AO.log']:
        copy(W/name,receipt/name)
    evidence={v:read(W/'Animation'/v/'readback.json') for v in vs}
    result=dict(version='M16A2 MW19 R1',date='2026-12-19',stage='Offline editable motion preview',game_integration=False,
        source='FPSGAME M4A1 MW19 Game_R6c 60 Hz / R8 camera, secondary magazine, V9 hands',
        bodies=vs,grips=fs,actions=32,additional_per_configuration=['reload_ext','reload_empty_ext','burst','burst_ads'],
        shot_seconds=dict(OT=[0,.08,.16,.34,.42,.50],DV=[0,.08,.16,.34,.42,.50],AO=[0,.4]),
        author_clips=len(list((W/'Clips').rglob('*.npz'))),fbx=len(list((W/'Animation').rglob('*.fbx'))),
        master_samples=sum(len(r['samples']) for v in vs for r in evidence[v].values()),
        max_position_delta_mm=max(r['max_position_mm'] for v in vs for r in evidence[v].values()),
        bvh_samples=sum(sum(r.values()) for r in read(W/'contact_samples.json').values()),
        bvh_hit_samples=sum(sum(len(a) for a in r.values()) for r in read(W/'contacts.json').values()),
        scope='Selected V9 hand triangles against the guard and mounted hardware at authored frames. Does not include UE live overlays, other garments or all interpolated poses.',
        backup='NAS pending',files=hashes)
    (W/'preview.json').write_text(json.dumps(result,indent=1),'utf8')
    copy(W/'preview.json',receipt/'preview.json')
    print({k:v for k,v in result.items() if k!='files'})
print('DELIVERED',len(hashes),sum(r['bytes'] for r in hashes.values()))
