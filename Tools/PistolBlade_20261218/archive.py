from publish import *
manifest=[]
def keep(src,rel):
    dst=art_src/rel
    if dst.exists() and digest(src)!=digest(dst):raise FileExistsError(dst)
    mirror(src,dst)
    manifest.append(dict(path=Path(rel).as_posix(),sha256=digest(src),bytes=src.stat().st_size))
for f in (job/'Export').rglob('*'):
    if f.suffix in ('.blend','.png','.fbx'):keep(f,f.relative_to(job))
for name in ['ue_import.json','published.json','inputs.json','screen_motion.json','Native/units.json','Native/link.json','build_receipt.json']:
    if (job/name).exists():keep(job/name,name)
for name in ['OffhandKukriComponent.cpp','OffhandKukriComponent.h','OffhandKukriStrike.cpp','PistolBladePresentation.h']:
    rel=Path('Source/FPSGAME/Weapons/Kukri')/name
    keep(root/rel,Path('Release')/rel)
    if (job/'Before'/name).exists():keep(job/'Before'/name,Path('Before')/rel)
for f in tool.iterdir():
    if f.suffix in ('.py','.ps1','.md'):keep(f,Path('Recipe')/f.name)
for row in json.loads((job/'published.json').read_text())['files']:
    rel=Path(row['path'])
    keep(stage/rel,Path('Release/Content')/rel)
    if row['before']:keep(before/rel,Path('Before/Content')/rel)
index=art_src/'Files.json'
index.write_text(json.dumps(dict(version=tool.name,files=manifest),indent=2))
print('Archived',art_src,len(manifest),'files',sum(d['bytes'] for d in manifest),'bytes')
