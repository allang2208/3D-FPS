"""Keep the exact motion sources, recipes, source deltas and released packages."""
from dependencies import *
archive=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
files=[]
def retain(path,rel):
    dst=archive/rel;sha=digest(path)
    if dst.exists() and digest(dst)!=sha:raise FileExistsError(dst)
    mirror(path,dst)
    files.append(dict(path=Path(rel).as_posix(),bytes=path.stat().st_size,sha256=sha))
for f in job.iterdir():
    if f.suffix in ('.json','.npz'):retain(f,f.name)
for folder in ('Export','Single','Left','r','l','native','conv','stock','study'):
    for f in sorted((job/folder).rglob('*')):
        if f.suffix in ('.npz','.fbx','.blend','.json'):retain(f,f.relative_to(job))
# Preserve the rig, V9 surface and paired trajectories used for this bake.
for rel in ('PistolFamily_20261217/M1911/rig.npz','PistolFamily_20261217/M1911/Mesh.npz',
        'PairSprintV5_20261218/l_source.npz','PairSprintV5_20261218/r_source.npz'):
    retain(job.parent/rel,Path('Inputs/Work')/rel)
for side in ['l','r']:
    for src in sorted((job.parent/'PistolFamily_20261217/M1911'/side).glob('*.npz')):
        if src.stem.startswith(('yield','quickcombat')):
            retain(src,Path('Inputs/Work')/src.relative_to(job.parent))
for rel in ['Single/G18_single_Editable.blend','Dual/r/G18_r_Editable.blend','Dual/l/G18_l_Editable.blend']:
    name=Path('SourceAssets/G18Integration20260929')/rel
    retain(root/name,Path('Inputs')/name)
for f in sorted(tool.iterdir()):
    if f.suffix in ('.py','.ps1','.md','.txt'):retain(f,Path('Recipe')/f.name)
for entry in json.loads((job/'published.json').read_text())['files']:
    rel=Path(entry['path'])
    retain(stage/rel,Path('Release/Content')/rel)
for name in (tool/'runtime_files.txt').read_text().splitlines():
    rel=Path('Source/FPSGAME')/name
    retain(root/rel,Path('Release')/rel)
index=archive/'Files.json'
if not index.exists():index.write_text(json.dumps(dict(version=tool.name,files=files),indent=2))
print('Archived',len(files),'files to',archive)
