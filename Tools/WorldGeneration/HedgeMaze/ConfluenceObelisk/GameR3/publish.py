"""Publish a single confluence kit. Preserve other additions to the shared maze catalog."""
from pathlib import Path
import sys,json,shutil,hashlib
prod=Path(sys.argv[1]);stage=prod/sys.argv[2]
data=json.loads((stage/'saved.json').read_text(encoding='utf8'))
dest=data['dest']
if dest!='/Game/Dungeons/HedgeMaze/ConfluenceObeliskR2':raise RuntimeError(dest)
keys={'hc3_spire':'Obelisk','hc3_plumb':'Pendulum','hc3_silk_l':'Veil_L','hc3_silk_r':'Veil_R',
      'hc3_arch':'Threshold','hc3_inlay':'Inlay',**{'hc3_west_'+str(i):'West'+str(i) for i in range(5)}}
paths={k:data['meshes'][name]['mesh'].split('.')[0] for k,name in keys.items()}
def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
output=Path('Content')/dest.removeprefix('/Game/')
output.mkdir(exist_ok=True,parents=True)
previous=prod/'published.json'
before=json.loads(previous.read_text())['hashes'] if previous.exists() else {}
files={}
for asset in data['assets']:
    stem=asset.split('/')[-1].split('.')[0]
    if not stem.startswith(('SM_HC_','M_HC_','T_HC_')):raise RuntimeError(asset)
    filename=stem+'.uasset';part=output/filename
    digest=sha(stage/part)
    if part.exists() and sha(part) not in (digest,before.get(filename)):raise RuntimeError('Existing asset owned elsewhere: '+filename)
    files[filename]=digest
for file in files:
    target=output/file
    if not target.exists() or sha(target)!=files[file]:shutil.copy2(stage/target,target)
catalog=Path('Content/ColdSteelData/hedgemaze_catalog.json')
original=catalog.read_bytes();json_data=json.loads(original.decode('utf-8-sig'))
nl=b'\r\n' if b'\r\n' in original else b'\n'
s=original
for key,path in paths.items():
    existing=json_data['meshes'].get(key)
    if existing is not None and existing!=path:raise RuntimeError(key)
    if existing:continue
    idx=s.index(b'    "stone_obelisk":')
    s=s[:idx]+('    "'+key+'": "'+path+'",').encode()+nl+s[idx:]
if b'"HISM_HC_Spire"' not in s:
    idx=s.index(b'      "HISM_StoneObelisk":')
    s=s[:idx]+b'      "HISM_HC_Spire": {"feet": [[0, 0, 137, 137]], "round": true, "fill": 0.48},'+nl+s[idx:]
if s!=original:
    snapshot=prod/'Before/BeforePublication.json'
    if not snapshot.exists():snapshot.write_bytes(original)
    if catalog.read_bytes()!=original:raise RuntimeError('Catalog changed during writes. Reapply only these keys.')
    catalog.write_bytes(s)
receipt=dict(stage=stage.name,root=dest,meshes=paths,leaf_shape='HISM_HC_Spire',hashes=files,runtime_tested=False)
previous.write_text(json.dumps(receipt,indent=2))
print('Published',len(files),'packages,',len(paths),'mesh paths.',flush=True)
