"""Vector Calibration R4, owned packages only. Use Tools/Build/Invoke-UEPython.ps1."""
import json,os,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
import unreal as u
base=Path(os.environ['VECTOR_PROD'])
srcroot=base.parent/'Model_R4'
root='/Game/Weapons/PitViper2011/VectorCalibration_R4'
icons='/Game/ColdSteelData/AttachmentIcons20260913'
iconname='ue_pit_viper2011_receiver_pit_viper_vector_calibration.png'
E=u.EditorAssetLibrary
AT=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
SM=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
manifest=json.loads((srcroot/'Rigs/hosts.json').read_text())
base.mkdir(parents=True,exist_ok=True)
result=base/'published.json'
receipt=json.loads(result.read_text()) if result.exists() else {}
def save(obj,**properties):
    url=obj.get_path_name()
    if not (url.startswith(root+'/') or url.startswith(icons+'/') and 'pit_viper_vector_calibration' in url):
        raise ValueError(url)
    if not E.save_loaded_asset(obj,False):raise RuntimeError('Save failed '+url)
    receipt[url]=properties
    result.write_text(json.dumps(receipt,indent=2),encoding='utf8')
    u.log('VC04 SAVED '+url+' '+str(properties))
def load(path):
    obj=u.load_asset(path)
    if not obj:raise RuntimeError('Unresolved '+path)
    return obj
def publish(src,dest,options=None):
    t=u.AssetImportTask()
    t.filename=str(src)
    t.destination_path=dest
    t.destination_name=src.stem
    t.automated=True;t.replace_existing=True;t.replace_existing_settings=True;t.save=False
    if options:t.options=options
    AT.import_asset_tasks([t])
    return load(dest+'/'+src.stem)
def texture(src,dest,kind):
    tx=publish(src,dest)
    comp=u.TextureCompressionSettings
    group=u.TextureGroup
    tx.set_editor_property('srgb',kind in ('BC','Icon'))
    tx.set_editor_property('compression_settings',comp.TC_NORMALMAP if kind=='N' else comp.TC_EDITOR_ICON if kind=='Icon' else comp.TC_BC7)
    tx.set_editor_property('lod_group',group.TEXTUREGROUP_UI if kind=='Icon' else group.TEXTUREGROUP_WEAPON_NORMAL_MAP if kind=='N' else group.TEXTUREGROUP_WEAPON)
    if kind=='Icon':
        tx.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    else:tx.set_editor_property('never_stream',False)
    save(tx,kind=kind)
    return tx

def screen():
    name=root+'/Materials/M_VectorCalibration'
    if E.does_asset_exist(name):
        m=load(name)
        if E.get_metadata_tag(m,'DEBScreen')=='v1':return m
        raise RuntimeError('Unowned material '+name)
    m=E.duplicate_asset('/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/M_N9DE_Master',name)
    if not m:raise RuntimeError('Cannot create the R4 wetness parent')
    def scalar(label,index,y):
        p=L.create_material_expression(m,u.MaterialExpressionScalarParameter,-640,y)
        p.set_editor_property('parameter_name',label)
        p.set_editor_property('default_value',0.)
        p.set_editor_property('use_custom_primitive_data',True)
        p.set_editor_property('primitive_data_index',index)
        return p
    uv=L.create_material_expression(m,u.MaterialExpressionTextureCoordinate,-640,1040)
    timer=L.create_material_expression(m,u.MaterialExpressionTime,-640,1400)
    display=L.create_material_expression(m,u.MaterialExpressionCustom,-240,1120)
    display.set_editor_property('description','Vector Calibration / ten cells / two slide windows')
    # Atlas is bottom-origin in Blender. FBX->UE flips the V axis. Only the existing
    # lens chart is emissive. Separate orange cells and a soft pulse on the latest hit.
    display.set_editor_property('code',"""
float2 p=(float2(Tex.x,1.-Tex.y)*4096.-float2(1468.,2884.))/float2(568.,328.);
float2 q=(p-float2(.48833333,.48))*float2(1.66,2.73)+.5;
float frame=step(0.,min(min(q.x,1.-q.x),min(q.y,1.-q.y)));
float lane=clamp(q.x,0.,.99999)*10.;
float2 d=abs(float2(frac(lane),q.y)-.5);
float bar=(1.-smoothstep(.344,.437,d.x))*(1.-smoothstep(.30,.37,d.y));
float fill=step(floor(lane)+1.,Cells+.001);
float burst=saturate(1.-max(0.,Clock-HitTime)*3.5)*step(.0001,HitTime);
float glow=frame*step(.5,Cells)*(.035+bar*(.048+fill*(1.66+burst*2.05))+.25*burst);
return float3(1.,.155,.008)*glow;
""")
    display.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    wires={'Tex':uv,'Cells':scalar('VC_Cells',25,1160),'HitTime':scalar('VC_HitTime',26,1280),'Clock':timer}
    ins=[]
    for key in wires:
        ci=u.CustomInput();ci.set_editor_property('input_name',key);ins.append(ci)
    display.set_editor_property('inputs',ins)
    for k,p in wires.items():
        if not L.connect_material_expressions(p,'',display,k):raise RuntimeError('Input '+k)
    if not L.connect_material_property(display,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('Screen')
    errors=L.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    E.set_metadata_tag(m,'DEBScreen','v1')
    save(m,cells=10,cpd=[25,26])
    return m
def exist(pkg):
    return pkg+'.'+pkg.rsplit('/',1)[1] in receipt and E.does_asset_exist(pkg)
for variant in ('','FramedFirearms'):
    target=icons+('/'+variant if variant else '')
    if not exist(target+'/'+Path(iconname).stem):texture(base/'Icons'/variant/iconname,target,'Icon')
tex={}
for k in ('BC','ORM','N'):
    f=srcroot/'Textures'/('T_DEB01_'+k+'.tga')
    pkg=root+'/Textures/'+f.stem
    tex[k]=load(pkg) if exist(pkg) else texture(f,root+'/Textures',k)
master=screen()
matpath=root+'/Materials/MI_VectorCalibration'
if exist(matpath):mi=load(matpath)
else:
    mi=load(matpath) if E.does_asset_exist(matpath) else AT.create_asset('MI_VectorCalibration',root+'/Materials',u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi,master)
    for kind,param in [('BC','BaseColorTex'),('ORM','ORMTex'),('N','NormalTex')]:
        L.set_material_instance_texture_parameter_value(mi,param,tex[kind])
        if L.get_material_instance_texture_parameter_value(mi,param)!=tex[kind]:raise RuntimeError('Unbound '+param)
    L.update_material_instance(mi)
    save(mi,surface='VectorCalibration')
lod=load('/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD')
for key,row in manifest.items():
    target=root+'/'+Path(row['file']).stem
    if exist(target):continue
    if E.does_asset_exist(target):raise RuntimeError('Receiver already present without a receipt '+target)
    ref=load(row['source'])
    opts=u.FbxImportUI()
    for k,v in dict(import_mesh=True,import_as_skeletal=True,import_animations=False,import_textures=False,import_materials=False,create_physics_asset=False,skeleton=ref.skeleton).items():
        opts.set_editor_property(k,v)
    so=opts.skeletal_mesh_import_data
    so.set_editor_property('import_morph_targets',True)
    so.set_editor_property('update_skeleton_reference_pose',False)
    so.set_editor_property('preserve_smoothing_groups',True)
    so.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    sk=publish(srcroot/'Rigs'/row['file'],root,opts)
    if sk.skeleton!=ref.skeleton:raise ValueError('Not bound to '+row['skeleton'])
    for prop in ('physics_asset','post_process_anim_blueprint','positive_bounds_extension','negative_bounds_extension'):
        value=ref.get_editor_property(prop)
        if value is not None:sk.set_editor_property(prop,value)
    skin={str(m.material_slot_name):m.material_interface for m in ref.materials[:3]}
    materials=list(sk.materials)
    for m in materials:
        name=str(m.material_slot_name)
        if name not in row['slots']:raise ValueError('Slot '+name+' on '+key)
        m.material_interface=skin.get(name,mi)
    sk.materials=materials
    desired=ref.get_editor_property('lod_settings') or lod
    if sk.get_editor_property('lod_settings')!=desired:sk.set_editor_property('lod_settings',desired)
    if SM.get_lod_count(sk)<4:SM.regenerate_lod(sk,4,True)

    E.set_metadata_tag(sk,'VectorCalibrationSource','DEB-01 R4 / '+key)
    save(sk,source=row['source'],skeleton=sk.skeleton.get_path_name(),lods=int(SM.get_lod_count(sk)),morphs=len(sk.get_all_morph_target_names()),slots=[str(m.material_slot_name) for m in sk.materials])
