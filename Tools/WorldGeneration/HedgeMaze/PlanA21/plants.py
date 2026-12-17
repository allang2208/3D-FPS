from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA21"
src=source/"PlanA21"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA21")
garden=hm+"/PlanA21"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA20"
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
folder=garden+"/Meshes"
lib.make_directory(folder)
lib.make_directory(garden+"/Materials")
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
matname="M_HM_A21_Hedera"
path=garden+"/Materials/"+matname
clean(path)
if lib.does_asset_exist(path):
    mat=must(path)
    mat.modify()
    ed.delete_all_material_expressions(mat)
else: mat=tools.create_asset(matname,garden+"/Materials",u.Material,u.MaterialFactoryNew())
mat.set_editor_property("blend_mode",u.BlendMode.BLEND_MASKED)
mat.set_editor_property("two_sided",True)
mat.set_editor_property("opacity_mask_clip_value",.335)
mat.set_editor_property("shading_model",u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
mat.set_editor_property("used_with_instanced_static_meshes",True)
inputs={"UV":expression(mat,u.MaterialExpressionTextureCoordinate,-920,-320),
        "Tag":expression(mat,u.MaterialExpressionTextureCoordinate,-920,-240,coordinate_index=1),
        "P":expression(mat,u.MaterialExpressionWorldPosition,-920,-120),"Wet":wetness(mat)}
for i,(name,kind) in enumerate([("BO","B"),("N","N"),("ORT","R")]):
    inputs["Leaf"+name]=tex(mat,hm+"/Textures/V10_HangingIvy/T_HM_V10_HangingIvy_"+name,kind,100*i)
inputs["Bark"]=tex(mat,hm+"/Textures/V11_NaturalBark/T_HM_V11_VineBark_BC","B",595)
c=expression(mat,u.MaterialExpressionCustom,-410,-90,code=(recipe/"hedera.ush").read_text(),output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
keys=["OutOpacity","OutNormal","OutRough","OutSpec","OutSSS","OutAO"]
outputs=[]
for key in keys:
    item=u.CustomOutput()
    item.set_editor_property('output_name',key)
    item.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3 if key in ("OutNormal","OutSSS") else u.CustomMaterialOutputType.CMOT_FLOAT1)
    outputs.append(item)
c.set_editor_property('additional_outputs',outputs)
connect_inputs(c,inputs)
mp=u.MaterialProperty
for pin,prop in zip(["return"]+keys,[mp.MP_BASE_COLOR,mp.MP_OPACITY_MASK,mp.MP_NORMAL,mp.MP_ROUGHNESS,mp.MP_SPECULAR,mp.MP_SUBSURFACE_COLOR,mp.MP_AMBIENT_OCCLUSION]):
    if not ed.connect_material_property(c,pin,prop): raise RuntimeError(pin)
ed.recompile_material(mat)
save(mat)
spec=json.loads((src/"kit.json").read_text())
targets={}
for key,piece in spec.items():
    path=folder+"/"+piece["name"]
    clean(path)
    obj=import_piece(piece["name"])
    obj.modify()
    obj.set_material(0,mat if key!="garden_drift" else must(path_for("Litter")))
    ns=obj.get_editor_property("nanite_settings")
    ns.enabled=False
    obj.set_editor_property("nanite_settings",ns)
    sub.remove_collisions(obj)
    lod(obj,key=="garden_drift")
    save(obj)
    targets[key]=path
    receipt("botanicals",targets)
    print("HM21 SAVED",path)
