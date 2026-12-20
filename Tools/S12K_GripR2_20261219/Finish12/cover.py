"""S12K Photo09 stamped-steel response, confined to the existing ReceiverCover instance."""
from pathlib import Path
import datetime,hashlib,json,os,shutil
import unreal as u

T=Path(__file__).resolve().parent
P=T.parents[2]
B=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/T.parent.name
F=B/T.name
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
folder='/Game/Weapons/Saiga12K/Finish12'
new=folder+'/M_S12K_StampedCover12'
recipe=json.loads((T/'cover.json').read_text('utf8'))
slot=recipe['current']['path']
mesh='/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny'
E=u.EditorAssetLibrary
L=u.MaterialEditingLibrary

def rel(k):
    return Path(k[6:]+'.uasset')
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
def read(p):
    return json.loads(p.read_text('utf-8-sig'))
def write(f,data):
    tmp=f.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False),'utf8')
    os.replace(tmp,f)
def stamp():
    return datetime.datetime.now().astimezone().isoformat()
def save(obj):
    if not E.save_loaded_asset(obj,False):
        raise RuntimeError(obj.get_path_name())
def node(m,cls,**kw):
    expr=L.create_material_expression(m,cls)
    for k,v in kw.items():
        expr.set_editor_property(k,v)
    return expr
def shade(m,label,code,size,**pins):
    expr=node(m,u.MaterialExpressionCustom,description=label,code=code,
              output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(size)))
    items=[]
    for name in pins:
        item=u.CustomInput()
        item.set_editor_property('input_name',name)
        items.append(item)
    expr.set_editor_property('inputs',items)
    for key,src in pins.items():
        if not L.connect_material_expressions(src,'',expr,key):
            raise RuntimeError(key)
    return expr

def create_parent():
    # Use the V9 Stamped07 grain and finish controls. On F11 the U coordinate
    # follows the length, while V wraps continuously around the curved crown.
    tex=u.load_asset('/Game/Weapons/WeaponSurface/Textures/T_WS_Grain')
    if not tex:raise RuntimeError('Missing WS grain source')
    m=u.AssetToolsHelpers.get_asset_tools().create_asset(new.split('/')[-1],folder,u.Material,u.MaterialFactoryNew())
    if not m:raise RuntimeError(new)
    m.set_editor_property('used_with_skeletal_mesh',True)
    if hasattr(m,'used_with_morph_targets'):m.set_editor_property('used_with_morph_targets',True)
    m.set_editor_property('two_sided',True)
    uv=node(m,u.MaterialExpressionTextureCoordinate,coordinate_index=0)
    mask=node(m,u.MaterialExpressionTextureCoordinate,coordinate_index=1)
    surface=node(m,u.MaterialExpressionTextureObjectParameter,parameter_name='SurfaceGrain',
                 texture=tex,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    color=node(m,u.MaterialExpressionVectorParameter,parameter_name='FinishColor',default_value=u.LinearColor(*recipe['color'],1.))
    params={k:node(m,u.MaterialExpressionScalarParameter,parameter_name=k,default_value=float(val))
            for k,val in dict(recipe['parameters'],WeaponWetness=0.).items()}
    wet=params['WeaponWetness']
    metal=params['Metallic']
    gr=shade(m,'Photo09 steel grain',"""
return Texture2DSample(T,TSampler,U*.64);
""",4,T=surface,U=uv)
    # Confine large features to a shallow change in highlight width. Avoid
    # stamping the low-frequency pattern into both the normal and the color.
    rough=shade(m,'Restrained transverse finish on rolled steel',"""
float roll=Texture2DSample(T,TSampler,U*float2(2.13,.39)+float2(.176,.431)).g;
float variation=(.5-Gr.r)*.129+(.5-Gr.g)*Cloud+(.5-roll)*Rolling;
float polish=saturate(Gr.b)*.036;
float dry=clamp(BaseR+variation-polish,.318,.481);
return max(.233,dry-.111*saturate(Wet));
""",1,T=surface,U=uv,Gr=gr,Cloud=params['CloudStrength'],Rolling=params['RollStrength'],
             BaseR=params['Roughness'],Wet=wet)
    normal=shade(m,'Fine phosphate slope on continuous UVs',"""
float2 p=U*.64;
float2 stepUV=float2(1./1024.,0.);
float2 nx=Texture2DSample(T,TSampler,p+stepUV.xy).ra;
float2 ny=Texture2DSample(T,TSampler,p+stepUV.yx).ra;
float2 weights=float2(1.,.11);
float2 slope=float2(dot(Gr.ra-nx,weights),dot(Gr.ra-ny,weights));
return normalize(float3(slope*Gain,1.));
""",3,T=surface,U=uv,Gr=gr,Gain=params['FineNormalGain'])
    tint=shade(m,'Photo09 blue-black steel and local hairlines',"""
float3 base=C.rgb*max(Data.x,.055)*(1.+.235*(Gr.r-.5));
float polished=saturate(Gr.b*.105*Met);
return lerp(base,float3(.158,.155,.148),polished)*(1.-.18*saturate(Wet));
""",3,C=color,Data=mask,Gr=gr,Met=metal,Wet=wet)
    for k,expr in dict(BASE_COLOR=tint,NORMAL=normal,METALLIC=metal,ROUGHNESS=rough,SPECULAR=params['Specular']).items():
        if not L.connect_material_property(expr,'',getattr(u.MaterialProperty,'MP_'+k)):raise RuntimeError(k)
    L.layout_material_expressions(m)
    errors=L.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    L.get_statistics(m)
    save(m)
    write(F/('host_parent.json' if root==(F/'Native').resolve() else 'parent.json'),dict(path=new,sha=sha(root/'Content'/rel(new)),saved=stamp()))
    return m

def attach_staged_parent():
    # Only introduce the newly named parent. Keep the loaded Finish11 MI in the
    # current editor and change it through MaterialEditingLibrary below.
    source=F/'Staged'/rel(new)
    target=P/'Content'/rel(new)
    h=read(F/'staged.json')['packages'][rel(new).as_posix()]['after']
    if not h or sha(source)!=h:raise RuntimeError('Unrecognized staged parent')
    target.parent.mkdir(exist_ok=True,parents=True)
    if not target.exists():
        tmp=target.with_suffix('.cover12-prepared')
        with tmp.open('xb') as dst,source.open('rb') as origin:
            shutil.copyfileobj(origin,dst)
        if sha(tmp)!=h:raise RuntimeError('Staged copy did not complete')
        # On Windows rename fails if the destination package already exists.
        tmp.rename(target)
    if sha(target)!=h:raise RuntimeError('Parent destination changed')
    write(F/'parent.json',dict(path=new,sha=h,saved=stamp()))
    u.AssetRegistryHelpers.get_asset_registry().scan_files_synchronous([target.as_posix()],True)
    return u.load_asset(new)

def apply(restore=False):
    private=root==(F/'Native').resolve()
    if not private and root!=P:raise RuntimeError('Incorrect FPSGAME host')
    if not private and (u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor() or u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()):
        print('S12K_HOLD_ACTIVE_PIE')
        return
    if not private:
        pending={obj.get_name() for obj in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
        if pending.intersection([slot,new,mesh]):
            raise RuntimeError('Unsaved changes to S12K, keeping current edits')
    content=root/'Content'
    old=read(B/'Finish11/published.json')['packages']
    source=content/rel(slot)
    if sha(P/'Content'/rel(mesh))!=old[rel(mesh).as_posix()]['after']:
        raise RuntimeError('The active S12K changed')
    orig=old[rel(slot).as_posix()]['after']
    previous=recipe['current']
    parent_path=previous['parent'].split('.')[0]
    before=F/'Before'/rel(slot)
    if restore:
        if sha(before)!=orig or sha(source)!=read(F/'published.json')['packages'][rel(slot).as_posix()]['after']:
            raise RuntimeError('Revision mismatch')
    else:
        if sha(source)!=orig:raise RuntimeError('S12K cover changed since Finish11')
        before.parent.mkdir(exist_ok=True,parents=True)
        if not before.exists():shutil.copy2(source,before)
        if sha(before)!=orig:raise RuntimeError('Cover archive mismatch')
    mi=u.load_asset(slot)
    expected=new if restore else parent_path
    if not mi or mi.get_editor_property('parent').get_path_name().split('.')[0]!=expected:
        raise RuntimeError('Unexpected active cover parent')
    if restore:
        master=u.load_asset(parent_path)
    elif E.does_asset_exist(new):
        if not (F/('host_parent.json' if root==(F/'Native').resolve() else 'parent.json')).is_file() or sha(content/rel(new))!=read(F/('host_parent.json' if root==(F/'Native').resolve() else 'parent.json'))['sha']:
            raise RuntimeError('Unowned destination')
        master=u.load_asset(new)
    elif not private and (F/'staged.json').is_file():
        master=attach_staged_parent()
    else:
        master=create_parent()
    if not master:raise RuntimeError('Cover parent missing')
    def set_profile(m,profile):
        mi.modify()
        L.set_material_instance_parent(mi,m)
        L.set_material_instance_vector_parameter_value(mi,'FinishColor',u.LinearColor(*profile['color'],1.))
        for name,value in profile['parameters'].items():
            L.set_material_instance_scalar_parameter_value(mi,name,float(value))
        L.update_material_instance(mi)
        L.get_statistics(mi)
    if not restore and sha(source)!=orig:raise RuntimeError('Instance changed during parent creation')
    try:
        set_profile(master,previous if restore else recipe)
        save(mi)
    except Exception:
        set_profile(u.load_asset(expected),recipe if restore else previous)
        raise
    report=dict(version='Finish11' if restore else 'Finish12',time=stamp(),host=str(root),runtime_tested=False,
                recipe=previous if restore else recipe,packages={})
    for k in ([slot] if restore else [new,slot]):
        path=rel(k)
        archive=F/('Restored' if restore else ('Staged' if private else 'Saved'))/path
        archive.parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(content/path,archive)
        h=sha(archive)
        if not h or sha(content/path)!=h:raise RuntimeError('Archive mismatch')
        report['packages'][path.as_posix()]=dict(before=orig if k==slot else None,after=h)
    write(F/('restored.json' if restore else ('staged.json' if private else 'published.json')),report)
    print('S12K_COVER_SAVED',report['version'],slot)
