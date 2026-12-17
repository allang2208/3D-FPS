from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA26"
src=source/"PlanA26"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA26")
garden=hm+"/PlanA26"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA21"
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))

lib.make_directory(garden+"/Materials")
folder=garden+"/Meshes"
lib.make_directory(folder)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
name="M_HM_A26_DryLeaf"
path=garden+"/Materials/"+name
clean(path)
if lib.does_asset_exist(path):
    m=must(path)
    m.modify()
    ed.delete_all_material_expressions(m)
else:m=tools.create_asset(name,garden+"/Materials",u.Material,u.MaterialFactoryNew())
m.set_editor_property("blend_mode",u.BlendMode.BLEND_OPAQUE)
m.set_editor_property("two_sided",True)
m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_DEFAULT_LIT)
m.set_editor_property("used_with_instanced_static_meshes",True)
inputs={"UV":expression(m,u.MaterialExpressionTextureCoordinate,-970,-630),
        "Tag":expression(m,u.MaterialExpressionTextureCoordinate,-970,-470,coordinate_index=1),
        "Pigment":expression(m,u.MaterialExpressionTextureCoordinate,-970,-320,coordinate_index=2),
        "Rand":expression(m,u.MaterialExpressionPerInstanceRandom,-970,-185),
        "Wet":wetness(m)}
for i,(key,kind) in enumerate([("BladeColor","B"),("BladeN","N"),("BladeR","R")]):
    inputs[key]=tex(m,hm+"/PlanA23/Textures/T_HM_A23_"+key,kind,125*i+75)
code=(recipe/"autumn.ush").read_text(encoding="utf8")
c=expression(m,u.MaterialExpressionCustom,-390,-250,code=code,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
mp=u.MaterialProperty
pins={"return":mp.MP_BASE_COLOR,"OutNormal":mp.MP_NORMAL,"OutRough":mp.MP_ROUGHNESS,"OutSpec":mp.MP_SPECULAR,"OutAO":mp.MP_AMBIENT_OCCLUSION}
outputs=[]
for k in list(pins)[1:]:
    item=u.CustomOutput()
    item.set_editor_property("output_name",k)
    item.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3 if k=="OutNormal" else u.CustomMaterialOutputType.CMOT_FLOAT1)
    outputs.append(item)
c.set_editor_property("additional_outputs",outputs)
connect_inputs(c,inputs)
for pin,prop in pins.items():
    if not ed.connect_material_property(c,pin,prop):raise RuntimeError(pin)
ed.recompile_material(m)
save(m)
print("HM26 saved Autumn",path,flush=True)

kit=json.loads((src/"kit.json").read_text())
spec=json.loads((recipe/"recipe.json").read_text())
saved={}
tiers={}
for key,part in kit.items():
    clean(folder+"/"+part["name"])
    sm=import_piece(part["name"])
    sm.modify()
    # These blades rely on their authored silhouette chains, with no voxel or alpha-card fallback.
    ns=sm.get_editor_property("nanite_settings")
    ns.enabled=False
    sm.set_editor_property("nanite_settings",ns)
    sub.remove_collisions(sm)
    for i,fn in enumerate(part["lods"][1:],1):
        if sub.import_lod(sm,i,str(src/"Meshes"/fn))!=i:raise RuntimeError(fn)
    for j in range(len(sm.get_editor_property("static_materials"))):sm.set_material(j,m)
    radius=sm.get_bounds().sphere_radius
    screen=[1.]+[min(cap,round(radius/cm,5)) for cm,cap in zip(spec["lod_reference_cm"],(.84,.44,.27))]
    sub.set_lod_screen_sizes(sm,screen)
    save(sm)
    saved[key]=sm.get_path_name().split('.')[0]
    tiers[key]=dict(radius_cm=radius,screen=screen,triangles=part["tris"])
    receipt('meshes',saved);receipt('lods',tiers)
    print("HM26 saved",key,screen,flush=True)
