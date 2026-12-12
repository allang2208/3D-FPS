"""Import the V9 gate veil, its linear flow field, and the faceted impact motes."""
from pathlib import Path
import json
import unreal as u
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mine_render_policy as render_policy

project=Path(__file__).resolve().parents[3]
art=(project/"Content").resolve().parent/"ArtProduction"
src=art/"SourceAssets/Monsters/MagicCrystalObelisk/GateVeilV9_20261212"
out=art/"MagicCrystalObelisk/GateVeilV9_20261212"
out.mkdir(exist_ok=True,parents=True)
root="/Game/Monsters/MineZombies/MagicCrystalObelisk"
folder=root+"/GateVeilV9"
lib,ed=u.EditorAssetLibrary,u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
saved={}
for sub in ["Textures","Materials","Meshes"]:lib.make_directory(folder+"/"+sub)

def save(obj):
    if not lib.save_loaded_asset(obj,False):raise RuntimeError(obj.get_path_name())
    saved[obj.get_name()]=obj.get_path_name()
    u.log("MCO_VEIL_SAVED "+obj.get_path_name())

def ingest(name,kind,ext):
    task=u.AssetImportTask()
    task.filename=str(src/(name+ext))
    task.destination_path=folder+"/"+kind
    task.destination_name=name
    task.automated=True
    task.replace_existing=True
    task.save=False
    if kind=="Meshes":
        opt=u.FbxImportUI()
        opt.automated_import_should_detect_type=False
        opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_as_skeletal=False
        opt.import_mesh=True
        opt.import_textures=False
        opt.import_materials=False
        opt.import_animations=False
        sd=opt.static_mesh_import_data
        sd.combine_meshes=True
        sd.convert_scene=True
        sd.convert_scene_unit=False
        sd.auto_generate_collision=False
        sd.generate_lightmap_u_vs=False
        sd.build_nanite=False
        sd.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sd.vertex_color_import_option=u.VertexColorImportOption.REPLACE
        task.options=opt
    tools.import_asset_tasks([task])
    obj=lib.load_asset(task.destination_path+"/"+name)
    if not obj:raise RuntimeError(name)
    return obj

field=ingest("T_MCO_GateFlow","Textures",".tga")
field.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_MASKS)
field.set_editor_property("srgb",False)
field.set_editor_property("address_x",u.TextureAddress.TA_WRAP)
field.set_editor_property("address_y",u.TextureAddress.TA_WRAP)
save(field)

# Colours are linear. Ray coordinates are measured from the caster, never
# stretched to the current endpoint. Two advected fields give the moving veil
# a different cadence from the stable chipped quartz lattice.
membrane="""
float3 rel = PosWS-CenterWS;
float span = GateAxis.z;
float x = clamp(dot(rel.xy,GateAxis.xy)+span*.5,0.,span);
float h = rel.z+135.;
float t = GatePhase.x;
float active = GatePhase.z;
float hand = GateStop.z;
float along = span-x;
float2 p = float2(x,h);
float4 large = Texture2DSample(FieldTex,FieldTexSampler,p/float2(680.,420.)+float2(-.074*t,-.051*t));
float2 warp = large.rg-.5;
float4 detail = Texture2DSample(FieldTex,FieldTexSampler,(p+48.*warp)/float2(129.,294.)+float2(.039*t,-.175*t));
float2 fil = (p+float2(46.,12.)*warp+6.*(detail.gr-.5))/float2(423.,586.);
float4 glass = Texture2DSample(FieldTex,FieldTexSampler,fil+float2(-.082*t,.026*t));
float3 mineral = Texture2DSample(StoneTex,StoneTexSampler,(p+warp*18.)/341.).rgb;
float hue = saturate(.32*large.a+.3*glass.a+mineral.b*1.35);
float fault = saturate(dot(mineral,float3(.28,.68,.19))*3.5);
float wind = x*.03-h*.009-t*5.4+warp.r*2.25;
float glint = pow(saturate(.5+.5*cos(wind)),5.);
float facet = saturate(glass.b*(.12+1.23*glint)+fault*.63);
float flicker = smoothstep(.46,.76,detail.g+.22*warp.g);
float vertical = pow(saturate(detail.r*1.16),4.)*(.38+.62*large.g);
float cut = clamp(h+warp.r*39.+detail.r*8.,-90.,360.);
float profile = (1.-smoothstep(275.,359.,cut))*smoothstep(-85.,-27.,cut);
float root = exp2(-abs(cut-17.)*.031);
float crest = exp2(-abs(cut-325.)*.045);
float heave = 122.+31.*sin(.009*x-t*2.1)+62.*warp.g+16.*(detail.r-.5);
float phase = h-heave;
float ribbon = exp2(-.005*phase*phase);
float ember = exp2(-.25*phase*phase)*(.25+.75*glint);
float swell = pow(saturate(.5+.5*cos(x*.017-4.8*t+warp.r*1.72)),8.);
float impact = GateStop.x*exp2(-along*.048);
float contact = impact*exp2(-abs(h-GateStop.y)*.018);
float impactArc = GateStop.x*exp2(-.12*abs(along-3.-9.*detail.g));
float groundArc = exp2(-.072*abs(h-14.-12.*warp.r));
float curtain = saturate(.15+.35*hue+.28*flicker+.21*vertical+.20*swell);
float3 deep = float3(.002,.035,.185);
float3 blue = float3(.014,.28,1.56);
float3 ice = float3(.12,1.05,2.78);
float3 shine = float3(.78,2.42,3.97);
float3 light = lerp(deep,blue,curtain)*(.46+.58*active);
light += blue*(.46*ribbon+.33*glint+.65*vertical+.55*root+.44*crest);
light += ice*(facet*(.32+.68*glint)+.47*groundArc+.70*impact+.45*impactArc);
light += shine*(ember+.31*facet*glint+contact*(.6+1.35*flicker));
float density = saturate(.124+.26*curtain+.20*ribbon+.28*facet+.29*vertical+.24*root+.27*crest);
density = density*profile*(.47+.53*active) + profile*(.32*impact+.5*impactArc+.31*ember);
float swept = saturate(.5+.5*sin(.071*x-7.6*t+hand*.017*h));
float3 ridge = lerp(blue,shine,saturate(.15+.49*Tint.b+.35*pow(swept,4.)));
float isRim = step(.5,Tint.r);
light = lerp(light,ridge*(.86+.29*active+.7*impact),isRim);
density = lerp(density,.89,isRim);
float feather = smoothstep(0.,5.,along)*smoothstep(3.,55.,x);
float camera = smoothstep(4.,85.,DepthCM);
return float4(light*clamp(InvExposure.x,.34,3.1), saturate(density)*feather*camera*GatePhase.y);
"""
mote="""
float f = abs(dot(normalize(NormalWS),normalize(ViewDir)));
float edge = pow(1.-saturate(f),2.);
float glint = pow(saturate(.5+.5*sin(dot(NormalWS,float3(17.,28.,43.)))),6.);
float3 c = lerp(float3(.008,.104,.56),float3(.04,.76,2.87),saturate(Tint.r*.82+edge));
c += float3(.82,1.75,2.74)*(glint*.74+edge*.39);
return c * clamp(InvExposure.x,.35,2.8) * smoothstep(8.,98.,DepthCM);
"""

def material(name,wall):
    path=folder+"/Materials/"+name
    mat=lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name,folder+"/Materials",u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode",u.BlendMode.BLEND_TRANSLUCENT if wall else u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("two_sided",True)
    if not wall:ed.set_material_usage(mat,u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    def node(cls,x,y,**props):
        n=ed.create_material_expression(mat,cls,x,y)
        for key,value in props.items():n.set_editor_property(key,value)
        return n
    def link(a,b,pin):
        if not ed.connect_material_expressions(a,"",b,pin):raise RuntimeError(str(pin))
    def prop(n,pin):
        if not ed.connect_material_property(n,"",getattr(u.MaterialProperty,"MP_"+pin)):raise RuntimeError(pin)
    ins=dict(DepthCM=node(u.MaterialExpressionPixelDepth,-1240,500),
             InvExposure=node(u.MaterialExpressionEyeAdaptationInverse,-1240,655),
             Tint=node(u.MaterialExpressionVertexColor,-1240,355))
    link(node(u.MaterialExpressionConstant3Vector,-1530,655,constant=u.LinearColor(1.,1.,1.,1.)),ins['InvExposure'],"LightValueInput")
    if wall:
        ins.update(PosWS=node(u.MaterialExpressionWorldPosition,-1240,-390),
                   CenterWS=node(u.MaterialExpressionObjectPositionWS,-1240,-550),
                   FieldTex=node(u.MaterialExpressionTextureObject,-1555,-73,texture=field,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS),
                   StoneTex=node(u.MaterialExpressionTextureObject,-1555,-413,texture=lib.load_asset(root+"/Textures/T_MCO_Sapphire_BC"),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR))
        for i,(key,v) in enumerate([("GateAxis",(1,0,100)),("GatePhase",(0,1,1)),("GateStop",(0,120,1))]):
            ins[key]=node(u.MaterialExpressionVectorParameter,-1045,-250+190*i,parameter_name=key,default_value=u.LinearColor(*v,1.))
    else:
        ins.update(ViewDir=node(u.MaterialExpressionCameraVectorWS,-1240,0),NormalWS=node(u.MaterialExpressionPixelNormalWS,-1240,180))
    n=node(u.MaterialExpressionCustom,-674,-165,code=membrane if wall else mote,desc=name,
           output_type=u.CustomMaterialOutputType.CMOT_FLOAT4 if wall else u.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs=[]
    for key in ins:
        item=u.CustomInput();item.set_editor_property("input_name",key);inputs.append(item)
    n.set_editor_property("inputs",inputs)
    for key,source in ins.items():link(source,n,key)
    if wall:
        rgb=node(u.MaterialExpressionComponentMask,-298,-228,r=True,g=True,b=True,a=False)
        alpha=node(u.MaterialExpressionComponentMask,-345,56,r=False,g=False,b=False,a=True)
        link(n,rgb,"");link(n,alpha,"")
        fade=node(u.MaterialExpressionDepthFade,-171,66,fade_distance_default=8.)
        link(alpha,fade,str(ed.get_material_expression_input_names(fade)[0]))
        prop(rgb,"EMISSIVE_COLOR");prop(fade,"OPACITY")
    else:
        prop(n,"EMISSIVE_COLOR")
        prop(node(u.MaterialExpressionConstant,-305,320,r=.78),"OPACITY")
    ed.recompile_material(mat)
    save(mat)
    return mat

for suffix in ("GateVeil","GateSpall"):
    mat=material("M_MCO_"+suffix,suffix=="GateVeil")
    mesh=ingest("SM_MCO_"+suffix,"Meshes",".fbx")
    mesh.set_material(0,mat)
    if suffix=="GateVeil":render_policy.reduce_detail(mesh)
    save(mesh)
(out/"assets.json").write_text(json.dumps(saved,indent=2),encoding="utf-8")
