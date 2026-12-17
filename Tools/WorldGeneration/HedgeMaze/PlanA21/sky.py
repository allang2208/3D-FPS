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

folder=garden+"/Textures"
lib.make_directory(folder)
texname="T_HM_A21_CirrusField"
path=folder+"/"+texname
clean(path)
if not lib.does_asset_exist(path):
    t=u.AssetImportTask()
    t.filename=str(src/(texname+".png"))
    t.destination_path=folder
    t.destination_name=texname
    t.automated=True
    t.save=False
    t.factory=u.TextureFactory()
    tools.import_asset_tasks([t])
    x=must(path)
    x.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_MASKS)
    x.set_editor_property("srgb",False)
    x.set_editor_property("never_stream",False)
    x.set_editor_property("virtual_texture_streaming",False)
    save(x)
name="M_HM_A21_CloudVeil"
target=garden+"/Materials/"+name
clean(target)
if lib.does_asset_exist(target):
    m=must(target)
    m.modify()
    ed.delete_all_material_expressions(m)
else:
    m=tools.create_asset(name,garden+"/Materials",u.Material,u.MaterialFactoryNew())
m.set_editor_property("blend_mode",u.BlendMode.BLEND_TRANSLUCENT)
m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property("two_sided",True)
m.set_editor_property("use_translucency_vertex_fog",False)
pins={"SkyView":expression(m,u.MaterialExpressionCameraVectorWS,-1100,-270),
      "Sun":expression(m,u.MaterialExpressionSkyAtmosphereLightDirection,-1100,-120,light_index=0),
      "Moon":expression(m,u.MaterialExpressionSkyAtmosphereLightDirection,-1100,40,light_index=1),
      "Seconds":expression(m,u.MaterialExpressionTime,-1100,215),
      "Field":tex(m,path,"R",365),
      "Cloudiness":expression(m,u.MaterialExpressionCollectionParameter,-1100,560,
        collection=must("/Game/Weather/Materials/MPC_FPS_Weather"),parameter_name="WeatherCloudiness")}
c=expression(m,u.MaterialExpressionCustom,-340,-160,code=(recipe/"veil.ush").read_text(encoding='utf8'),output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
op=u.CustomOutput()
op.set_editor_property("output_name","Opacity")
op.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT1)
c.set_editor_property("additional_outputs",[op])
connect_inputs(c,pins)
if not ed.connect_material_property(c,"return",u.MaterialProperty.MP_EMISSIVE_COLOR): raise RuntimeError("Sky color")
if not ed.connect_material_property(c,"Opacity",u.MaterialProperty.MP_OPACITY): raise RuntimeError("Sky density")
ed.recompile_material(m)
save(m)
receipt("cloud",dict(material=target,field=path))
print("HM21 SKY",target)
