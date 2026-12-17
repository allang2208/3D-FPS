from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA23"
src=source/"PlanA23"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA23")
garden=hm+"/PlanA23"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA21"
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))

lib.make_directory(garden+"/Textures")
lib.make_directory(garden+"/Materials")
folder=garden+"/Meshes"
lib.make_directory(folder)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
scan=json.loads((source/"PlanA19/scan.json").read_text())["Litter"]["textures"]
tiles=source.parent/"HillsForestPath"/"ForestLitter-R29"
sources={"BladeColor":(source/scan["BaseColor"],"B"),"BladeN":(source/scan["Normal"],"N"),
         "BladeR":(source/scan["Roughness"],"R"),"BedColor":(tiles/"T_ShoulderLeafColor.png","B"),
         "BedSurface":(tiles/"T_ShoulderLeafSurface.png","R")}
paths={}
for key,(filename,kind) in sources.items():
    name="T_HM_A23_"+key
    path=garden+"/Textures/"+name
    clean(path)
    if not lib.does_asset_exist(path):
        task=u.AssetImportTask()
        task.filename=str(filename)
        task.destination_path=garden+"/Textures"
        task.destination_name=name
        task.automated=True
        task.save=False
        task.replace_existing=False
        task.factory=u.TextureFactory()
        tools.import_asset_tasks([task])
        if not lib.does_asset_exist(path) and task.imported_object_paths:
            obj=u.load_asset(task.imported_object_paths[0])
            if obj and obj.get_path_name().startswith(garden+"/Textures/"):
                lib.rename_loaded_asset(obj,path)
    t=must(path)
    tc=u.TextureCompressionSettings
    t.set_editor_property("compression_settings",dict(N=tc.TC_NORMALMAP,B=tc.TC_DEFAULT,R=tc.TC_MASKS)[kind])
    t.set_editor_property("srgb",kind=="B")
    t.set_editor_property("never_stream",False)
    t.set_editor_property("virtual_texture_streaming",False)
    t.set_editor_property("max_texture_size",1024 if key=="BladeR" else 2048)
    if key=="BedColor":
        t.set_editor_property("do_scale_mips_for_alpha_coverage",True)
        t.set_editor_property("alpha_coverage_thresholds",u.Vector4(0,0,0,.36))
    save(t)
    paths[key]=dict(path=path,source=str(filename))
receipt("texture_import",paths)
name="M_HM_A23_Autumn"
path=garden+"/Materials/"+name
clean(path)
if lib.does_asset_exist(path):
    m=must(path)
    m.modify()
    ed.delete_all_material_expressions(m)
else:m=tools.create_asset(name,garden+"/Materials",u.Material,u.MaterialFactoryNew())
m.set_editor_property("blend_mode",u.BlendMode.BLEND_MASKED)
m.set_editor_property("opacity_mask_clip_value",.36)
m.set_editor_property("two_sided",True)
m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_DEFAULT_LIT)
m.set_editor_property("used_with_instanced_static_meshes",True)
inputs={"UV":expression(m,u.MaterialExpressionTextureCoordinate,-970,-630),
        "Tag":expression(m,u.MaterialExpressionTextureCoordinate,-970,-470,coordinate_index=1),
        "Pigment":expression(m,u.MaterialExpressionTextureCoordinate,-970,-320,coordinate_index=2),
        "Rand":expression(m,u.MaterialExpressionPerInstanceRandom,-970,-185),
        "P":expression(m,u.MaterialExpressionWorldPosition,-970,-75),"Wet":wetness(m)}
for i,(key,(_,kind)) in enumerate(sources.items()):
    inputs[key]=tex(m,paths[key]["path"],kind,125*i+75)
code=(recipe/"autumn.ush").read_text(encoding='utf8')
colors=json.loads((src/"palette.json").read_text())
for i,row in enumerate([item['profile'] for item in colors['piles']]+[colors['source']]):
    code=code.replace("MEDIAN_"+str(i),"%.6f"%row['linear'][1])
c=expression(m,u.MaterialExpressionCustom,-390,-250,code=code,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
mp=u.MaterialProperty
pins={"return":mp.MP_BASE_COLOR,"OutNormal":mp.MP_NORMAL,"OutRough":mp.MP_ROUGHNESS,"OutSpec":mp.MP_SPECULAR,"OutAO":mp.MP_AMBIENT_OCCLUSION,"OutMask":mp.MP_OPACITY_MASK}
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
print("HM23 saved Autumn",path,flush=True)
kit=json.loads((src/"kit.json").read_text())
saved={}
for key,part in kit.items():
    clean(folder+"/"+part["name"])
    sm=import_piece(part["name"])
    sm.modify()
    ns=sm.get_editor_property('nanite_settings')
    ns.enabled=False
    sm.set_editor_property("nanite_settings",ns)
    sub.remove_collisions(sm)
    for i,fn in enumerate(part["lods"][1:],1):
        if sub.import_lod(sm,i,str(src/"Meshes"/fn))!=i:raise RuntimeError(fn)
    for j in range(len(sm.get_editor_property("static_materials"))):sm.set_material(j,m)
    sizes=[1.,.78,.44] if key=="entry" else [1.,.24,.105] if key.startswith("leaf_edge") else [1.,.126,.05]
    sub.set_lod_screen_sizes(sm,sizes)
    save(sm)
    saved[key]=sm.get_path_name().split('.')[0]
    receipt('meshes',saved)
    print("HM23 saved",key,saved[key],flush=True)
