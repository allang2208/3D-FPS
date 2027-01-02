import sys,hashlib,json
from pathlib import Path
root=Path.cwd().resolve()
sys.path.insert(0,str(root))
from compare import compare
cfg=json.loads((root/'index.json').read_bytes())
reports={}
for mode in ('handbrain','maggot'):
 before=root/'Inputs/Project/SourceAssets/MonsterStyleV1'/mode/('SK_'+mode+'_StyleV1.fbx')
 files=list((root/'Export').glob('*/'+before.name))
 assert len(files)==1
 check=compare(files[0],before)
 reports[mode]=dict(arrays=check['arrays'],approved=check['arrays_source'],rebuilt=check['arrays_generated'],object_names=check['objects_matched'],differences=check['delta'])
 print(mode,check['arrays'],check['objects_matched'],len(check['delta']),str(check['delta'])[:220],flush=True)
(root/'fbx.json').write_text(json.dumps(reports,sort_keys=True),encoding='utf8')
