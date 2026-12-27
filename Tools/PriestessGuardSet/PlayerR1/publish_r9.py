"""Promote only the split player parts. The shared materials and boss stay untouched."""
from common import *
import shutil
r9=PROD/KEY/'Stage2R9'
receipt=read(r9/'import.json')
packages={}
for group in ('static','skeletal'):
    for name,row in receipt[group].items():
        if name=='SK_PG_Helmet_Jason':continue # closed visor uses the head socket
        ref=row['asset']
        if not ref.startswith(BASE+'/') or not name.startswith(('SK_PG_','SM_PG_')):raise ValueError(ref)
        file=path_of(ref)
        src=r9/'Host'/file.relative_to(PROJECT)
        sha=digest(src)
        if file.exists() and digest(file)!=sha:raise RuntimeError('Occupied package '+ref)
        packages[ref]=(src,file,sha)
for src,file,sha in packages.values():
    if not file.exists():
        file.parent.mkdir(parents=True,exist_ok=True)
        with src.open('rb') as data,file.open('xb') as dest:shutil.copyfileobj(data,dest)
write(BATCH/'Jason.json',{k:v[2] for k,v in packages.items()})
print('R9 player packages',len(packages))
