"""Prepare just the two modified 191 catalog entries on the common in-engine canvas."""
from pathlib import Path
import json,hashlib,shutil,sys,os
tool=Path(__file__).resolve().parent
root=tool.parents[2]
batch=Path(tool.parent.name)/tool.name
prod=Path('F:/FPSGAMEData/ArtProduction')/batch
review=Path('F:/FPSGAMEData/ArtReviews')/batch
work=root/'Work'/batch
host=prod/'CatalogHost'
rel=Path('Content/ColdSteelData/Icons')
files=['ue_qbz191_qbz191_argent_system','ue_qbz191_qbz191_obsidian_system']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if 'publish' not in sys.argv:
 (host/rel).mkdir(parents=True,exist_ok=True)
 (host/'Config').mkdir(exist_ok=True)
 (host/'ArgentIcons.uproject').write_text(json.dumps(dict(FileVersion=3,Plugins=[dict(Name='PythonScriptPlugin',Enabled=True)])))
 (prod/'Before'/rel).mkdir(parents=True,exist_ok=True)
 review.mkdir(parents=True,exist_ok=True)
 for name in files:
  for ext in ('.png','.uasset'):
   source=root/rel/(name+ext);backup=prod/'Before'/rel/source.name
   if not backup.exists():shutil.copy2(source,backup)
   if ext=='.uasset':shutil.copy2(backup,host/rel/source.name)
  shutil.copyfile(work/'Icons'/(name+'.png'),host/rel/(name+'.png'))
 for p in (work/'Icons').glob('ue_qbz191*.png'):shutil.copy2(p,review/p.name)
 shutil.copy2(work/'Mixed/ue_qbz191.png',review/'ue_qbz191_argent_mixed.png')
 (host/'names.json').write_text(json.dumps(files))
else:
 record={}
 entries=json.loads((host/'saved.json').read_text())
 if len(entries)!=len(files):raise RuntimeError('Incomplete import')
 for name in files:
  if name not in entries:raise RuntimeError(name)
  for ext in ('.png','.uasset'):
   path=rel/(name+ext)
   new=host/path
   if not new.is_file():raise RuntimeError(str(new))
   prev=prod/'Before'/path
   if sha(root/path) not in (sha(prev),sha(new)):raise RuntimeError('parallel change '+str(path))
   record[str(path)]=dict(original=sha(prev),installed=sha(new))
 for path,row in record.items():
  out=root/path
  tmp=out.with_suffix('.tmp_argent'+out.suffix+'.staged')
  shutil.copyfile(host/path,tmp)
  if sha(out) not in (row['original'],row['installed']):raise RuntimeError('Concurrent edit '+path)
  os.replace(tmp,out)
 (prod/'icons.json').write_text(json.dumps(record,indent=2))
 print('Published',len(record),'files')
