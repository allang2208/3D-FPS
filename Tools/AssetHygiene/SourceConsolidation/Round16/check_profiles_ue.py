"""Offline comparison of just the 15 approved sprint entries. Never save the temporary profiles."""
from pathlib import Path
import json,sys
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
root=project/'Work/Retirement-20261231-1902'
phase='LiveLayer' if (root/'C-07/LiveLayer/result.json').is_file() else 'DraftLayer'
loc=root/'C-07'/phase/'Output'
paths=json.loads((project/'SourceAssets/M16SprintDoorWrist20261002/Sprint/import-receipt.json').read_bytes())['profiles']
result={}
def unpack(clips):
    def get(x,k):return x.get_editor_property(k)
    data={}
    for c in clips:
        base=get(c,'base')
        if base:
            key=base.get_path_name()
            if key in data:raise RuntimeError('ambiguous clip '+key)
            data[key]=[get(c,'duration'),{str(get(t,'bone')):[list(get(t,'times')),list(get(t,'values'))] for t in get(c,'tracks')}]
    return data
for family,row in paths.items():
    p=loc/(family+'-sprint.json')
    ref=u.load_asset(row['asset'].split('.')[0])
    current=unpack(ref.get_editor_property('clips'))
    temp=u.new_object(u.WeaponGripProfile)
    if not temp.get_path_name().startswith('/Engine/Transient')or not temp.set_shared_clips_from_json(p.read_text(encoding='utf-8')):
        raise RuntimeError('profile reconstruction failed '+family)
    made=unpack(temp.get_editor_property('clips'))
    if len(made)!=3 or any(data!=current[k]for k,data in made.items()):raise RuntimeError(family)
    result[family]={k:dict(bones=len(v[1]),keys=sum(len(z[0])for z in v[1].values()))for k,v in made.items()}
if len(result)!=5:raise RuntimeError('missing grip variant')
with (root/(phase+'-profiles.json')).open('x',encoding='utf8')as f:json.dump(result,f,sort_keys=True)
u.log('Recreated 15 accepted sprint entries in five transient profiles without changing any asset.')
