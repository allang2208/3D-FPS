"""Build only the shock-ring variant of V5's deep sapphire. No map or V5 writes."""
from pathlib import Path
import json
import unreal as u

project = Path(__file__).resolve().parents[3]
out = (project/"Content").resolve().parent/"ArtProduction/MagicCrystalObelisk/ShockRingV7_20261212"
out.mkdir(parents=True, exist_ok=True)
root = "/Game/Monsters/MineZombies/MagicCrystalObelisk"
folder = root+"/ShockRingV7/Materials"
name = "M_MCO_ShockSapphire"
lib,ed = u.EditorAssetLibrary,u.MaterialEditingLibrary
lib.make_directory(folder)
path = folder+"/"+name
tools = u.AssetToolsHelpers.get_asset_tools()
mat = lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
ed.delete_all_material_expressions(mat)
mat.set_editor_property("blend_mode",u.BlendMode.BLEND_OPAQUE)
mat.set_editor_property("shading_model",u.MaterialShadingModel.MSM_DEFAULT_LIT)
mat.set_editor_property("two_sided",True)

def node(cls,x,y,**props):
    n=ed.create_material_expression(mat,cls,x,y)
    for k,v in props.items():n.set_editor_property(k,v)
    return n

def connect(n,channel,pin=""):
    if not ed.connect_material_property(n,pin,getattr(u.MaterialProperty,"MP_"+channel)):
        raise RuntimeError(channel)

def expr(code,pairs,x,y):
    n=node(u.MaterialExpressionCustom,x,y,code=code,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs=[]
    for key in pairs:
        arg=u.CustomInput()
        arg.set_editor_property("input_name",key)
        inputs.append(arg)
    n.set_editor_property("inputs",inputs)
    for key,(source,pin) in pairs.items():
        if not ed.connect_material_expressions(source,pin,n,key):raise RuntimeError(key)
    return n

def sample(suffix,y,kind):
    tex=lib.load_asset(root+"/Textures/T_MCO_Sapphire_"+suffix)
    return node(u.MaterialExpressionTextureSample,-1430,y,texture=tex,
                sampler_type=getattr(u.MaterialSamplerType,"SAMPLERTYPE_"+kind))

bc=sample("BC",-260,"COLOR")
nm=sample("NormalGL",90,"NORMAL")
orm=sample("ORM",450,"MASKS")
# Keep V5's exact idle response. Do not replace the eye, stone, or black pupil.
blue=expr("""float stone = saturate(dot(Albedo, float3(0.18,0.55,0.27))*4.8);
return lerp(float3(.0025,.007,.023), float3(.014,.052,.153), pow(stone,.79));""",
          {"Albedo":(bc,"RGB")},-922,-260)
power=node(u.MaterialExpressionScalarParameter,-921,-580,parameter_name="SlamCharge",default_value=0.)
rim=node(u.MaterialExpressionFresnel,-925,-765,exponent=3.,base_reflect_fraction=.015)
em=expr("""float depth = saturate((Blue.b-.023)/.13);
float3 inner = lerp(float3(.008,.38,2.8),float3(.075,1.56,6.4),depth);
float3 edges = float3(.20,1.4,2.2)*Rim;
return Blue*.115 + (inner + edges)*Power;""",
        {"Blue":(blue,""),"Power":(power,""),"Rim":(rim,"")},-425,-415)
connect(blue,"BASE_COLOR")
connect(em,"EMISSIVE_COLOR")
connect(orm,"AMBIENT_OCCLUSION","R")
connect(nm,"NORMAL","RGB")
connect(node(u.MaterialExpressionConstant,-320,145,r=.425),"ROUGHNESS")
connect(node(u.MaterialExpressionConstant,-320,270,r=.185),"SPECULAR")
mat.set_editor_property("used_with_nanite",True)
ed.recompile_material(mat)
if not lib.save_loaded_asset(mat,False):raise RuntimeError(path)
(out/"material.json").write_text(json.dumps(dict(material=mat.get_path_name(),parameter="SlamCharge",
       source=root+"/CombatV5/Materials/M_MCO_DeepNavy"),indent=2),encoding="utf8")
u.log("MCO_SHOCK_SAVED "+mat.get_path_name())
