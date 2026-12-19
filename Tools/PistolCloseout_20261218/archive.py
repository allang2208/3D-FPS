from snapshot import *
source=art/'Release'
def store(path,destination):
    target=art/destination
    if target.exists() and sha(target)!=sha(path):
        target=art/'Revisions'/sha(path)[:12]/destination
    if not target.exists():copy(path,target)
    if sha(path)!=sha(target):raise ValueError(target)
for f in tool.iterdir():
    if f.is_file():store(f,Path('Recipe')/f.name)
for rel in (tool/'runtime_files.txt').read_text().splitlines():
    original=job/'Before'/rel
    dest=Path('Source/FPSGAME')/rel
    store(original,Path('Before')/dest)
    store(root/dest,Path('Release')/dest)
for rel in ['Config/DefaultGame.ini']:
    store(job/'Before'/rel,Path('Before')/rel)
    store(root/rel,Path('Release')/rel)
for f in job.glob('*.json'):store(f,Path('Receipts')/f.name)
for f in job.glob('editor-build-*.log'):store(f,Path('Receipts')/f.name)
for folder in ('M1911','PitViper2011','Export'):
    for f in (job/folder).rglob('*'):
        if f.is_file():store(f,Path('Motion')/f.relative_to(job))
for row in json.loads((job/'published.json').read_text())['packages']:
    stage_file=stage/row['path']
    if sha(stage_file)!=row['new']:raise ValueError(stage_file)
    store(stage_file,Path('Release/Content')/row['path'])
print('complete',art)
