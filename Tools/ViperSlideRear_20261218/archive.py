from publish import *
manifest=[]
def keep(src,rel):
    dst=art_src/rel
    if dst.exists() and digest(src)!=digest(dst):raise FileExistsError(dst)
    mirror(src,dst)
    manifest.append(dict(path=Path(rel).as_posix(),sha256=digest(src),bytes=src.stat().st_size))
for f in (job/'Export').rglob('*'):
    if f.suffix in ('.blend','.png','.fbx'):keep(f,f.relative_to(job))
for name in ['layout.json','shells.json','Wrapped.blend','Body.blend','Upper.npz','ue_import.json','published.json','inputs.json']:keep(job/name,name)
for f in tool.iterdir():
    if f.suffix in ('.py','.ps1','.md'):keep(f,Path('Recipe')/f.name)
for row in json.loads((job/'published.json').read_text())['files']:
    rel=Path(row['path'])
    keep(stage/rel,Path('Release/Content')/rel)
    if row['before']:keep(before/rel,Path('Before/Content')/rel)
index=art_src/'Files.json'
if not index.exists():index.write_text(json.dumps(dict(version=tool.name,files=manifest),indent=2))
print('Archived',art_src,len(manifest),'files',sum(d['bytes'] for d in manifest),'bytes')
