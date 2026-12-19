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
for folder in ('Export','Single','Left','Before'):
    for f in sorted((job/folder).rglob('*')):
        if f.is_file():retain(f,f.relative_to(job))
source=job.parent/'G18X13_Hands_R2_20261218'
for side in ('Single','Left','r','l'):
    f=source/('G18_V9_R2_'+side+'.blend')
    retain(f,Path('Inputs')/f.name)
for rel in ('G18_Drum50_Editable.blend','Reload/G18_Drum50_Reload_Editable.blend'):
    retain(root/'SourceAssets/G18Drum50_20261003'/rel,Path('Inputs/Drum50')/rel)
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
