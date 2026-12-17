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

lib.make_directory(garden+"/Materials")
def plant_shader(fall):
    name="M_HM_A22_" + ("Windfall" if fall else "Ivy")
    path=garden+"/Materials/"+name
    clean(path)
    if lib.does_asset_exist(path):
        m=must(path)
        m.modify()
        ed.delete_all_material_expressions(m)
    else:m=tools.create_asset(name,garden+"/Materials",u.Material,u.MaterialFactoryNew())
    # Geometric silhouettes keep the petiole and blade intact under minification.
    m.set_editor_property("blend_mode",u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("two_sided",True)
    m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property("used_with_instanced_static_meshes",True)
    pos=expression(m,u.MaterialExpressionWorldPosition,-1290,-150)
    flex=expression(m,u.MaterialExpressionTextureCoordinate,-1290,710,coordinate_index=2)
    inputs={"UV":expression(m,u.MaterialExpressionTextureCoordinate,-950,-450),
            "Tag":expression(m,u.MaterialExpressionTextureCoordinate,-950,-305,coordinate_index=1),
            "P":pos,"Wet":wetness(m)}
    for i,(ch,kind) in enumerate([("BO","B"),("N","N"),("ORT","R")]):
        inputs["Leaf"+ch]=tex(m,hm+"/Textures/V10_HangingIvy/T_HM_V10_HangingIvy_"+ch,kind,105*i)
    inputs["Bark"]=tex(m,hm+"/Textures/V11_NaturalBark/T_HM_V11_VineBark_BC","B",615)
    code=(recipe/"tissue.ush").read_text(encoding="utf8").replace("LEAF_FALL",str(int(fall)))
    c=expression(m,u.MaterialExpressionCustom,-403,-165,code=code,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    keys=["OutNormal","OutRough","OutSpec","OutSSS","OutAO"]
    outputs=[]
    for k in keys:
        item=u.CustomOutput()
        item.set_editor_property("output_name",k)
        item.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3 if k in ("OutNormal","OutSSS") else u.CustomMaterialOutputType.CMOT_FLOAT1)
        outputs.append(item)
    c.set_editor_property("additional_outputs",outputs)
    connect_inputs(c,inputs)
    mp=u.MaterialProperty
    for pin,prop in zip(["return"]+keys,[mp.MP_BASE_COLOR,mp.MP_NORMAL,mp.MP_ROUGHNESS,mp.MP_SPECULAR,mp.MP_SUBSURFACE_COLOR,mp.MP_AMBIENT_OCCLUSION]):
        if not ed.connect_material_property(c,pin,prop): raise RuntimeError(pin)
    w=expression(m,u.MaterialExpressionCustom,-405,645,code=(recipe/("drift.ush" if fall else "wind.ush")).read_text(encoding="utf8"),output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins={"Pos":pos,"Clock":expression(m,u.MaterialExpressionTime,-920,945)}
    if fall:
        pins.update(LocalPoint=expression(m,u.MaterialExpressionPreSkinnedPosition,-920,1080),
                    Seed=expression(m,u.MaterialExpressionPerInstanceRandom,-920,1250))
    else:pins["Flex"]=flex
    connect_inputs(w,pins)
    if not ed.connect_material_property(w,"",mp.MP_WORLD_POSITION_OFFSET):raise RuntimeError('wind')
    ed.recompile_material(m)
    save(m)
    return m
living=plant_shader(False)
falling=plant_shader(True)
print("HM22 organic materials saved",living.get_path_name(),falling.get_path_name())
