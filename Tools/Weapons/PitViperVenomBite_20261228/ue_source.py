"""Read current production meshes as the animation carriers for R5. No source assets are saved."""
import os, json
from pathlib import Path
import unreal as u
base = Path(os.environ["VENOM_PROD"])
data = base / 'Hosts'
data.mkdir(exist_ok=True,parents=True)
targets = json.loads((base.parents[1]/'PitViperZFightFix_20261227/live_pre_edit_manifest.json').read_text(encoding='utf-8-sig'))['skeletal']
opts = u.FbxExportOption()
for key,val in dict(ascii=False,level_of_detail=False,collision=False,vertex_color=False,export_morph_targets=True).items():
    opts.set_editor_property(key,val)
for key,record in targets.items():
    up=record["ue_path"]
    sk=u.load_asset(up)
    if not sk: raise RuntimeError(up)
    et=u.AssetExportTask()
    et.object=sk
    et.filename=str(data/(key+'.fbx'))
    et.automated=True
    et.replace_identical=True
    et.prompt=False
    et.options=opts
    if not u.Exporter.run_asset_export_task(et):raise RuntimeError(et.filename)
    record['materials']=[dict(idx=i,slot=str(m.material_slot_name),mat=m.material_interface.get_path_name() if m.material_interface else '') for i,m in enumerate(sk.materials)]
    record['skeleton']=sk.skeleton.get_path_name()
    record['morphs']=[str(n) for n in sk.get_all_morph_target_names()]
    u.log('VB05 '+key+' '+record['skeleton'])
(data/'rigs.json').write_text(json.dumps(targets,indent=2),encoding='utf8')
