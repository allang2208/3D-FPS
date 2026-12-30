"""Create only the new Pulse-18 assets in the live project. Invoke-UEPython owns the whole session."""
from pathlib import Path
import sys,json,os
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parents[2]/'Build')]
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
from paths import DEST,PREV
import unreal as u
PKG_ROOT='/Game/Weapons/G18/Pulse18_20261229'
PKG_MAT=PKG_ROOT+'/Materials'
PKG_TEX=PKG_ROOT+'/Textures'
ICON='/Game/ColdSteelData/AttachmentIcons20260913'
E=u.EditorAssetLibrary
AT=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
SK=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
hosts=json.loads((DEST/'LiveHands/donors.json').read_text())
rigs=json.loads((DEST/'rigs.json').read_text())
icons=sorted((DEST/'Icons').rglob('*.png'))
manifest=json.loads((DEST/'Optic/manifest.json').read_text())
receipt={'ticket':os.environ['FPSGAME_QUEUE_BATCH'],'saved':[],'rigs':{},'optic':{}}
def save(obj):
    if not E.save_loaded_asset(obj,False):raise RuntimeError('save '+obj.get_path_name())
    receipt['saved'].append(obj.get_path_name())
    (DEST/'ue_saved.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
def load(p):
    obj=u.load_asset(p)
    if not obj:raise RuntimeError('Missing dependency '+p)
    return obj
def fresh(p):
    if E.does_asset_exist(p):raise RuntimeError('Occupied output: '+p)
def texture(src,where,kind):
    name=src.stem
    fresh(where+'/'+name)
    t=u.AssetImportTask();t.filename=str(src);t.destination_path=where;t.destination_name=name
    t.automated=True;t.replace_existing=False;t.save=False
    AT.import_asset_tasks([t])
    tex=load(where+'/'+name)
    tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,{'N':'TC_NORMALMAP','UI':'TC_EDITOR_ICON','ORM':'TC_MASKS','Glow':'TC_DEFAULT','BC':'TC_BC7'}[kind]))
    tex.set_editor_property('srgb',kind in ('UI','Glow','BC'))
    tex.set_editor_property('lod_group',getattr(u.TextureGroup, 'TEXTUREGROUP_UI' if kind=='UI' else 'TEXTUREGROUP_WEAPON_NORMAL_MAP' if kind=='N' else 'TEXTUREGROUP_WEAPON'))
    tex.set_editor_property('never_stream',kind=='UI')
    if kind=='UI':tex.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    if kind=='N':tex.set_editor_property('flip_green_channel',False)
    save(tex);return tex
def create(name,skel):
    fresh(PKG_MAT+'/'+name)
    m=AT.create_asset(name,PKG_MAT,u.Material,u.MaterialFactoryNew())
    for k,b in [('used_with_skeletal_mesh',skel),('used_with_morph_targets',skel),('used_with_static_lighting',True)]:
        m.set_editor_property(k,b)
    return m
def fbx(file,name,skel=None):
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH if skel else u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh=True;opts.import_as_skeletal=bool(skel);opts.import_materials=False
    opts.import_textures=False;opts.import_animations=False;opts.create_physics_asset=False;opts.override_full_name=True
    if skel:
        opts.skeleton=skel
        data=opts.skeletal_mesh_import_data
        data.set_editor_property("import_morph_targets",True)
        data.set_editor_property("update_skeleton_reference_pose",False)
        data.set_editor_property("preserve_smoothing_groups",True)
    else:
        data=opts.static_mesh_import_data
        data.combine_meshes=True;data.auto_generate_collision=False;data.generate_lightmap_u_vs=False
        data.remove_degenerates=False;data.build_nanite=False
    data.set_editor_property("normal_import_method",u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    t=u.AssetImportTask();t.filename=str(file);t.destination_path=PKG_ROOT;t.destination_name=name
    t.automated=True;t.replace_existing=False;t.save=False;t.options=opts;t.factory=u.FbxFactory()
    AT.import_asset_tasks([t])
    return load(PKG_ROOT+'/'+name)
for meta in rigs.values():fresh(PKG_ROOT+'/'+meta['asset'])
fresh(PKG_ROOT+'/SM_P18_MicroReflex')
for d in [PKG_ROOT,PKG_MAT,PKG_TEX]:
    if not E.does_directory_exist(d):E.make_directory(d)
fallback=load('/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD')
glass=load('/Game/Weapons/M1911/SplitBolt_20261227/Materials/M_SB2_OpticGlass')
tex={}
for suffix,k in [('BC','BC'),('NormalDX','N'),('ORM','ORM'),('Emission','Glow')]:
    tex[k]=texture(PREV/'PBR'/('T_P18_'+suffix+'_4K.png'),PKG_TEX,k)
for src in icons:
    texture(src,ICON+('/FramedFirearms' if src.parent.name=='FramedFirearms' else ''),'UI')

WEAPON_BEADS_HLSL = """
float w = saturate(Wet);
if (w <= 0.0001) return float4(0.0, 0.0, 0.0, 0.0);
float2 slope = 0.0;
float beads = 0.0;
float beadGate = smoothstep(0.0, 0.08, w);
[unroll] for (int layer = 0; layer < 2; layer++)
{
    float2 q = UV * (layer == 0 ? float2(78.0, 78.0) : float2(31.0, 31.0));
    float2 id = floor(q);
    float3 h = frac(sin(float3(
        dot(id, float2(127.1, 311.7)),
        dot(id, float2(269.5, 183.3)),
        dot(id, float2(419.2, 371.9))) + layer * 11.0) * 43758.5453);
    float2 p = frac(q) - lerp(0.24, 0.76, h.xy);
    float radius = lerp(0.085, 0.19, h.z);
    float2 shape = p / float2(radius, radius * lerp(1.0, 1.3, h.x));
    float r2 = dot(shape, shape);
    float birth = smoothstep(h.z - 0.08, h.z + 0.08, w * 0.92) * beadGate;
    float bead = (1.0 - smoothstep(0.7, 1.0, r2)) * birth;
    slope += shape * sqrt(saturate(1.0 - r2)) * bead * 0.50;
    beads = max(beads, bead);
}
return float4(slope, beads, w);
""".strip()
BC_HLSL  = "return Base * (1.0 - Data.a * 0.14);"
RGH_HLSL = "return lerp(lerp(Base, max(0.085, Base * 0.58), Data.a), 0.055, Data.b * 0.82);"
NRM_HLSL = "if (Data.a <= 0.0001) return Base; return normalize(float3(Base.xy * (1.0 - Data.b * 0.35) + Data.xy, max(0.25, Base.z)));"


def custom(mat, desc, code, inputs, dim, x, y):
    ex = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    ex.set_editor_property("description", desc)
    ex.set_editor_property("code", code)
    ex.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{dim}"))
    ins = []
    for k in inputs:
        ci = u.CustomInput(); ci.set_editor_property("input_name", k); ins.append(ci)
    ex.set_editor_property("inputs", ins)
    for k, (src, pin) in inputs.items():
        assert L.connect_material_expressions(src, pin, ex, k), f"wire {desc}.{k}"
    return ex

def tparam(mat, pname, tex, stype, x, y):
    p = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, x, y)
    p.set_editor_property("parameter_name", pname)
    p.set_editor_property("texture", tex)
    p.set_editor_property("sampler_type", stype)
    return p


def sparam(mat, pname, val, x, y):
    p = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    p.set_editor_property("parameter_name", pname)
    p.set_editor_property("default_value", float(val))
    return p


# Shared P18 surface and eye-facing reticle

mm=create('M_P18_Receiver',True)
p_bc  = tparam(mm, "BaseColorTex", tex['BC'],  u.MaterialSamplerType.SAMPLERTYPE_COLOR,  -520, -240)
p_orm = tparam(mm, "ORMTex",       tex['ORM'], u.MaterialSamplerType.SAMPLERTYPE_MASKS,  -520,   40)
p_n   = tparam(mm, "NormalTex",    tex['N'],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -520,  320)
p_sp  = sparam(mm, "SpecularLevel", 0.50, -520, 500)
uv0   = L.create_material_expression(mm, u.MaterialExpressionTextureCoordinate, -520, 620)
p_wet = sparam(mm, "WeaponWetness", 0.0, -520, 720)
beads = custom(mm, "WeaponWetnessBeads", WEAPON_BEADS_HLSL, {"UV": (uv0, ""), "Wet": (p_wet, "")}, 4, -220, 640)
n_bc  = custom(mm, "WetBaseColor", BC_HLSL,  {"Base": (p_bc, "RGB"), "Data": (beads, "")}, 3, 120, -200)
n_rg  = custom(mm, "WetRoughness", RGH_HLSL, {"Base": (p_orm, "G"),  "Data": (beads, "")}, 1, 120,   60)
n_nm  = custom(mm, "WetNormal",    NRM_HLSL, {"Base": (p_n, "RGB"),  "Data": (beads, "")}, 3, 120,  300)
assert L.connect_material_property(n_bc, "", u.MaterialProperty.MP_BASE_COLOR)
assert L.connect_material_property(p_orm, "B", u.MaterialProperty.MP_METALLIC)
assert L.connect_material_property(p_sp,  "",  u.MaterialProperty.MP_SPECULAR)
assert L.connect_material_property(n_rg,  "",  u.MaterialProperty.MP_ROUGHNESS)
assert L.connect_material_property(n_nm,  "",  u.MaterialProperty.MP_NORMAL)
assert L.connect_material_property(p_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)




glow=tparam(mm,'PulseEmission',tex['Glow'],u.MaterialSamplerType.SAMPLERTYPE_COLOR,-520,-500)
emission=custom(mm,'P18 indicator luminance','return Glow * 2.15;',{'Glow':(glow,'RGB')},3,120,-490)
assert L.connect_material_property(emission,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
L.recompile_material(mm)
save(mm)
def set_post_tsr_props(mat, two_sided):
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_MOTION_BLUR)
    mat.set_editor_property("two_sided", bool(two_sided))
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("enable_responsive_aa", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("allow_front_layer_translucency", False)
    mat.set_editor_property("used_with_skeletal_mesh", False)
    mat.set_editor_property("used_with_static_lighting", True)


def wire_rgba_custom(mat, desc, hlsl_code, input_map, x=-180, y=40):
    ex = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    ex.set_editor_property("description", desc)
    ex.set_editor_property("code", hlsl_code.strip())
    ex.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    ins = []
    for k in input_map.keys():
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        ins.append(ci)
    ex.set_editor_property("inputs", ins)
    for k, (node, out_pin) in input_map.items():
        assert L.connect_material_expressions(node, out_pin, ex, k), f"{desc}: wire {k} failed"

    rgb = L.create_material_expression(mat, u.MaterialExpressionComponentMask, x + 220, y - 50)
    rgb.set_editor_property("r", True)
    rgb.set_editor_property("g", True)
    rgb.set_editor_property("b", True)
    rgb.set_editor_property("a", False)

    alp = L.create_material_expression(mat, u.MaterialExpressionComponentMask, x + 220, y + 90)
    alp.set_editor_property("r", False)
    alp.set_editor_property("g", False)
    alp.set_editor_property("b", False)
    alp.set_editor_property("a", True)

    assert L.connect_material_expressions(ex, "", rgb, ""), f"{desc}: wire RGB"
    assert L.connect_material_expressions(ex, "", alp, ""), f"{desc}: wire Alpha"
    assert L.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR), f"{desc}: plug Emissive"
    assert L.connect_material_property(alp, "", u.MaterialProperty.MP_OPACITY), f"{desc}: plug Opacity"
    return ex


mor=create('M_P18_CyanDot',False)
set_post_tsr_props(mor, two_sided=True)

rt_uv   = L.create_material_expression(mor, u.MaterialExpressionTextureCoordinate, -700, -140)
rt_camw = L.create_material_expression(mor, u.MaterialExpressionCameraVectorWS, -940, 20)
rt_xfm  = L.create_material_expression(mor, u.MaterialExpressionTransform, -700, 20)
rt_xfm.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
rt_xfm.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
assert L.connect_material_expressions(rt_camw, "", rt_xfm, ""), "wire CamWS->Local"

rt_par = L.create_material_expression(mor, u.MaterialExpressionScalarParameter, -700, 160)
rt_par.set_editor_property("parameter_name", "AngularScale")
rt_par.set_editor_property("default_value", 16.5)

rt_brt = L.create_material_expression(mor, u.MaterialExpressionScalarParameter, -700, 260)
rt_brt.set_editor_property("parameter_name", "ReticleBrightness")
rt_brt.set_editor_property("default_value", 1.0)

rt_sd=L.create_material_expression(mor,u.MaterialExpressionSceneDepth,-700,380)
rt_pd=L.create_material_expression(mor,u.MaterialExpressionPixelDepth,-700,480)
wire_rgba_custom(mor,'Pulse18 cyan collimator',"""
float2 q=abs(2*UV-1);
float3 d=-normalize(CamLocal);
float2 p=d.yz/max(d.x,.35)*AngScale;
float px=max(.003,max(length(ddx(p)),length(ddy(p))));
float rad=max(.026,px*1.15);
float r=length(p);
float dotMask=1-smoothstep(rad-px*.6,rad+px*.6,r);
float rim=1-smoothstep(rad,rad+max(.036,px*1.6),r);
float front=smoothstep(.05,.25,d.x)*(1-smoothstep(.85,.975,max(q.x,q.y)));
float spread=max(fwidth(PixelDepth),.08);
float vis=saturate((SceneDepth-PixelDepth+.08+spread)/spread);
return float4(float3(.018,1.9,2.55)*Bright,front*vis*max(dotMask,.22*rim));
""",{'UV':(rt_uv,''),'CamLocal':(rt_xfm,''),'AngScale':(rt_par,''),'Bright':(rt_brt,''),'SceneDepth':(rt_sd,''),'PixelDepth':(rt_pd,'')})
L.recompile_material(mor)
save(mor)
optic=fbx(DEST/'Optic'/manifest['lods'][0],'SM_P18_MicroReflex')
for j,p in enumerate(manifest['lods'][1:],1):
    if SM.import_lod(optic,j,str(DEST/'Optic'/p))!=j:raise RuntimeError(p)
SM.set_lod_screen_sizes(optic,[1.,.09,.042,.018])
smats=list(optic.get_editor_property('static_materials'))
for mat in smats:
    slot=next(n for n in ['M_P18_Housing','M_P18_Lens','M_P18_Reticle']if str(mat.material_slot_name).startswith(n))
    mat.material_slot_name=slot
    mat.material_interface={'M_P18_Housing':mm,'M_P18_Lens':glass,'M_P18_Reticle':mor}[slot]
optic.set_editor_property('static_materials',smats)
for name,v in manifest['sockets'].items():
    s=u.StaticMeshSocket(outer=optic);s.set_editor_property('socket_name',name)
    s.set_editor_property('relative_location',u.Vector(*v))
    optic.add_socket(s)
optic.modify()
receipt['optic']=dict(sockets=manifest['sockets'],slots=[str(m.material_slot_name)for m in smats],lods=SM.get_lod_count(optic))
save(optic)
for key,h in hosts.items():
    name=rigs[key]['asset']
    ref=load(h['pkg'])
    obj=fbx(DEST/'Rigs'/(name+'.fbx'),name,ref.get_editor_property('skeleton'))
    obj.set_editor_property('lod_settings',ref.get_editor_property('lod_settings') or fallback)
    for field in ('physics_asset','post_process_anim_blueprint','positive_bounds_extension','negative_bounds_extension'):
        val=ref.get_editor_property(field)
        if val is not None:obj.set_editor_property(field,val)
    binding={str(x.material_slot_name):x.material_interface for x in ref.materials}
    for slot in ['M_G18_Magazine','M_G18_ReserveMagazine','M_P18_Body','M_P18_Sensor','M_P18_Grip']:
        binding[slot]=mm
    mats=list(obj.materials)
    for m in mats:
        k=str(m.material_slot_name)
        if k not in binding:
            k=next(n for n in binding if k.startswith(n+'_'))
            m.material_slot_name=k
        m.material_interface=binding[k]
    obj.materials=mats
    if SK.get_lod_count(obj)<4:SK.regenerate_lod(obj,4,True)
    receipt['rigs'][key]=dict(name=name,source=h['pkg'],slots=[str(m.material_slot_name)for m in mats],
        morphs=len(obj.get_all_morph_target_names()),lods=SK.get_lod_count(obj),skeleton=obj.get_editor_property('skeleton').get_path_name())
    save(obj)
u.log('P18 production assets saved')
