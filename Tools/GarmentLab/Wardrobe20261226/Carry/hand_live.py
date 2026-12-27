"""New UE process. Confirm each installed buffer, material slot and dye/weight mask."""
from pathlib import Path
import sys,unreal as u,gc
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hand_base import *
W=hand/'Cold';W.mkdir(exist_ok=True,parents=True)
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)or u.new_object(u.SkeletalMeshEditorSubsystem)
X=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)or u.new_object(u.StaticMeshEditorSubsystem)
E=u.EditorAssetLibrary
data={}
def load(k,r):
    f=disk(r['installed'])
    if sha(f)!=r['final']:raise ValueError(r['installed'])
    direct=root/r['version']/'Geometry'
    obj=u.load_asset(r['installed'])
    if not obj or obj.get_path_name().split('.')[0]!=r['installed']:raise ValueError(k)
    is_skin=isinstance(obj,u.SkeletalMesh)
    assert is_skin==(r['kind']=='web')
    mat=[slot.material_interface.get_path_name() for slot in (obj.materials if is_skin else obj.static_materials)]
    rec=dict(path=obj.get_path_name(),sha256=sha(f),bytes=f.stat().st_size,slots=mat,levels=(S if is_skin else X).get_lod_count(obj),nanite=obj.get_editor_property('nanite_settings').get_editor_property('enabled'))
    assert mat==r['original']['slots']and rec['levels']>=3 and rec['nanite']==r['original']['nanite']
    raw=W/(k+'.bin')
    assert u.GuardPoseLibrary.dump_wear(obj,str(raw)) and sha(raw)==sha(direct/raw.name)
    rec['geometry']=sha(raw)
    if is_skin:
        mask=W/(k+'.rgba')
        assert u.GuardPoseLibrary.mask(obj,str(mask)) and sha(mask)==sha(direct/mask.name)
        assert obj.skeleton.get_path_name()==r['original']['skeleton']and not obj.get_editor_property('mesh_clothing_assets')
        assert rec['levels']==3
        rec.update(mask=sha(mask),skeleton=obj.skeleton.get_path_name(),vertices=[S.get_num_verts(obj,i)for i in range(3)])
    else:
        rec.update(simple=X.get_simple_collision_count(obj),convex=X.get_convex_collision_count(obj),tris=[obj.get_num_triangles(i)for i in range(rec['levels'])],vertices=[X.get_number_verts(obj,i)for i in range(rec['levels'])])
        assert all(rec[y]==r['original'][y] for y in ('simple','convex'))
    return rec
for i,(k,r) in enumerate(read(root/'published.json').items()):
    data[k]=load(k,r)
    u.log('CARRY_HAND_COLD '+str(len(data))+' '+r['name'])
    if i%5==0:gc.collect();u.GuardPoseLibrary.free_batch()
save(pictures/'cold.json',data)
