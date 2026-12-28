"""Competition_R1. Staged static imports. Originals remain in their existing package and socket frames."""
import sys,shutil,os,gc
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from comp import *
sys.path.insert(0,str(ROOT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
E=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
archive=AP/HERE.name
original=read(ORIG/'models.json')
targets=dict(all_meshes,SVCH='/Game/Weapons/QRPerformanceStock/Meshy20260913/SVCH/SM_PerformanceStock')
clipdata=read(OUT/'poses_725.json')
logfile=W/'saved.json'
saved=read(logfile) if logfile.exists() else {}
baseline=W/'before.json'
backup=read(baseline) if baseline.exists() else {}
def load(path):
    obj=u.load_asset(path)
    if not obj:raise RuntimeError('Missing '+path)
    return obj
def snapshot(file):
    name=file.relative_to(ROOT/'Content').as_posix()
    prior=archive/'Before/Content'/name
    if name not in backup:
        backup[name]=sha(file) if file.exists() else None
        if file.exists():
            prior.parent.mkdir(exist_ok=True,parents=True)
            if not prior.exists():shutil.copy2(file,prior)
            if sha(prior)!=backup[name]:raise RuntimeError('Original differs '+name)
        write(baseline,backup)
    return backup[name]
def guard(path):
    file=package(path)
    for ext in ('.uasset','.uexp','.ubulk'):
        base=file.with_suffix(ext);old=snapshot(base)
        if old!=(sha(base) if base.exists() else None):raise RuntimeError('Concurrent change '+str(base))
def save(obj,p,entry):
    if obj.get_path_name().split('.')[0]!=p:raise RuntimeError('Unexpected target '+obj.get_path_name())
    guard(p)
    if not E.save_loaded_asset(obj,False):raise RuntimeError('Failed save '+p)
    entry['sha']=sha(package(p));saved[p]=entry;write(logfile,saved)
    print('COMPETITION_SAVED',p,entry.get('tri',[]),flush=True)
def completed(p):
    if p not in saved:return False
    if sha(package(p))!=saved[p]['sha']:raise RuntimeError('Published asset changed '+p)
    return True
def upload(file,folder,static):
    t=u.AssetImportTask();t.automated=True;t.filename=str(file);t.destination_path=folder
    t.destination_name=file.stem;t.replace_existing=not static;t.replace_existing_settings=True;t.save=False
    if static:
        opt=u.FbxImportUI();opt.automated_import_should_detect_type=False
        opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH;opt.import_as_skeletal=False
        opt.import_mesh=True;opt.import_materials=False;opt.import_textures=False;opt.import_animations=False
        opt.create_physics_asset=False;opt.override_full_name=True;d=opt.static_mesh_import_data
        d.generate_lightmap_u_vs=False;d.auto_generate_collision=False;d.combine_meshes=True
        d.build_nanite=False;d.remove_degenerates=True
        d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option=u.VertexColorImportOption.REPLACE
        t.factory=u.FbxFactory();t.options=opt
    tools.import_asset_tasks([t])
    if not t.imported_object_paths:raise RuntimeError('No import '+str(file))
    return load(t.imported_object_paths[0])
def source(k,p):
    filename=p.split('/')[-1]+'.fbx'
    if k in stocks:return R/'Meshes'/filename
    if k in grips:return archive/'Source/Meshes'/filename
    return archive/'Source/Meshes'/k/filename
def materials(m):return [(str(s.material_slot_name),s.material_interface.get_path_name() if s.material_interface else None) for s in m.static_materials]
def make_mesh(k,p):
    src=source(k,p)
    new=k=='SVCH'
    old=load(p) if not new else None
    ref=load(qr['QBZ']) if new else old
    names=materials(ref)
    if not new and sha(package(p))!=original[k]['hash']:raise RuntimeError('Baseline changed '+p)
    if new and E.does_asset_exist(p):raise RuntimeError('Reserved package already exists '+p)
    folder=p.rsplit('/',1)[0] if new else '/Game/Weapons/OverUnder725/_CompetitionImport/'+k
    raw=upload(src,folder,True)
    oldslots=list(ref.static_materials)
    if len(raw.static_materials)!=len(oldslots):raise RuntimeError('Slot count '+k+' '+str([s.material_slot_name for s in raw.static_materials])+' vs '+str(names))
    if k in grips or k in stocks:
        keymap={name:i for i,(name,_) in enumerate(names)}
        mapping=[keymap.get(str(s.material_slot_name),-1) for s in raw.static_materials]
    else:
        mapping=[int(str(s.material_slot_name).split('_')[-1]) for s in raw.static_materials]
    if sorted(mapping)!=list(range(len(oldslots))):raise RuntimeError('Slot map '+k+' '+str(mapping)+' vs '+str(names))
    raw.set_editor_property('static_materials',[oldslots[i] for i in mapping])
    if new:obj=raw
    else:
        obj=old
        if sub.set_lod_from_static_mesh(obj,0,raw,0,True)!=0:raise RuntimeError('Failed LOD0 '+p)
    if not new and materials(obj)!=names:raise RuntimeError('Unexpected slot reorder '+k+' '+str(materials(obj)))
    reductions=u.StaticMeshReductionOptions();reductions.auto_compute_lod_screen_size=False
    pairs=[(1.,1.),(.47,.135),(.21,.054),(.085,.020)] if k in grips else [(1.,1.),(.49,.18),(.195,.065),(.065,.023)]
    top=min(1.,24000./read(src.parent/'host.json')['tri']) if k=='A762' else 1.
    reductions.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=a*top,screen_size=b) for a,b in pairs]
    bs=sub.get_lod_build_settings(obj,0)
    bs.set_editor_property('use_full_precision_u_vs',True)
    bs.set_editor_property('recompute_normals',False)
    bs.set_editor_property('recompute_tangents',True)
    bs.set_editor_property('generate_lightmap_u_vs',False)
    sub.set_lod_build_settings(obj,0,bs)
    sub.set_lods(obj,reductions)
    if [round(x,4) for x in sub.get_lod_screen_sizes(obj)]!=[b for a,b in pairs]:
        sub.set_lod_screen_sizes(obj,[b for a,b in pairs])
    if new:sub.remove_collisions(obj)
    # Keep the installed socket-bearing object, even when changing its geometry.
    comp=u.new_object(u.StaticMeshComponent);comp.set_static_mesh(obj)
    sockets=[str(x) for x in comp.get_all_socket_names()];comp.set_static_mesh(None)
    if not new and sorted(sockets)!=sorted(original[k]['sockets']):raise RuntimeError('Missing socket '+k)
    tri=[obj.get_num_triangles(i) for i in range(sub.get_lod_count(obj))]
    if len(tri)!=4 or not tri[0]>tri[1]>tri[2]>tri[3]>0:raise RuntimeError('Incomplete LODs '+k+' '+str(tri))
    if not new:
        if (sub.get_simple_collision_count(obj),sub.get_convex_collision_count(obj))!=(original[k]['simple'],original[k]['convex']):raise RuntimeError('Unexpected collision change '+k)
    ns=obj.get_editor_property('nanite_settings')
    if ns.enabled:ns.set_editor_property('enabled',False);obj.set_editor_property('nanite_settings',ns)
    E.set_metadata_tag(obj,'ProductionRevision','AutumnPheasant_20261227/Competition_R1')
    E.set_metadata_tag(obj,'SourceModel',str(src.relative_to(AP)))
    importdata=obj.get_editor_property('asset_import_data')
    if importdata and hasattr(importdata,'scripted_add_filename'):
        importdata.scripted_add_filename(str(src),0,'')
    if k not in grips:E.set_metadata_tag(obj,'ModelSourceRevision','AutumnPheasant_20261227/Retopo_R1')
    return obj,dict(tri=tri,materials=materials(obj),sockets=sockets,source=str(src),key=k)
def animate(family,p,row):
    seq=load(p)
    ctrl=seq.get_editor_property('controller')
    # Update Foregrips_R1 references in place. They already own the full 725 bone set.
    ctrl.open_bracket('725 | low profile grip '+family,False)
    try:
        for bone,(pos,rot,scale) in row['pose'].items():
            if not ctrl.set_bone_track_keys(bone,[u.Vector(*pos)]*2,[u.Quat(*rot)]*2,[u.Vector(*scale)]*2,False):
                raise RuntimeError('Pose key '+bone)
    finally:ctrl.close_bracket(False)
    if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):raise RuntimeError('Pose finalize '+p)
    E.set_metadata_tag(seq,'GripSource',row['source'])
    save(seq,p,dict(pose=family))
def publish_icon(group):
    folder='/Game/ColdSteelData/AttachmentIcons20260913'+('/FramedFirearms' if group!='Raw' else '')
    p=folder+'/'+icon
    if completed(p):return
    guard(p)
    target=package(p).with_suffix('.png');orig=snapshot(target)
    file=OUT/group/(icon+'.png')
    if sha(target) not in (orig,sha(file)):raise RuntimeError('Parallel icon edit '+str(target))
    temp=target.with_suffix('.competition-incoming')
    shutil.copyfile(file,temp);os.replace(temp,target)
    tex=upload(target,folder,False)
    tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property('srgb',True);tex.set_editor_property('never_stream',True)
    tex.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS);tex.modify()
    save(tex,p,dict(png=sha(target),width=tex.blueprint_get_size_x()))
# Collect all original packages and finish in-memory geometry conversion before committing.
pending=[]
for key,p in targets.items():
    if completed(p):continue
    guard(p)
    print('COMPETITION_IMPORT',key,flush=True)
    obj,row=make_mesh(key,p);pending.append((obj,p,row))
for obj,p,row in pending:save(obj,p,row)
for family,data in clipdata.items():
    p=host+'Foregrips/A_725_grip_'+family
    if not completed(p):
        guard(p);animate(family,p,data)
for group in ['Raw','FramedFirearms']:publish_icon(group)
print('COMPETITION_COMPLETE',len(saved),flush=True)
gc.collect()
