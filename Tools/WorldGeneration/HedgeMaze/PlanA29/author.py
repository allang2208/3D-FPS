from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))


# Preserve all 30 V28 mesh bindings. Calibrate their shared, maze-only material in the private copy.
path=hm+"/PlanA28/Materials/M_HM_A28_DryLeaf"
clean(path)
leaf=must(path)
node=ed.get_material_property_input_node(leaf,u.MaterialProperty.MP_BASE_COLOR)
if not isinstance(node,u.MaterialExpressionCustom): raise RuntimeError("Missing dry litter graph")
new=(recipe/"autumn.ush").read_text(encoding="utf8")
before=(recipe.parent/"PlanA28/autumn.ush").read_text(encoding="utf8")
prior=node.get_editor_property("code").strip().replace("\r","")
if prior!=before.strip() and "struct FLitterLevels29" not in prior:raise RuntimeError("Unexpected leaf colour graph")
leaf.modify();node.modify()
node.set_editor_property("code",new)
ed.recompile_material(leaf);save(leaf)
print("HM29 calibrated",path)
lib.make_directory(garden+"/Materials")
folder=garden+"/Meshes"
lib.make_directory(folder)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
name="M_HM_A29_Undergrowth"
path=garden+"/Materials/"+name
clean(path)
if lib.does_asset_exist(path):
    m=must(path)
    m.modify()
    ed.delete_all_material_expressions(m)
else:m=tools.create_asset(name,garden+"/Materials",u.Material,u.MaterialFactoryNew())
m.set_editor_property("blend_mode",u.BlendMode.BLEND_OPAQUE)
m.set_editor_property("two_sided",True)
m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
m.set_editor_property("used_with_instanced_static_meshes",True)
inputs={"UV":expression(m,u.MaterialExpressionTextureCoordinate,-970,-630),
        "Tag":expression(m,u.MaterialExpressionTextureCoordinate,-970,-470,coordinate_index=1),
        "Pigment":expression(m,u.MaterialExpressionTextureCoordinate,-970,-320,coordinate_index=2),
        "Rand":expression(m,u.MaterialExpressionPerInstanceRandom,-970,-185),
        "Wet":wetness(m)}

inputs["Pos"]=expression(m,u.MaterialExpressionWorldPosition,-1280,74)
for i,(key,kind) in enumerate([("BO","B"),("N","N"),("ORT","R")]):
    inputs["Leaf"+key]=tex(m,hm+"/Textures/V10_HangingIvy/T_HM_V10_HangingIvy_"+key,kind,125*i+75)
code=(recipe/"herb.ush").read_text(encoding="utf8")
c=expression(m,u.MaterialExpressionCustom,-390,-250,code=code,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
mp=u.MaterialProperty
pins={"return":mp.MP_BASE_COLOR,"OutNormal":mp.MP_NORMAL,"OutRough":mp.MP_ROUGHNESS,"OutSpec":mp.MP_SPECULAR,"OutAO":mp.MP_AMBIENT_OCCLUSION,"OutSSS":mp.MP_SUBSURFACE_COLOR}
outputs=[]
for k in list(pins)[1:]:
    item=u.CustomOutput()
    item.set_editor_property("output_name",k)
    item.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3 if k in ("OutNormal","OutSSS") else u.CustomMaterialOutputType.CMOT_FLOAT1)
    outputs.append(item)
c.set_editor_property("additional_outputs",outputs)
connect_inputs(c,inputs)
for pin,prop in pins.items():
    if not ed.connect_material_property(c,pin,prop):raise RuntimeError(pin)

wind=expression(m,u.MaterialExpressionCustom,-384,517,code="""
float phase=dot(P.xy,float2(.014,.018))+.57*sin(P.x*.031-P.y*.016);
float drift=.68*sin(1.32*T+phase)+.32*sin(2.15*T+phase*.64);
float sway=smoothstep(.06,1.,Tip.y)*drift;
return float3(1.68*sway,-.98*sway,.14*sway);
""",output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
connect_inputs(wind,{"P":inputs["Pos"],"T":expression(m,u.MaterialExpressionTime,-966,625),"Tip":inputs["Pigment"]})
if not ed.connect_material_property(wind,"",mp.MP_WORLD_POSITION_OFFSET):raise RuntimeError("wind")
ed.recompile_material(m)
save(m)
print("HM29 saved herbs",path,flush=True)

kit=json.loads((src/"kit.json").read_text())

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
    screen=[1.]+[min(cap,round(radius/cm,5)) for cm,cap in zip((465.,1080.),(.68,.32))]
    sm.set_editor_property("positive_bounds_extension",u.Vector(2,2,1))
    sm.set_editor_property("negative_bounds_extension",u.Vector(2,2,1))
    sub.set_lod_screen_sizes(sm,screen)
    save(sm)
    saved[key]=sm.get_path_name().split('.')[0]
    tiers[key]=dict(radius_cm=radius,screen=screen,triangles=part["tris"])
    receipt('meshes',saved);receipt('lods',tiers)
    print("HM29 saved",key,screen,flush=True)
