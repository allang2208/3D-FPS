"""Package the native timing, calibrated channels, portable master and restore recipe."""
import json,hashlib,shutil
from paths715 import *
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def cp(p,d):
    d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d)
batch.mkdir(parents=True,exist_ok=True)
for src in ['Timeline.json','Contact.npz','target.npz','source.json','parts.json','surface.npz','study/study.json']:
    dst=assets/src if src=='Timeline.json' else assets/'Calibration'/src
    cp(job/src,dst)
for src in ['Actions','native']:
    for p in (job/src).glob('*.npz'):cp(p,assets/src/p.name)
for p in tool.iterdir():
    if p.suffix in ('.py','.ps1','.md'):cp(p,batch/'Tools'/tool.name/p.name)
cp(tool.parent/'GModMotion'/'inventory.py',batch/'Tools'/'GModMotion'/'inventory.py')
cp(tool/'README.md',assets/'README.md')
plan=json.loads((job/'Timeline.json').read_text())
audio=json.loads((assets/'Audio'/'Events.json').read_text())
index=dict(version=version,task=tool.name,root=assets.as_posix(),author='Tools/'+tool.name,upstream=source.relative_to(project).as_posix(),upstream_sha256=digest(source),
           materials={f.relative_to(project).as_posix():digest(f) for f in detail.glob('*.png')},model=plan['model'],sha256=plan['sha256'],
           gma=['3529260905','2459720887'],class_id='mg_iw9_swhiskey',master='DW715_Basilisk_R1.blend',
           clips=[k['key'] for k in plan['clips']],missing_audio=audio['missing'],status='offline authoring, no game integration, no preview or testing',nas='pending')
index['files']=[dict(file=f.relative_to(assets).as_posix(),bytes=f.stat().st_size,sha256=digest(f)) for f in sorted(assets.rglob('*')) if f.is_file() and f.name!='R1.json']
for folder in [assets,batch]:(folder/'R1.json').write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf8')
print('R1',assets,'files',len(index['files']),'MiB',round(sum(k['bytes'] for k in index['files'])/(1024**2),1))
