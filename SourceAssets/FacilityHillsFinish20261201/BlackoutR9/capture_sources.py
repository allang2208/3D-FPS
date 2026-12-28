"""Extract current authoring inputs, including mesh section order from UE."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from batch import *
import unreal as u
here(u)
world=u.EditorLoadingAndSavingUtils.load_map('/Game/'+MAP)
gen,=u.GameplayStatics.get_all_actors_of_class(world,u.AuthoredDungeonGenerator)
cat=json.loads(gen.get_editor_property('module_catalog_json'))
write(BATCH/'live.json',cat)
work={}
for m in cat['modules']:
    for part in m['parts']:
        path=part.get('mesh','').split('.')[0]
        name=path.rsplit('/',1)[-1]
        if not path.startswith('/Game/Dungeons/') or not name.startswith('SM_'):continue
        if re.search('glass|leaf|lamp|mirror|water|debris|paper|sign|poster|plant|fern|ivy|tarp|cloth|soil|rug|decal|screen|label|foliage|carpet|damage|diffuser|overlay|doorleaf|window|curtain|fx_|paintmark|puddle|_uv2|_R8|_R6',name,re.I):continue
        if not re.search('wall|slab|panel|floor|roof|shell|stair|frame|duct|pipe|grate|base|coping|hardware|rail|power|cable|column|ceil|truss|beam|equip|paving|structure|shelf|chair|table|bed|rack|shelv|desk|service|platform|fixture|trim|dado|locker|furniture|tank|apparatus|machine|pump|bench|skirt|cabinet|pillar|fence|cart|trolley|vent|nosing|gantry|support|rigging|engine|case|counter|conveyor|gurney|awning|crate|stool|valve|vessel|drain|ladder|conduit|hau[l]|stretcher|sofa|storage|console|track|carriage|hardware|shutter|switch|wiring|stanchion|grid|metal|ladder|barrier|guard|louvre|louver|_AC_|plumb|supply|motor',name,re.I):continue
        work.setdefault(path,[]).append(m['id'])
out=SRC/'SourceMeshes'
out.mkdir(exist_ok=True)
options=u.FbxExportOption()
options.set_editor_property('collision',False)
options.set_editor_property('level_of_detail',False)
options.set_editor_property('ascii',False)
manifest=read(BATCH/'input_meshes.json') if (BATCH/'input_meshes.json').exists() else {}
through=max((row['path'] for row in manifest.values()),default='')
for path,modules in sorted(work.items()):
    if path<=through:continue
    sm=u.load_asset(path)
    if not isinstance(sm,u.StaticMesh):continue
    n=sm.get_num_triangles(0)
    if n>120000:continue
    name=path.rsplit('/',1)[-1]
    key='SM_B9_'+name[3:55]+'_'+hashlib.sha1(path.encode()).hexdigest()[:6]
    output=out/(key+'.fbx')
    materials=[sm.get_material(i).get_path_name() if sm.get_material(i) else '' for i in range(len(sm.get_editor_property('static_materials')))]
    task=u.AssetExportTask()
    task.object=sm
    task.filename=str(output)
    task.options=options
    task.automated=True
    task.prompt=False
    task.replace_identical=True
    task.exporter=u.StaticMeshExporterFBX()
    if not u.Exporter.run_asset_export_task(task):raise RuntimeError(path)
    box=sm.get_bounding_box()
    manifest[key]=dict(path=path,rooms=sorted(set(modules)),slots=materials,triangles=n,
        bounds=[[v.x,v.y,v.z] for v in [box.min,box.max]])
    if len(manifest)%12==0:write(BATCH/'input_meshes.json',manifest)
write(BATCH/'input_meshes.json',manifest)
print('R9 extracted',len(manifest))
