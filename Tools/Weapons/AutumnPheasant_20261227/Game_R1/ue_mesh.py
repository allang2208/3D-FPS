"""UE5.8 background asset authoring, AP725. Write only dedicated new package paths."""
from pathlib import Path
import sys,json,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import unreal as u
EAL=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;AT=u.AssetToolsHelpers.get_asset_tools()
def save(obj):
    if not EAL.save_loaded_asset(obj,False):raise RuntimeError(obj.get_path_name())
    return obj
def import_asset(folder,path,opt=None):
    name=path.stem;dest=ROOT+'/'+folder if folder else ROOT
    target=dest+'/'+name
    if EAL.does_asset_exist(target):return u.load_asset(target)
    t=u.AssetImportTask();t.automated=True;t.replace_existing=False;t.save=False
    t.filename=str(path);t.destination_path=dest;t.destination_name=name
    if opt:
        t.factory=u.FbxFactory();t.options=opt
    AT.import_asset_tasks([t])
    obj=u.load_asset(target)
    if not obj:raise RuntimeError('Cannot import '+target)
    return obj
def material(label):
    name='M_725_'+label;folder=ROOT+'/Materials'
    mat=u.load_asset(folder+'/'+name) if EAL.does_asset_exist(folder+'/'+name) else AT.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    E.delete_all_material_expressions(mat)
    mat.set_editor_property('used_with_skeletal_mesh',True)
    mat.set_editor_property('used_with_morph_targets',True)
    def make(cls,x,y):return E.create_material_expression(mat,cls,x,y)
    def wire(src,dst,pin='',out=''):
        if not E.connect_material_expressions(src,out,dst,pin):raise RuntimeError(str((src,pin,out)))
    def put(n,k,pin=''):
        if not E.connect_material_property(n,pin,getattr(u.MaterialProperty,'MP_'+k)):raise RuntimeError(k)
    def val(num,x,y):
        c=make(u.MaterialExpressionConstant,x,y);c.set_editor_property('r',float(num));return c
    if label in palette:
        r,g,b,m,rough=palette[label]
        color=make(u.MaterialExpressionConstant3Vector,-420,-50)
        color.set_editor_property('constant',u.LinearColor(r,g,b,1))
        put(color,'BASE_COLOR');put(val(m,-400,100),'METALLIC');put(val(rough,-400,220),'ROUGHNESS')
    else:
        uv=make(u.MaterialExpressionTextureCoordinate,-1390,90)
        if label=='Chase':
            view=make(u.MaterialExpressionCameraVectorWS,-1600,-430)
            tans=make(u.MaterialExpressionTransform,-1370,-430)
            tans.set_editor_property("transform_source_type",u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
            tans.set_editor_property("transform_type",u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
            wire(view,tans)
            h=make(u.MaterialExpressionTextureObject,-1340,300)
            h.set_editor_property('texture',textures[label,'Height16'])
            h.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            par=make(u.MaterialExpressionCustom,-990,0)
            par.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT2)
            par.set_editor_property('description','AP 725 | engraved silver')
            pins=[]
            for key in ('TexH','Vts','Coord'):
                pin=u.CustomInput();pin.set_editor_property('input_name',key);pins.append(pin)
            par.set_editor_property('inputs',pins)
            par.set_editor_property('code',"""
float2 dx=ddx(Coord)*1.35,dy=ddy(Coord)*1.35;
float f=saturate(1.6-max(length(dx),length(dy))*320.);
if (f<=0.001) return Coord;
float2 drift=Vts.xy/max(0.34,Vts.z)*0.0043*f;
float d=0;
[unroll] for(int i=0;i<12;++i){
 float h=Texture2DSampleGrad(TexH,TexHSampler,Coord+drift*(0.782-d),dx,dy).r;
 d+=h < (1-d) ? 1./12. : 0.;
}
float lo=d-1./12.;
[unroll] for(int j=0;j<4;++j){
 float m=(lo+d)*.5;
 float h=Texture2DSampleGrad(TexH,TexHSampler,Coord+drift*(0.782-m),dx,dy).r;
 if(h < (1-m))lo=m;else d=m;
}
return Coord+drift*(.782-.5*(lo+d));
""")
            wire(h,par,'TexH');wire(tans,par,'Vts');wire(uv,par,'Coord');uv=par
        def tex(ch,y,mode):
            t=make(u.MaterialExpressionTextureSample,-580,y)
            t.set_editor_property('texture',textures[label,ch])
            t.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+mode))
            wire(uv,t)
            return t
        put(tex('BaseColor',-400,'COLOR'),'BASE_COLOR')
        put(tex('NormalDX',40,'NORMAL'),'NORMAL')
        orm=tex('ORM',460,'MASKS')
        for pin,prop in [('R','AMBIENT_OCCLUSION'),('G','ROUGHNESS'),('B','METALLIC')]:put(orm,prop,pin)
        if label=='Walnut':
            if hasattr(u.MaterialProperty,'MP_CLEAR_COAT') and hasattr(u.MaterialProperty,'MP_CLEAR_COAT_ROUGHNESS'):
                mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_CLEAR_COAT)
                put(val(.31,-230,-540),'CLEAR_COAT');put(val(.236,-230,-440),'CLEAR_COAT_ROUGHNESS')
            else:
                # Direct dielectric response for engine builds hiding custom material pins.
                mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
                put(val(.50,-230,-540),'SPECULAR')
    E.recompile_material(mat)
    return save(mat)
palette={'Hull':(.38,.012,.009,.03,.38),'Brass':(.68,.34,.058,.9,.26),'Primer':(.054,.022,.016,.18,.53),'Steel':(.42,.36,.25,.95,.30)}
textures={}
for f in sorted(SOURCE.glob('T_725_*.png')):
    _,_,label,ch=f.stem.split('_')
    t=import_asset('Textures',f)
    t.set_editor_property('srgb',ch=='BaseColor')
    t.set_editor_property('never_stream',False)
    t.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,{'NormalDX':'TC_NORMALMAP','BaseColor':'TC_BC7','ORM':'TC_MASKS','Height16':'TC_BC7'}[ch]))
    t.set_editor_property('max_texture_size',4096)
    textures[label,ch]=save(t)
skin=u.load_asset('/Game/Characters/ModularOutfit20260924/BareSkinV10/MI_BareSkinV10')
if not skin:raise ValueError('missing arm material')
mats={'AP725_'+label:material(label) for label in ['Walnut','Bluing','Chase',*palette.keys()]}
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
opts=u.FbxImportUI()
opts.automated_import_should_detect_type=False;opts.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH
opts.import_as_skeletal=True;opts.import_mesh=True;opts.import_animations=False
opts.import_materials=False;opts.import_textures=False;opts.create_physics_asset=False
opts.skeletal_mesh_import_data.set_editor_property('import_morph_targets',True)
opts.skeletal_mesh_import_data.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
sk=import_asset('',SOURCE/(SK+'.fbx'),opts)
skeleton=sk.get_editor_property('skeleton')
slots=list(sk.get_editor_property('materials'))
for i,slot in enumerate(slots):
    clean=re.sub(r'[._]\d{3}$','',str(slot.material_slot_name))
    slot.material_interface=skin if clean.startswith('Bare') else mats[clean]
    slot.material_slot_name=clean;slots[i]=slot
sk.set_editor_property('materials',slots)
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
bs=sub.get_lod_build_settings(sk,0)
bs.use_full_precision_u_vs=True;bs.use_high_precision_tangent_basis=True;bs.recompute_normals=False
sub.set_lod_build_settings(sk,0,bs)
non=sk.get_editor_property('nanite_settings');non.set_editor_property('enabled',False);sk.set_editor_property('nanite_settings',non)
policy=u.load_asset('/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD')
sk.set_editor_property('lod_settings',policy)
if not sub.regenerate_lod(sk,4,True,False):raise RuntimeError('LOD generation failed')
save(skeleton);save(sk)
# The animation writer needs the actual imported bone order, pivots and parent scale.
mod=u.SkeletonModifier()
if not mod.set_skeletal_mesh(sk):raise RuntimeError('could not map skeleton')
names=[str(b) for b in mod.get_all_bone_names()];bones={}
for bn in names:
    p=str(mod.get_parent_name(bn));b=dict(parent=None if p=='None' else p)
    for k,is_global in [('g',True),('l',False)]:
        tr=mod.get_bone_transform(bn,is_global)
        b[k+'_pos']=[tr.translation.x,tr.translation.y,tr.translation.z]
        b[k+'_rot']=[tr.rotation.x,tr.rotation.y,tr.rotation.z,tr.rotation.w]
        b[k+'_scl']=[tr.scale3d.x,tr.scale3d.y,tr.scale3d.z]
    bones[bn]=b
write(SOURCE/'skeleton.json',dict(all_bones=names,bones=bones,slots=[str(s.material_slot_name) for s in slots],mesh=sk.get_path_name(),skeleton=skeleton.get_path_name()))
for f in sorted((SOURCE/'Audio').glob('S_725*.wav')):
    snd=import_asset('Audio',f)
    snd.set_editor_property('looping',False)
    snd.set_editor_property('loading_behavior',u.SoundWaveLoadingBehavior.FORCE_INLINE)
    snd.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)
    save(snd)
write(WORK/'mesh_saved.json',dict(mesh=sk.get_path_name(),sounds=len(read(SOURCE/'sounds.json')),textures=len(textures),materials=len(mats)))
print('AP725_MESH_SAVED',sk.get_path_name(),flush=True)
