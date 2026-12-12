"""UE 5.8 commandlet: import only the V4 obelisk packages. No level edits."""
from pathlib import Path
import unreal as u
import json
import os

project = Path(__file__).resolve().parents[3]
art = (project/"Content").resolve().parent/"ArtProduction"
src = art/"SourceAssets/Monsters/MagicCrystalObelisk"
fbx = src/"UE5_V4_20261212/FBX"
out = art/"MagicCrystalObelisk/UE5_V4_20261212"
out.mkdir(parents=True, exist_ok=True)
root = "/Game/Monsters/MineZombies/MagicCrystalObelisk"
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
smtools = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.StaticMeshEditorSubsystem()
for sub in ["Textures","Materials","Meshes"]:
    lib.make_directory(root+"/"+sub)
receipt = {"textures":{}, "materials":{}, "meshes":{}}
manifest = json.loads((fbx/"meshes.json").read_text(encoding="utf-8"))
stage = os.environ.get("MCO_STAGE","all")
def save(obj):
    if not lib.save_loaded_asset(obj,False):
        raise RuntimeError("Save failed "+obj.get_path_name())
    return obj.get_path_name()

def task_for(file,folder,name):
    t=u.AssetImportTask()
    t.filename=str(file)
    t.destination_path=root+"/"+folder
    t.destination_name=name
    t.automated=True
    t.replace_existing=True
    t.save=False
    return t

textures={}
for png in sorted((src/"GhostV3_20261212/Textures").glob("T_Obelisk_*.png")):
    key=png.stem.removeprefix("T_Obelisk_")
    name="T_MCO_"+key
    package=root+"/Textures/"+name
    if stage=="all" or not lib.does_asset_exist(package):
        tools.import_asset_tasks([task_for(png,"Textures",name)])
        obj=lib.load_asset(package)
        is_normal=key.endswith("_NormalGL")
        obj.set_editor_property("srgb",not (is_normal or key.endswith("ORM")))
        obj.set_editor_property("never_stream",False)
        if is_normal:
            obj.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_NORMALMAP)
            obj.set_editor_property("flip_green_channel",True)
        if key.endswith("ORM"):
            obj.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_MASKS)
        if key.startswith(("Vortex","Veil")):
            obj.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_DEFAULT)
            obj.set_editor_property("address_x",u.TextureAddress.TA_CLAMP)
            obj.set_editor_property("address_y",u.TextureAddress.TA_CLAMP)
        save(obj)
    # Some blue mist maps are automatically classified as normals by Interchange.
    # Set the final colour space after compression and use its actual sampler type.
    textures[key]=lib.load_asset(package)
    if key.startswith(("Veil_","Vortex")) and not textures[key].get_editor_property("srgb"):
        textures[key].set_editor_property("compression_settings",u.TextureCompressionSettings.TC_DEFAULT)
        textures[key].set_editor_property("srgb",True)
        save(textures[key])
    receipt["textures"][key]=textures[key].get_path_name()

def node(cls,x,y,**params):
    n=ed.create_material_expression(mat,cls,x,y)
    for k,v in params.items():n.set_editor_property(k,v)
    return n
def bind(a,b,dest,pin=""):
    if not ed.connect_material_expressions(a,pin,b,dest):raise ValueError((a,pin,dest))
def prop(n,key,pin=""):
    if not ed.connect_material_property(n,pin,getattr(u.MaterialProperty,"MP_"+key)):raise ValueError((n,pin,key))
def rgb(c,x=-445,y=-45):
    return node(u.MaterialExpressionConstant3Vector,x,y,constant=u.LinearColor(*c,1.))
def scalar(v,x=-425,y=0):
    return node(u.MaterialExpressionConstant,x,y,r=float(v))
def sample(key,x,y,kind="COLOR"):
    return node(u.MaterialExpressionTextureSample,x,y,texture=textures[key],
                sampler_type=getattr(u.MaterialSamplerType,"SAMPLERTYPE_"+kind))

def custom(code,pairs,dim=3,x=-300,y=-80):
    n=node(u.MaterialExpressionCustom,x,y,desc="White Cliffs | "+slot,code=code,
           output_type=getattr(u.CustomMaterialOutputType,"CMOT_FLOAT"+str(dim)))
    args=[]
    for k in pairs:
        v=u.CustomInput()
        v.set_editor_property("input_name",k)
        args.append(v)
    n.set_editor_property("inputs",args)
    for k,(src,pin) in pairs.items(): bind(src,n,k,pin)
    return n

def surface(tex,window=False):
    vc=node(u.MaterialExpressionVertexColor,-1060,-175)
    bc=sample(tex+"_BC",-1060,-435)
    if window:
        f=node(u.MaterialExpressionFresnel,-1050,200,exponent=3.,base_reflect_fraction=.03)
        prop(custom("return C*V*(.78+.58*smoothstep(.69,.99,A)) + F*float3(.055,.115,.2);",
                    {"C":(bc,"RGB"),"V":(vc,""),"F":(f,""),"A":(vc,"A")}),"EMISSIVE_COLOR")
        prop(custom("return saturate(A*.84+.19*F+.18*smoothstep(.69,.99,A));",{"A":(vc,"A"),"F":(f,"")},1,y=180),"OPACITY")
        return
    nm=sample(tex+"_NormalGL",-890,166,"NORMAL")
    orm=sample(tex+"_ORM",-865,450,"MASKS")
    mult=node(u.MaterialExpressionMultiply,-360,-282)
    bind(bc,mult,"A","RGB");bind(vc,mult,"B")
    prop(mult,"BASE_COLOR")
    prop(nm,"NORMAL","RGB")
    prop(orm,"AMBIENT_OCCLUSION","R");prop(orm,"METALLIC","B")
    if tex=="Sapphire":
        prop(custom("return max(.31,R);",{"R":(orm,"G")},1,x=-391,y=551),"ROUGHNESS")
        prop(scalar(.26,y=680),"SPECULAR")
    else:prop(orm,"ROUGHNESS","G")
    if tex=="Sapphire":
        prop(custom("return C*0.078;",{"C":(mult,"")},x=-122,y=-480),"EMISSIVE_COLOR")

def spectral():
    vc=node(u.MaterialExpressionVertexColor,-900,-225)
    f=node(u.MaterialExpressionFresnel,-900,200,exponent=2.15,base_reflect_fraction=.022)
    factor={"M_Miner_TidalGlass":"(.67+1.65*F)","M_Miner_HelmetPatina":"(.24+.54*F)",
            "M_Phantom_Rim":"(.67+.65*F)","M_CatEye":"(2.15+.45*F)"}[slot]
    tint="pow(saturate(V),1.72)*float3(.82,1.,1.14)" if slot=="M_Miner_TidalGlass" else "V"
    prop(custom("return "+tint+"*"+factor+";",{"V":(vc,""),"F":(f,"")}),"EMISSIVE_COLOR")
    if slot not in ("M_CatEye","M_Miner_HelmetPatina"):
        prop(vc,"OPACITY","A")

def animated(eye):
    uv=node(u.MaterialExpressionTextureCoordinate,-1420,-216)
    tm=node(u.MaterialExpressionTime,-1420,64)
    if eye:
        code="""float a=T*0.29; float2 q=UV-.5;
return float2(cos(a)*q.x+sin(a)*q.y,-sin(a)*q.x+cos(a)*q.y)+.5;"""
        tex="Vortex_EM"
        strength=1.94
    else:
        phase=float(slot[-1])*2.15
        code=f"""float a=T*.77+{phase:.2f};
return UV+float2(.035*sin(13*UV.y+a)+.009*cos(18*UV.x-1.64*a),.018*cos(a+UV.x*7))*sin(3.14159265*UV.y);"""
        tex="Veil_"+slot[-1]+"_RGBA"
        strength=.61
    motion=custom(code,{"UV":(uv,""),"T":(tm,"")},2,-1150,-117)
    sm=sample(tex,-800,-117,"COLOR" if textures[tex].get_editor_property("srgb") else "LINEAR_COLOR")
    bind(motion,sm,"UVs")
    prop(custom(f"return C*{strength:.3f};",{"C":(sm,"RGB")}),"EMISSIVE_COLOR")
    prop(sm,"OPACITY","A")

plain={
 "M_Cold_Fault":((.006,.012,.027),.68,.06),
 "M_Chipped_SilverEdge":((.098,.181,.317),.37,.19),
 "M_Eclipse_Absolute":((.0001,.0003,.001),.97,.0),
 "M_Socket_Depth":((.004,.011,.026),.75,.0)}
lit={"M_Miner_CapTrim":(.042,.117,.22),"M_Miner_Optic":(.07,.28,.52),"M_Iris_Embers":(.55,1.48,2.57)}
mats={}
for slot in sorted({s for row in manifest.values() for s in row["slots"]}):
    name='M_MCO_'+slot[2:]
    package=root+"/Materials/"+name
    mat=lib.load_asset(package) if lib.does_asset_exist(package) else tools.create_asset(name,root+"/Materials",u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(mat)
    opaque=slot in plain or slot in ("M_Deep_Sapphire","M_Obelisk_Basalt")
    trans=not opaque and slot not in lit and slot not in ("M_CatEye","M_Miner_HelmetPatina")
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT if trans else u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property('two_sided',slot=='M_Deep_Sapphire' or
                            (trans and slot not in ('M_Miner_TidalGlass','M_Miner_HelmetPatina','M_Sapphire_SoulWindow')))
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT if opaque else u.MaterialShadingModel.MSM_UNLIT)
    if slot in ('M_Deep_Sapphire','M_Obelisk_Basalt','M_Sapphire_SoulWindow'):
        surface("Shale" if slot=="M_Obelisk_Basalt" else "Sapphire",slot=="M_Sapphire_SoulWindow")
    elif slot in plain:
        color,rough,metal=plain[slot]
        prop(rgb(color),"BASE_COLOR")
        prop(scalar(rough,y=120),"ROUGHNESS")
        prop(scalar(metal,y=250),"METALLIC")
        if slot=='M_Eclipse_Absolute':prop(scalar(.004,y=380),"SPECULAR")
    elif slot in lit:prop(rgb(lit[slot]),"EMISSIVE_COLOR")
    elif slot.startswith(('M_Wraith_Mist','M_Iris_PhaseDust')):animated(slot=='M_Iris_PhaseDust')
    else:spectral()
    if slot in ("M_Obelisk_Basalt","M_Chipped_SilverEdge","M_Eclipse_Absolute","M_Cold_Fault"):
        mat.set_editor_property("used_with_nanite",True)
    error=ed.recompile_material(mat)
    if error:raise RuntimeError(f"{slot}: {error}")
    mats[slot]=mat
    receipt['materials'][slot]=save(mat)
    u.log("MCO_MAT "+name)

for role,row in manifest.items():
    name="SM_MCO_"+role
    package=root+"/Meshes/"+name
    if stage!="material" or not lib.does_asset_exist(package):
        task=task_for(fbx/row["lods"][0]['file'],"Meshes",name)
        opts=u.FbxImportUI()
        opts.automated_import_should_detect_type=False
        opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_as_skeletal=False
        opts.import_mesh=True
        opts.import_textures=False
        opts.import_materials=False
        opts.import_animations=False
        sd=opts.static_mesh_import_data
        sd.combine_meshes=True
        sd.convert_scene=True
        sd.convert_scene_unit=False
        sd.auto_generate_collision=False
        sd.generate_lightmap_u_vs=False
        sd.build_nanite=False
        sd.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sd.vertex_color_import_option=u.VertexColorImportOption.REPLACE
        task.options=opts
        tools.import_asset_tasks([task])
        sm=lib.load_asset(package)
        if not isinstance(sm,u.StaticMesh):raise RuntimeError(f"Missing {name}")
        for j,desc in enumerate(row["lods"][1:],1):
            if smtools.import_lod(sm,j,str(fbx/desc["file"]))<0:raise RuntimeError(f"{name} LOD{j}")
        smtools.remove_collisions(sm)
    sm=lib.load_asset(package)
    bound=[]
    for idx,entry in enumerate(sm.static_materials):
        label=str(entry.material_slot_name).split('.')[0]
        key=next((s for s in row['slots'] if s.lower()==label.lower() or s.lower() in label.lower()),None)
        if key is None: raise RuntimeError(f"{role}: unmapped material {label}")
        sm.set_material(idx,mats[key])
        bound.append(key)
    bb=sm.get_bounding_box()
    receipt["meshes"][role]={"path":save(sm),"slots":bound,"lods":smtools.get_lod_count(sm),"min":[bb.min.x,bb.min.y,bb.min.z],"max":[bb.max.x,bb.max.y,bb.max.z]}
    u.log("MCO_MESH "+json.dumps(receipt["meshes"][role]))
(out/"import.json").write_text(json.dumps(receipt,indent=2),encoding='utf8')
u.log('MCO_SAVED '+str(out/"import.json"))
