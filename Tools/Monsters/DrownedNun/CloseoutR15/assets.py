import unreal as u, os, json
from pathlib import Path
L=u.EditorAssetLibrary
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
T=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
stage=os.environ['DN_STAGE']
out=Path(os.environ['DN_BATCH'])
def p(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d
def op(o,k,*a):
    try:return getattr(o,k)(*a)
    except Exception:return None
def name(a):return a.get_name() if a else None
def finish():u.SystemLibrary.execute_console_command(None,"Editor.AsyncAssetCompilationFinishAll")
if stage=='Fit':
    file=Path(os.environ['DN_SCRIPT'])/'lod.py'
    exec(compile(file.read_text(encoding='utf8'),str(file),'exec'))
result={}
for label in ('BriarHood','DrownedNun'):
    base='/Game/Monsters/'+label
    data=result[label]=dict(mesh={},anim={},audio={},textures={},failed=[],materials={})
    paths=L.list_assets(base,True,False)
    # Use each saved package exactly once.
    objs=[(f,u.load_asset(f)) for f in paths];finish()
    data['total']=len(objs)
    for f,a in objs:
        if not a:data['failed'].append(f);continue
        k=a.get_name()
        if isinstance(a,u.SkeletalMesh):
            cc=u.new_object(u.SkeletalMeshComponent);cc.set_skeletal_mesh_asset(a)
            n=S.get_lod_count(a);pa=p(a,'physics_asset');cfg=p(a,'nanite_settings')
            mats=[(str(z.material_slot_name),name(p(z,'material_interface'))) for z in a.materials]
            meta=data['mesh'][k]=dict(lod=n,nanite=p(cfg,'enabled'),rt=p(a,'support_ray_tracing'),physics=name(pa),bodies=len(p(pa,'skeletal_body_setups',[])) or None,bones=cc.get_num_bones(),slots=mats,cloth=len(p(a,'mesh_clothing_assets',[])) or None,skeleton=name(p(a,'skeleton')),verts=[op(S,'get_num_verts',a,i) for i in range(n)],tris=[op(S,'get_num_triangles',a,i) for i in range(n)],lodinfo=[str(p(i,'screen_size')) for i in p(a,'lod_info',[])])
            if stage!='Published' and any(k.startswith('nun_audit') for k in dir(u.DNWaterSurface)):
                detail=next(getattr(u.DNWaterSurface,m) for m in dir(u.DNWaterSurface) if m.startswith('nun_audit'))
                meta['actual']=detail(a)
            if k=='SK_'+label:print('DNR15 SK',k,str(meta)[:420],flush=True)
        elif isinstance(a,u.StaticMesh):
            n=T.get_lod_count(a)
            data['mesh'][k]=dict(nanite=p(p(a,'nanite_settings'),'enabled'),rt=p(a,'support_ray_tracing'),df=p(a,'generate_mesh_distance_field'),lod=n,tris=[op(T,'get_number_triangles',a,i) or op(a,'get_num_triangles',i) for i in range(n)],verts=[op(T,'get_number_verts',a,i) for i in range(n)],slots=[name(z.material_interface) for z in a.static_materials],collision=T.get_simple_collision_count(a))
        elif isinstance(a,u.AnimSequence):
            data['anim'][k]=dict(time=round(a.get_play_length(),4),lock=p(a,'force_root_lock'),root=p(a,'enable_root_motion'),skeleton=name(p(a,'skeleton')))
        elif isinstance(a,u.SoundWave):data['audio'][k]=[p(a,'duration'),p(a,'looping'),p(a,'num_channels')]
        elif isinstance(a,u.Texture2D):data['textures'][k]=[a.blueprint_get_size_x(),a.blueprint_get_size_y(),p(a,'never_stream'),p(a,'srgb'),str(p(a,'compression_settings')),p(a,'lod_bias')]
        elif isinstance(a,u.Material):
            data['materials'][k]=dict(mode=str(p(a,'blend_mode')),model=str(p(a,'shading_model')),cloth=p(a,'used_with_clothing'),skin=p(a,'used_with_skeletal_mesh'),maps=[name(t) for t in u.MaterialEditingLibrary.get_used_textures(a)])
    print('DNR15 DATA',label,len(paths),len(data['anim']),len(data['audio']),len(data['textures']),data['failed'],flush=True)
(out/(stage+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print('DNR15_COMPLETE',stage,flush=True)
