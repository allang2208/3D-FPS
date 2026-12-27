"""Subtle woven normal detail on cloned motion graphs only. Preserve the original WPO and colour chain."""
import os,sys
from pathlib import Path
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jobs import *
version=os.environ['PG_REVIEW_PASS']
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary
dest=bagdir+'/'+version+'/Weave'
maps=author/'Cloth/Maps'
receipt=ac/version/'surfaces.json'
records=read(receipt)if receipt.exists()else {}
def memo(obj,source,stamp,**kwargs):
    ref=obj.get_path_name()
    if not ref.startswith(dest+'/'):raise ValueError(ref)
    E.set_metadata_tag(obj,'CarryBatch',version)
    if not E.save_loaded_asset(obj,False):raise RuntimeError(ref)
    records[source]=dict(ref=ref,sha256=sha(disk(ref)),source_sha256=stamp,**kwargs)
    save(receipt,records)
    u.log('CARRY_SURFACE '+ref)
def texture():
    f=maps/'Webbing_NormalDX.png'
    label='T_Carry_Rib_NormalDX';ref=dest+'/'+label
    if str(f) in records:
        assert records[str(f)]['source_sha256']==sha(f)and records[str(f)]['sha256']==sha(disk(ref))
        return u.load_asset(ref)
    if E.does_asset_exist(ref):raise RuntimeError(ref)
    task=u.AssetImportTask()
    task.filename=str(f);task.destination_path=dest;task.destination_name=label;task.save=False
    task.automated=True;task.replace_existing=False
    A.import_asset_tasks([task]);t=u.load_asset(ref)
    for k,v in dict(srgb=False,flip_green_channel=False,compression_no_alpha=True,never_stream=False,
        address_x=u.TextureAddress.TA_WRAP,address_y=u.TextureAddress.TA_WRAP,compression_settings=u.TextureCompressionSettings.TC_NORMALMAP).items():t.set_editor_property(k,v)
    memo(t,str(f),sha(f))
    return t
def connect(a,o,b,i):
    if not L.connect_material_expressions(a,o,b,i):raise ValueError((a,o,b,i))
def make(ref,t):
    stamp=sha(disk(ref))
    label='M_Motion_Carry_'+key(ref)[:11];path=dest+'/'+label
    if ref in records:
        assert sha(disk(path))==records[ref]['sha256'] and records[ref]['source_sha256']==stamp
        return
    if E.does_asset_exist(path):raise ValueError(path)
    donor=u.load_asset(ref)
    obj=A.duplicate_asset(label,dest,donor)
    prop=u.MaterialProperty
    get=lambda p:L.get_material_property_input_node(obj,p)
    wpo=get(prop.MP_WORLD_POSITION_OFFSET)
    src=get(prop.MP_NORMAL)
    orig=get(prop.MP_BASE_COLOR)
    if not wpo:raise RuntimeError('Motion pin '+ref)
    part=L.create_material_expression(obj,u.MaterialExpressionTextureSample,-1290,1970)
    part.set_editor_property('texture',t)
    part.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    part.set_editor_property('sampler_source',u.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    factor=L.create_material_expression(obj,u.MaterialExpressionConstant3Vector,-1280,2270)
    factor.set_editor_property('constant',u.LinearColor(.24,.24,0.,1.))
    detail=L.create_material_expression(obj,u.MaterialExpressionMultiply,-810,1950)
    connect(part,'RGB',detail,'A');connect(factor,'',detail,'B')
    combined=L.create_material_expression(obj,u.MaterialExpressionAdd,-570,1870)
    if src:
        port='RGB' if isinstance(src,u.MaterialExpressionTextureSample) else ''
        connect(src,port,combined,'A')
    else:
        up=L.create_material_expression(obj,u.MaterialExpressionConstant3Vector,-840,1760)
        up.set_editor_property('constant',u.LinearColor(0.,0.,1.,1.))
        connect(up,'',combined,'A')
    connect(detail,'',combined,'B')
    n=L.create_material_expression(obj,u.MaterialExpressionNormalize,-370,1870)
    connect(combined,'',n,'')
    if not L.connect_material_property(n,'',prop.MP_NORMAL):raise RuntimeError('normal pin')
    if get(prop.MP_WORLD_POSITION_OFFSET)!=wpo or get(prop.MP_BASE_COLOR)!=orig:raise RuntimeError('source changed')
    err=L.recompile_material(obj)
    if err:raise ValueError(err)
    stats=L.get_statistics(obj)
    ps,vs=stats.num_pixel_shader_instructions,stats.num_vertex_shader_instructions
    if min(vs,ps)<1:raise RuntimeError('no shader map '+ref)
    memo(obj,ref,stamp,vs=vs,ps=ps,wpo=wpo.get_name(),normal=src.get_name()if src else None,albedo=orig.get_name()if orig else None)
def run():
    refs={read(work/'Mesh'/(r['source_key']+'.json'))['materials'][2]['asset']for r in read(ac/version/'jobs.json')if r['kind']=='Harness'}
    texture_map=texture()
    for ref in sorted(refs):make(ref,texture_map)
    assert len(records)==len(refs)+1
run()
