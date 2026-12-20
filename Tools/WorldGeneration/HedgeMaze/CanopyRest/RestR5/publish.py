"""Add native routes first; switch the T8 profiles only after all roles have been saved."""
from pathlib import Path
import os,runpy,json,uuid,hashlib
root=Path.cwd()
batch=Path(os.environ['RF_JOB'])
src=Path(os.environ['RF_SRC'])
def read(f):return json.loads(f.read_text(encoding='utf-8-sig'))
record=read(batch/'assets_saved.json')
if not record.get('complete'):raise RuntimeError('Need complete UE asset receipt')
api=runpy.run_path(str(root/'Tools/PlayerBody/config_transaction.py'))
body_path=root/'Content/ColdSteelData/player_body.json'
seat_path=root/'Content/ColdSteelData/hedgemaze_furniture_rest.json'
oldbody=body_path.read_bytes()
body=json.loads(oldbody.decode('utf-8-sig'))
owned=[]
roles=['Rest.'+t+'.'+p for t in ('CanopySeat','CanopyBed') for p in ('Enter','Idle','Exit')]
for who in ('default','kaitlin'):
    node=body if who=='default' else body['body_variants'][who]
    if node['body_mesh']!=read(batch/who/'rig.json')['mesh']:raise RuntimeError('New native rig for '+who)
    prefix=() if who=='default' else ('body_variants',who)
    for role in roles:
        target=record['variants'][who][role]
        if not (root/'Content'/(target.split('.')[0][6:]+'.uasset')).is_file():raise FileNotFoundError(target)
        if node['clips'].get(role) not in (None,target):raise RuntimeError('Clip was already assigned by another owner '+role)
        node['clips'][role]=target
        node.setdefault('furniture_camera_tracks',{})[role]=record['camera_tracks'][who][role]
        owned.extend([prefix+('clips',role),prefix+('furniture_camera_tracks',role)])
# Use the project writer: its lock and per-key merge preserve all non-furniture roles.
with api['_lock'](root/'Saved/FurnitureRestConfigWrites/writer.lock'):
    before=seat_path.read_bytes()
    if before!=(batch/'Before/Content/ColdSteelData/hedgemaze_furniture_rest.json').read_bytes():
        raise RuntimeError('T8 profile changed; reconcile instead of replacing')
    config=json.loads(before.decode('utf-8-sig'))
    # Both new poses start at ground Z. The elevation and folded blanket are now baked, not added again at runtime.
    config['types']['CanopySeat']=dict(lying=False,surface_height=66.12,entry_offset=[0.,70.,0.],entry_yaw=-171.)
    config['types']['CanopyBed']=dict(lying=True,surface_height=106.604,entry_offset=[169.,39.91088485717769,0.],entry_yaw=90.)
    for item in config['furniture']:
        if item.get('instance_pool')=='HISM_CanopyBench':
            for st in item['slots']:
                st['kind']='CanopySeat'
                st['seat'][0]=25.4
        if item.get('instance_pool')=='HISM_CanopyBed':
            item['slots'][0]['kind']='CanopyBed'
            item.pop('cover_lift_cm',None)
    for k in roles:
        track=record['camera_tracks']['default'][k]
        config['clips'][k]={'duration':track['duration'],'camera':[pt+[0.,0.] for pt in track['eyes']]}
    resp=api['commit'](body_path,oldbody,body,owned_paths=owned,producer=__file__)
    if before!=seat_path.read_bytes():raise RuntimeError('Concurrent seat edit')
    tmp=seat_path.with_name('.t8profile-'+uuid.uuid4().hex+'.tmp')
    tmp.write_text(json.dumps(config,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    os.replace(tmp,seat_path)
    (batch/'published.json').write_text(json.dumps(dict(body=resp,profiles=str(seat_path),roles=record['variants'],runtime_tested=False),indent=2,ensure_ascii=False),encoding='utf8')
print('R5 published to T8 only',len(owned),'clip and POV fields')
