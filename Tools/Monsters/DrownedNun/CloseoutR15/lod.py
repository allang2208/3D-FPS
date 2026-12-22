"""R15 production assets. Preserve the imported LOD, skeleton, physics, clothing and slot order."""
import hashlib
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
snapshot=json.loads((out/'Previous/manifest.json').read_text(encoding='utf-8-sig'))
before={r['file']:r['sha256'].lower() for r in snapshot}
tools=u.AssetToolsHelpers.get_asset_tools()
actual=next(getattr(u.DNWaterSurface,m) for m in dir(u.DNWaterSurface) if m.startswith('nun_audit'))
receipt={}
def protect(path):
    rel='Content/'+path[6:]+'.uasset'
    if hashlib.sha256((root/rel).read_bytes()).hexdigest()!=before[rel]:
        raise RuntimeError('Keep changed package '+path)
def save(asset):
    if not L.save_loaded_asset(asset,False):raise RuntimeError('Save failed '+asset.get_name())
def slots(a):
    return [(str(z.material_slot_name),name(z.material_interface)) for z in a.materials]
def parse(a):
    finish()
    return [list(map(int,line.split())) for line in actual(a).split('|')]
def skeletal(kind):
    folder='/Game/Monsters/'+kind
    package=folder+'/SK_'+kind
    a=u.load_asset(package)
    if S.get_lod_count(a)>=3:return
    protect(package)
    prev=parse(a);oldslots=slots(a);rig=p(a,'skeleton');physics=p(a,'physics_asset')
    print('DNR15 PRE',kind,prev,flush=True)
    if len(prev)!=2 or prev[1][0]<1000:raise RuntimeError('Missing base data')
    tag='LOD_'+kind+'_DistanceR15'
    factory=u.DataAssetFactory();factory.set_editor_property('data_asset_class',u.SkeletalMeshLODSettings)
    policy=tools.create_asset(tag,folder,u.SkeletalMeshLODSettings,factory)
    if not policy:raise RuntimeError('Policy creation failed')
    groups=[]
    for i,(ratio,screen) in enumerate([(1.,1.),(.53,.16 if kind=='DrownedNun' else .21),(.24,.074)]):
        g=u.SkeletalMeshLODGroupSettings()
        reduction=p(g,'reduction_settings')
        for k,v in dict(base_lod=0,num_of_triangles_percentage=ratio,num_of_vert_percentage=ratio,max_bones_per_vertex=8,
                enforce_bone_boundaries=True,merge_coincident_vert_bones=False,welding_threshold=0.,recalc_normals=False,
                lock_edges=False).items():
            reduction.set_editor_property(k,v)
        g.set_editor_property('reduction_settings',reduction)
        g.set_editor_property('screen_size',u.PerPlatformFloat(default=screen))
        groups.append(g)
    policy.set_editor_property('lod_groups',groups)
    a.modify()
    a.set_editor_property('support_ray_tracing',False)
    a.set_editor_property('lod_settings',policy)
    if not S.regenerate_lod(a,3,False,False):raise RuntimeError('LOD generation failed '+kind)
    after=parse(a)
    print('DNR15 EDIT',kind,after,flush=True)
    if prev!=after[:2] or slots(a)!=oldslots or rig!=p(a,'skeleton') or physics!=p(a,'physics_asset'):raise RuntimeError('Protected base changed '+kind)
    if len(after)!=4 or not after[1][0]>after[2][0]>after[3][0]>0 or any(z[2]!=prev[1][2] for z in after[1:]):raise RuntimeError('Unusable reduction '+kind)
    if kind=='DrownedNun' and (after[1][3]!=6 or after[1][4]):raise RuntimeError('Drape invalid')
    protect(package);save(policy);save(a)
    receipt[kind]=dict(before=prev,after=after,policy=policy.get_path_name())
    (out/'LOD.json').write_text(json.dumps(receipt,indent=2))
def lance():
    package='/Game/Monsters/DrownedNun/Water/SM_DN_Lance'
    a=u.load_asset(package)
    if T.get_lod_count(a)>=3:return
    protect(package)
    a.modify()
    prev=a.get_num_triangles(0)
    old=[name(z.material_interface) for z in a.static_materials]
    a.set_editor_property('support_ray_tracing',False)
    a.set_editor_property('generate_mesh_distance_field',False)
    options=u.StaticMeshReductionOptions()
    options.auto_compute_lod_screen_size=False
    options.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=v) for f,v in [(1.,1.),(.49,.21),(.22,.095)]]
    T.set_lods(a,options)
    finish()
    after=[a.get_num_triangles(i) for i in range(T.get_lod_count(a))]
    if len(after)!=3 or prev!=after[0] or not after[0]>after[1]>after[2]>0 or [name(z.material_interface) for z in a.static_materials]!=old or T.get_simple_collision_count(a)!=0:raise RuntimeError('Lance invalid')
    protect(package);save(a)
    receipt['SM_DN_Lance']=after
    (out/'LOD.json').write_text(json.dumps(receipt,indent=2))
if (out/'LOD.json').exists():receipt=json.loads((out/'LOD.json').read_text())
for label in ['BriarHood','DrownedNun']:skeletal(label)
lance()
