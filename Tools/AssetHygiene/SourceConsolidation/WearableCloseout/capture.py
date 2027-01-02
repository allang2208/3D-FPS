"""Read-only on-disk graph and released mesh inputs. Launch through Invoke-UEPython."""
from pathlib import Path
import unreal as u
import os, sys, json, hashlib, re, traceback, collections, gc, shutil
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
job=root/'Work/WearCloseout_01a2cd38'
batch=os.environ['FPSGAME_QUEUE_BATCH']
out=job/'Capture'/batch
out.mkdir(parents=True,exist_ok=False)
def save(path,v):
    with path.open('x',encoding='utf8') as f:
        json.dump(v,f,sort_keys=True,ensure_ascii=False,default=str)
def sha(p):
    with p.open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def disk(n):return root/'Content'/(n[6:]+'.uasset')
src=root/'Content/ColdSteelData'
inputs={}
def cfg(k):
    p=src/(k+'.json')
    inputs[k]=sha(p)
    return json.loads(p.read_bytes())
items=cfg('items')
body=cfg('player_body')
wardrobe=cfg('modular_outfits')
def packages(o):
    return {m.split('.')[0] for m in re.findall(r'"(/Game/[^"]+)',json.dumps(o,ensure_ascii=False))}
wear={k:v for k,v in items.items() if v.get('category')=='equipment'}
seeds=packages(wear)
for srcbody in [body,*body['body_variants'].values()]:
    seeds|=packages([srcbody.get(k) for k in ('outfits','head_equipment','body_mesh','first_person_lower_body_mesh')])
for x in [wardrobe,*wardrobe['body_variants'].values()]:
    seeds|=packages(x['items'])
hosts=packages(wardrobe)-seeds
# Profile keys include foreign gun, tool and movement hosts. Keep their graph without taking ownership.
extra=json.loads(Path(__file__).with_name('additional.json').read_bytes())
inputs['additional.json']=sha(Path(__file__).with_name('additional.json'))
seeds.update(extra['garments'])
roots=seeds|hosts|set(extra['consumers'])
ar=u.AssetRegistryHelpers.get_asset_registry()
ar.search_all_assets(True)
ar.wait_for_completion()
opts=u.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True,include_searchable_names=True,include_soft_management_references=True,include_hard_management_references=True)
hard=u.AssetRegistryDependencyOptions(include_soft_package_references=False,include_hard_package_references=True,include_searchable_names=False,include_soft_management_references=False,include_hard_management_references=True)
def names(fn,p,flags):return sorted({str(x) for x in fn(u.Name(p),flags) or [] if str(x)!=p})
todo=collections.deque(sorted(roots))
graph={}
while todo:
    p=todo.popleft()
    if p in graph:continue
    deps=names(ar.get_dependencies,p,opts)
    refer=names(ar.get_referencers,p,opts)
    assets=ar.get_assets_by_package_name(u.Name(p),True) or []
    graph[p]=dict(dependencies=deps,hard=names(ar.get_dependencies,p,hard),referencers=refer,
        assets={str(x.asset_name):str(x.asset_class_path.asset_name) for x in assets},disk=disk(p).is_file())
    todo.extend(n for n in deps if n.startswith('/Game/') and n not in graph)
save(out/'registry.json',dict(ticket=batch,inputs=inputs,roots=sorted(roots),seeds=sorted(seeds),graph=graph))
u.log('WR registry saved '+str(len(graph)))
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def prop(x,k):
    try:return x.get_editor_property(k)
    except Exception:return None
def capture(p,export):
    asrc=disk(p)
    pre=asrc.stat()
    rec=dict(package=p,sha256=sha(asrc),bytes=pre.st_size)
    obj=u.load_asset(p)
    if not obj or obj.get_path_name().split('.')[0]!=p:raise ValueError(p)
    d=prop(obj,'asset_import_data')
    rec['reimport']=list(d.extract_filenames()) if d else []
    sk=isinstance(obj,u.SkeletalMesh)
    if sk:
        c=u.new_object(u.SkeletalMeshComponent)
        c.set_skeletal_mesh_asset(obj)
        rec.update(kind='SkeletalMesh',skeleton=obj.skeleton.get_path_name(),bones=[str(c.get_bone_name(i)) for i in range(c.get_num_bones())],
            morphs=list(map(str,obj.get_all_morph_target_names())),vertices=[int(sub.get_num_verts(obj,i)) for i in range(sub.get_lod_count(obj))])
        mats=obj.materials
        rec['lods']=[dict(material_map=list(prop(q,'lod_material_map') or []),screen=str(prop(q,'screen_size'))) for q in prop(obj,'lod_info') or []]
    else:
        rec.update(kind='StaticMesh',triangles=[int(obj.get_num_triangles(i)) for i in range(obj.get_num_lods())])
        mats=obj.static_materials
    rec['slots']=[dict(slot=str(x.material_slot_name),material=x.material_interface.get_path_name() if x.material_interface else None) for x in mats]
    if export:
        if shutil.disk_usage(out).free < 32*1024**3:raise OSError('space floor')
        f=out/(hashlib.sha256(p.encode()).hexdigest()[:24]+'.fbx')
        t=u.AssetExportTask()
        t.automated=True;t.prompt=False;t.replace_identical=False;t.object=obj;t.filename=str(f)
        t.exporter=u.SkeletalMeshExporterFBX() if sk else u.StaticMeshExporterFBX()
        opts=u.FbxExportOption()
        for k,v in [('ascii',False),('collision',False),('level_of_detail',False),('vertex_color',True),('export_morph_targets',True),('force_front_x_axis',False)]:opts.set_editor_property(k,v)
        t.options=opts
        if f.exists() or not u.Exporter.run_asset_export_task(t) or not f.is_file() or f.stat().st_size<128:raise ValueError(str(f))
        rec.update(file=f.name,fbx_sha256=sha(f),fbx_bytes=f.stat().st_size)
    if pre.st_mtime_ns!=asrc.stat().st_mtime_ns:raise ValueError('file changed '+p)
    return rec
issues={}
meshes=[p for p in sorted(roots) if {'SkeletalMesh','StaticMesh'}.intersection(graph[p]['assets'].values())]
with (out/'native.jsonl').open('x',encoding='utf8') as f:
    for idx,p in enumerate(meshes,1):
        try:
            row=capture(p,p.startswith('/Game/Characters/') and (p in seeds or p in hosts))
            f.write(json.dumps(row,default=str,ensure_ascii=False)+'\n'); f.flush()
        except Exception:
            issues[p]=traceback.format_exc()
            u.log_warning('WR '+p+' '+issues[p][-260:])
        if idx%36==0:
            u.log('WR native %d/%d issues=%d'%(idx,len(meshes),len(issues)))
            gc.collect()
            u.SystemLibrary.collect_garbage()
save(out/'finished.json',dict(inputs=inputs,ticket=batch,count=len(meshes),issues=issues))
u.log('WR native complete '+str(len(meshes))+' issues '+str(len(issues)))
