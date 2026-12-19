"""Store the final files, exact before set and editable sources outside the host."""
from publish import *
rows=[]
def add(p,rel):
    sha=digest(p)
    copy_once(p,art_src/rel)
    rows.append(dict(path=Path(rel).as_posix(),sha256=sha,bytes=p.stat().st_size))
for p in sorted((job/'Export').rglob('*')):
    if p.is_file() and p.suffix in ('.fbx','.blend','.json','.png'):add(p,p.relative_to(job))
for name in ['Body.blend','Wrapped.blend','parts.json','layout.json','anchors.json','Upper.npz','Lower.npz','Controls.npz','inputs.json','published.json','ue_import.json']:
    add(job/name,name)
for p in sorted(tool.iterdir()):
    if p.is_file() and p.suffix in ('.py','.ps1','.md'):add(p,Path('Recipe')/p.name)
for p in sorted((job.parent/'PistolFamily_20261217/PitViper2011').rglob('*.npz')):
    add(p,Path('MotionSource')/p.relative_to(job.parent/'PistolFamily_20261217/PitViper2011'))
for row in json.loads((job/'published.json').read_text())['files']:
    rel=row['path']
    add(stage/rel,Path('Release/Content')/rel)
    if row['before']:add(before/rel,Path('Before/Content')/rel)
receipt=art_src/'Files.json'
doc=json.dumps(dict(version='Pit Viper V2 / 20261218',files=rows),indent=2,ensure_ascii=False)
if not receipt.exists():receipt.write_text(doc,encoding='utf8')
print('PV2 archived',art_src,len(rows),'files',sum(row['bytes'] for row in rows),'bytes')
