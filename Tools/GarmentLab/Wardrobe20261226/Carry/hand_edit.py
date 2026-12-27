"""Modify only local files in the isolated /Game tree, retaining the physical game package names."""
from pathlib import Path
import os,sys,gc
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hand_stage import *
mode=os.environ['WARD_CLOSE_STAGE']
where=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if where!=host.resolve():raise RuntimeError('Expected private stage')
E=u.EditorAssetLibrary
X=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)or u.new_object(u.StaticMeshEditorSubsystem)
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)or u.new_object(u.SkeletalMeshEditorSubsystem)
record=trial/'saved.json'
done=read(record)if record.is_file()else {}
geometry=trial/'Geometry';geometry.mkdir(exist_ok=True)
loaded={}
def bind_gem(obj):
    # An empty imported lining section is stripped when the robe is reduced.
    # Identify the preserved 12-face stone by geometry, since UE may reorder it per level.
    import struct
    path=trial/'robe_sections.bin'
    assert u.GuardPoseLibrary.dump_wear(obj,str(path))
    with path.open('rb')as f:
        def pull(fmt):return struct.unpack('<'+fmt,f.read(struct.calcsize('<'+fmt)))
        assert pull('3i')==(2601,0,3)
        for l in range(3):
            _,_,_,nv,ni,ns=pull('f5i')
            parts=[pull('6i')for i in range(ns)]
            f.seek(nv*32+ni*4,1)
            assert pull('i')[0]==0
            assert ns==11 and [p[0]for p in parts[:9]]==list(range(9))
            assert sorted(t[2]for t in parts[9:])[0]==12
            for i in [9,10]:
                slot=11 if parts[i][2]==12 else 10
                if X.get_lod_material_slot(obj,l,i)!=slot:X.set_lod_material_slot(obj,slot,l,i)
                assert X.get_lod_material_slot(obj,l,i)==slot
                u.log('CARRY_GEM '+str((l,i,parts[i][2],slot)))
def fit(k,r):
    f=result(r)
    if not f.resolve().is_relative_to(where) or sha(disk(r['ref']))!=r['source']:raise ValueError('preserve live '+k)
    if k in done and done[k]['digest']!=sha(f):raise RuntimeError('stage conflict '+k)
    if mode=='make'and k in done:return
    if mode=='make'and sha(target(r))!=r['source']:raise RuntimeError('unexpected input '+k)
    ref=r.get('dest',r['ref'])
    if mode=='make'and 'dest'in r:
        if f.exists() or E.does_asset_exist(ref):raise ValueError('Unexpected package '+ref)
        folder,name=ref.rsplit('/',1)
        obj=u.AssetToolsHelpers.get_asset_tools().duplicate_asset(name,folder,u.load_asset(r['ref']))
    else:obj=u.load_asset(ref)
    if not obj or obj.get_path_name().split('.')[0]!=ref:raise RuntimeError('load '+ref)
    skin=isinstance(obj,u.SkeletalMesh)
    assert skin==(r['kind']=='web')
    def slots():
        return [(x.material_interface.get_path_name()if x.material_interface else '')for x in (obj.materials if skin else obj.static_materials)]
    assert slots()==r['original']['slots'],(r['name'],slots())
    if mode=='make':
        if skin:
            if sha(Path(r['patch']))!=r['patch_sha']:raise RuntimeError(k)
            n=u.GuardPoseLibrary.fit_ribbon_levels(obj,r['patch'])
            if n!=3:raise RuntimeError(('ribbon',k,n))
        else:
            if not u.GuardPoseLibrary.reduce_display(obj,r['ratios']):raise ValueError(('display',k))
            if r['item']=='ue_blue_mage_robe':bind_gem(obj)
        if slots()!=r['original']['slots']:raise ValueError('material remap')
        if not E.save_loaded_asset(obj,False):raise RuntimeError('save '+k)
        done[k]=dict(ref=ref,digest=sha(f),file=str(f))
        save(record,done)
    else:
        if not u.GuardPoseLibrary.dump_wear(obj,str(geometry/(k+'.bin'))):raise ValueError('geometry '+k)
        notes=dict(slots=slots(),digest=sha(f),nanite=obj.get_editor_property('nanite_settings').get_editor_property('enabled'),count=(S if skin else X).get_lod_count(obj))
        if skin:
            if not u.GuardPoseLibrary.mask(obj,str(geometry/(k+'.rgba'))):raise RuntimeError(k)
            notes.update(skeleton=obj.skeleton.get_path_name(),physics=obj.physics_asset.get_path_name()if obj.physics_asset else '')
        else:
            notes.update(simple=X.get_simple_collision_count(obj),convex=X.get_convex_collision_count(obj))
        loaded[k]=notes
        save(trial/'verified.json',loaded)
    u.log('CARRY_RIBBON '+mode+' '+r['name'])
for i,(k,r) in enumerate(read(trial/'jobs.json').items()):
    if r['kind']=='web'and 'dest'not in r:continue
    u.log('CARRY_BEGIN '+mode+' '+r['name'])
    fit(k,r)
    # AssetTools retains typed elements after duplication until the commandlet exits.
    if i%7==0 and r['kind']=='display':gc.collect();u.GuardPoseLibrary.free_batch()
u.log('CARRY_HAND_END '+mode+' '+str(len(done if mode=='make'else loaded)))
