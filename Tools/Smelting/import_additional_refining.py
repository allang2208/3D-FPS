"""Publish two pickup surfaces and the new Slate track brush. No change to SM_Ingot."""
from pathlib import Path
import json
import sys
import unreal as u

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root/"Tools/Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=True)
lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
folder = "/Game/Items/Smelting/Ingot"
ui = "/Game/ColdSteelUI/OutpostUpgrades"
brush = "sulfurmine_metals"
parent = "M_CastRefineryMetal"
surfaces = {
    "leadIngot": ((.185, .219, .320), .73, .56, .93),
    "tungstenIngot": ((.116, .119, .114), .94, .31, .21),
}
receipt = root/"Work/AdditionalRefining_20261231/import.json"
receipt.parent.mkdir(parents=True, exist_ok=True)
saved = []
def save(asset):
    if not asset or not lib.save_loaded_asset(asset, False):
        raise RuntimeError("Could not save "+str(asset))
    saved.append(asset.get_path_name())
    receipt.write_text(json.dumps(saved, indent=2), encoding="utf8")

def node(cls, x, y):
    return ed.create_material_expression(mat, cls, x, y)

def connect(a,b,pin):
    if not ed.connect_material_expressions(a,"",b,pin):
        raise RuntimeError("Cannot connect "+pin)

def output(a,pin,prop):
    if not ed.connect_material_property(a,pin,prop):
        raise RuntimeError("Cannot wire "+str(prop))

def scalar(name,value,y):
    a=node(u.MaterialExpressionScalarParameter,-820,y)
    a.set_editor_property("parameter_name",name)
    a.set_editor_property("default_value",value)
    return a

# No UVs on the old cast mesh. Object-space mill marks follow the bar in motion.
if not lib.does_asset_exist(folder+"/"+parent):
    mat=tools.create_asset(parent,folder,u.Material,u.MaterialFactoryNew())
    world=node(u.MaterialExpressionWorldPosition,-1100,-300)
    pos=node(u.MaterialExpressionTransformPosition,-810,-300)
    pos.set_editor_property("transform_source_type",u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    pos.set_editor_property("transform_type",u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    connect(world,pos,"")
    tint=node(u.MaterialExpressionVectorParameter,-810,-50)
    tint.set_editor_property("parameter_name","Tint")
    tint.set_editor_property("default_value",u.LinearColor(.18,.20,.25,1))
    inputs={"Coord":pos,"Alloy":tint,"Finish":scalar("Roughness",.45,175),"Oxide":scalar("Oxidation",.75,350)}
    custom=node(u.MaterialExpressionCustom,-395,0)
    custom.set_editor_property("desc","Cast grain, oxide bloom and fine directional scuffs")
    custom.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins=[]
    for key in inputs:
        ci=u.CustomInput()
        ci.set_editor_property("input_name",key)
        pins.append(ci)
    custom.set_editor_property("inputs",pins)
    out=u.CustomOutput()
    out.set_editor_property("output_name","Rough")
    out.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs",[out])
    custom.set_editor_property("code", """
float3 q = Coord.xyz;
float bloom = sin(dot(q,float3(.73,1.9,2.5)) + sin(q.y*3.2 + q.x*1.31)) * cos(q.x*1.12-q.z*2.1);
float grain = sin(dot(q,float3(8.5,19.3,11.7))) * sin(dot(q,float3(13.6,-11.4,14.4)));
float axis = dot(q,float3(.33,76.,53.)) + 1.7*sin(dot(q,float3(.5,19.,21.)));
float fine = 1.-smoothstep(.55,3.0,fwidth(axis));
float marks = fine * pow(saturate(.5+.5*sin(axis)),9.) * (.68+.32*bloom);
float pits = grain * (1.-smoothstep(.08,.29,length(fwidth(q))));
float aged = Oxide*(bloom*.135+pits*.105);
Rough = clamp(Finish + aged*.78 + .045*pits - marks*.145, .16, .81);
return Alloy.rgb * (1. + aged + .065*pits + marks*.31) + marks*.035;
""")
    for name,src in inputs.items():
        connect(src,custom,name)
    output(custom,"",u.MaterialProperty.MP_BASE_COLOR)
    output(custom,"Rough",u.MaterialProperty.MP_ROUGHNESS)
    output(scalar("Metallic",.85,540),"",u.MaterialProperty.MP_METALLIC)
    ed.layout_material_expressions(mat)
    mat.set_editor_property("used_with_nanite",True)
    ed.recompile_material(mat)
    save(mat)
else:
    mat=lib.load_asset(folder+"/"+parent)
    if not mat.get_editor_property("used_with_nanite"):
        mat.set_editor_property("used_with_nanite",True)
        ed.recompile_material(mat)
        save(mat)
for key,(color,metal,rough,oxide) in surfaces.items():
    name="MI_"+key
    if lib.does_asset_exist(folder+"/"+name):
        continue
    mi=tools.create_asset(name,folder,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    ed.set_material_instance_parent(mi,mat)
    ed.set_material_instance_vector_parameter_value(mi,"Tint",u.LinearColor(*color,1))
    for field,value in [("Metallic",metal),("Roughness",rough),("Oxidation",oxide)]:
        ed.set_material_instance_scalar_parameter_value(mi,field,value)
    ed.update_material_instance(mi)
    save(mi)
if not lib.does_asset_exist(ui+"/"+brush):
    task=u.AssetImportTask()
    for k,v in dict(filename=str(root/"Content/ColdSteelUI/OutpostUpgrades"/(brush+".png")),
                    destination_path=ui,destination_name=brush,automated=True,replace_existing=False,save=False).items():
        task.set_editor_property(k,v)
    tools.import_asset_tasks([task])
    tex=lib.load_asset(ui+"/"+brush)
    tex.set_editor_property("lod_group",u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("mip_gen_settings",u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("srgb",True)
    tex.set_editor_property("never_stream",True)
    save(tex)
u.log("Refinery outputs "+str(saved))
