"""Isolated miner geometry and skin material branch. Run only via Invoke-UEPython.ps1."""
from pathlib import Path
import json,sys,os,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=True)
import unreal as u
W=ROOT/'Work/MinerDetailR1_20270101'
W.mkdir(parents=True,exist_ok=True)
D=json.loads((HERE/'donors.json').read_bytes())
LIB=u.MaterialEditingLibrary
def name(o):return o.get_path_name() if o else ''
def prop(o,p,default=None):
    try:return o.get_editor_property(p)
    except Exception:return default
def load(p):
    o=u.load_asset(p)
    if not o:raise RuntimeError('Missing '+p)
    return o
def save_json(f,doc):
    (W/f).write_text(json.dumps(doc,ensure_ascii=False,indent=1),encoding='utf8')

import subprocess,shutil
DEST='/Game/ForestPathStudy/VillageRegion/IronMine/MinerDetailR1'
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
u.load_module("StaticMeshEditor")
SM=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
native=u.MinerMeshAuthoring
WIP=W/'Corners'
WIP.mkdir(parents=True,exist_ok=True)
originals=json.loads((HERE/'source_hashes.json').read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(f.read()).hexdigest()
def guard():
    for p,h in originals.items():
        if sha(ROOT/p)!=h:raise RuntimeError('Source changed: '+p)
def file(path):
    return ROOT/(path.replace('/Game/','Content/')+'.uasset')
def outpath(src):return DEST+'/'+src.get_name()+'_Mine'
assets={}
def dup(src):
    path=outpath(src)
    if path in assets:return assets[path]
    if file(path).exists() or E.does_asset_exist(path):raise RuntimeError('Existing asset: '+path)
    obj=A.duplicate_asset(path.split('/')[-1],DEST,src)
    if not obj or name(obj).split('.')[0]!=path:raise RuntimeError('Duplicate failed: '+path)
    assets[path]=obj
    return obj
def msg(*args):u.log('MINER_DETAIL '+' '.join(map(str,args)))
def require(cond,label):
    if not cond:raise RuntimeError(label)
guard()
sources={k:load(v) for k,v in D.items()}
report=dict(batch=os.environ['FPSGAME_QUEUE_BATCH'],mesh={},textures={},materials={},saved={})
# Rebuild each LOD independently from donor LOD0. The external tool only returns indices.
for k in ['Artisan','Smith','Carpenter','Pick','Ore']:
    src=sources[k]
    msg('source',k,name(src))
    require(native.export_miner_surface(src),'Cannot extract '+k+' (expected fixed skin without cloth/morph channels)')
    process=subprocess.run([shutil.which('node') or 'C:/Program Files/nodejs/node.exe',str(HERE/'reduce.mjs'),str(WIP),src.get_name()],
         cwd=str(HERE),text=True,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if process.returncode:raise RuntimeError(process.stderr[-1350:])
    stats=json.loads(process.stdout)
    save_json(k+'.json',stats)
    l=[a['triangles'] for a in stats]
    initial=sum(s['faces'] for s in stats[0]['parts'])
    msg('lod',k,initial,l)
    require(initial>l[0]>l[1]>l[2]>0,'Ineffective tiers '+k)
    obj=dup(src)
    if k=='Ore':obj.set_editor_property('support_ray_tracing',False)
    require(native.set_miner_surface(src,obj),'Surface import failed: '+k)
    info=dict(package=outpath(src),triangles=l,source=initial,slot_count=len(obj.materials if k not in ('Ore','Pick') else obj.static_materials))
    if k in ('Ore','Pick'):
        info['render']=[obj.get_num_triangles(i) for i in range(3)]
        info['screens']=list(SM.get_lod_screen_sizes(obj))
        def get_box(o):
            bounds=o.get_bounds()
            return [getattr(a,t) for a in [bounds.origin,bounds.box_extent] for t in ['x','y','z']]
        info['before_box']=get_box(src);info['after_box']=get_box(obj)
        require(max(abs(a-b) for a,b in zip(info['before_box'],info['after_box']))<.005,'Changed tool/ore bounds '+k)
        require([name(a.material_interface) for a in src.static_materials]==[name(a.material_interface) for a in obj.static_materials],k+' slots')
    else:
        require(obj.skeleton==src.skeleton and S.get_lod_count(obj)==3,k+' skeleton')
        require([(str(a.material_slot_name),name(a.material_interface)) for a in obj.materials]==[(str(a.material_slot_name),name(a.material_interface)) for a in src.materials],k+' slots')
        info['render']=[]
        for i in range(3):
            dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(obj,u.DynamicMesh(),
                u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),
                u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
            info['render'].append(dm.get_triangle_count())
        info['render_vertices']=[S.get_num_verts(obj,i) for i in range(3)]
        info['donor_vertices']=[S.get_num_verts(src,i) for i in range(3)]
    require(all(abs(a-b)<=max(5,a*.002) for a,b in zip(info['render'],l)),k+' unexpected render counts '+str(info))
    report['mesh'][k]=info
    save_json('producing.json',report)

# Keep skin normals one octave above packed masks. Never edit shared texture
# settings or the master MetaHuman graph used by other characters.
texture_map={}
for k,src in sources.items():
    if not k.startswith('T_'):continue
    size=4096 if k.endswith('_N') else 2048
    msg('skin',k,size)
    out=dup(src)
    limit=prop(src,'max_texture_size',0) or size
    size=min(limit,size)
    result=u.TextureAssetActionsBlueprintFns.resize_texture_source(out,size)
    require(result!=u.TextureAssetActionsBlueprintReturn.ERROR,'Resize failed '+k)
    out.set_editor_property('max_texture_size',size)
    out.set_editor_property('never_stream',False)
    out.set_editor_property('lod_bias',0)
    require(out.compression_settings==src.compression_settings and src.srgb==out.srgb,'Compression changed '+k)
    texture_map[name(src)]=out
    report['textures'][k]=dict(package=outpath(src),source=[src.blueprint_get_size_x(),src.blueprint_get_size_y()],
        target=size,srgb=out.srgb,compression=str(out.compression_settings),mips=str(out.mip_gen_settings))
def skin_mi(src):
    master=src
    while prop(master,'parent'):master=master.parent
    out=dup(src)
    bindings={}
    for param in LIB.get_texture_parameter_names(master):
        orig=LIB.get_material_instance_texture_parameter_value(src,param)
        if name(orig) in texture_map:
            target=texture_map[name(orig)]
            LIB.set_material_instance_texture_parameter_value(out,param,target)
            bindings[str(param)]=name(target)
    LIB.update_material_instance(out)
    for param in LIB.get_texture_parameter_names(master):
        orig=LIB.get_material_instance_texture_parameter_value(src,param)
        expect=texture_map.get(name(orig),orig)
        require(LIB.get_material_instance_texture_parameter_value(out,param)==expect,'Mismatched '+str(param))
    require(len(set(bindings.values()))==2,'Missing normal or packed skin override '+str(bindings))
    report['materials'][out.get_name()]=dict(original=name(src),parent=name(out.parent),override=bindings)
    return out
def slot(obj,label):
    return next(s.material_interface for s in obj.materials if s.material_interface and s.material_interface.get_name()==label)
body=sources['Body']
skin=skin_mi(slot(body,'MI_Smith_BodySkin'))
face=skin_mi(slot(sources['Face'],'MI_Jason_FullFace'))
covered=slot(body,'M_Smith_Covered')
clone=dup(body)
slots=list(clone.materials)
for i,s in enumerate(slots):
    old=s.material_interface
    if old and old.get_name()=='MI_Smith_BodySkin':s.set_editor_property('material_interface',skin)
    # Slot 5 belongs to the hidden original head. Worker heads use the separate customizable rig.
    if i==5 and old and old.get_name()=='MI_Smith_HeadSkin':s.set_editor_property('material_interface',covered)
clone.set_editor_property('materials',slots)
require(clone.skeleton==body.skeleton and S.get_lod_count(clone)==S.get_lod_count(body),'Body skeleton mismatch')
require(all(s.material_interface!=slot(body,'MI_Smith_BodySkin') for s in clone.materials),'Old body binding')
report['body']=dict(package=outpath(body),mats=[name(m.material_interface) for m in clone.materials])
# Stage all changes in memory and confirm unchanged donors before the first save.
require(len(assets)==12,'Unexpected number of outputs')
guard()
for path in assets:
    if file(path).exists():raise RuntimeError('Unexpected output already on disk '+path)
def order(x):
    return 0 if x.startswith(DEST+'/T_') else 1 if x.startswith(DEST+'/MI_') else 2
for path in sorted(assets,key=order):
    obj=assets[path]
    msg('saving',path)
    require(E.save_loaded_asset(obj,False),'Save failed: '+path)
    require(file(path).exists(),'No package for '+path)
    report['saved'][path]=sha(file(path))
    save_json('producing.json',report)
guard()
save_json('published.json',report)
msg('complete',len(assets))
