from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA22"
src=source/"PlanA22"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22")
garden=hm+"/PlanA22"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA21"
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))

folder=garden+"/Meshes"
lib.make_directory(folder)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
paved=json.loads((src/"masonry.json").read_text())
inventory=json.loads((src/"sweeps.json").read_text())
moss=must(garden+"/Materials/M_HM_A22_Ivy")
drift=must(garden+"/Materials/M_HM_A22_Windfall")
before=json.loads((batch/"Before/Content/ColdSteelData/hedgemaze_catalog.json").read_text(encoding="utf-8-sig"))
saved={}
def remember(key,obj):
    save(obj)
    saved[key]=obj.get_path_name().split('.')[0]
    receipt('meshes',saved)
    print('HM22 SAVED',key,saved[key],flush=True)
def new(part):
    clean(folder+"/"+part['name'])
    obj=import_piece(part["name"])
    obj.modify()
    ns=obj.get_editor_property('nanite_settings')
    ns.enabled=False
    obj.set_editor_property("nanite_settings",ns)
    sub.remove_collisions(obj)
    return obj
for key,part in paved.items():
    orig=must(before["meshes"][key])
    sm=new(part)
    sm.set_material(0,must(garden+"/Materials/M_HM_A22_Ashlar"))
    sm.set_material(1,must(garden+"/Materials/M_HM_A22_Lancet"))
    lod(sm,True)
    body=sm.get_editor_property("body_setup")
    oldbody=orig.get_editor_property("body_setup")
    body.modify()
    body.set_editor_property('agg_geom',oldbody.get_editor_property('agg_geom'))
    body.set_editor_property('collision_trace_flag',oldbody.get_editor_property('collision_trace_flag'))
    remember(key,sm)
for key,part in inventory.items():
    sm=new(part)
    fall=key=="garden_windfall"
    for i,fn in enumerate(part["lods"][1:],1):
        result=sub.import_lod(sm,i,str(src/"Meshes"/fn))
        if result!=i:raise RuntimeError(str((key,fn,result)))
    for j in range(len(sm.get_editor_property("static_materials"))):
        sm.set_material(j,drift if fall else moss)
    if not fall:sub.set_lod_screen_sizes(sm,[1.,.345,.147,.067])
    # The tiny animated mesh travels relative to a 226 cm anchor. Keep its release and
    # landing in the primitive bounds without inflating any of the wall pools.
    extent=u.Vector(68,75,229) if fall else u.Vector(4,4,3)
    sm.set_editor_property("positive_bounds_extension",extent)
    sm.set_editor_property("negative_bounds_extension",extent)
    remember(key,sm)
