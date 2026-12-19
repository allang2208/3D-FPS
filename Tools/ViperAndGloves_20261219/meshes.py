"""Read the actual production copies in an isolated, non-rendering UE process."""
from pathlib import Path
import unreal as u,os,json,traceback,collections
work=Path(os.environ['PISTOL_JOB'])
cfg=json.loads((work/'inputs.json').read_text())
result={}
sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
Q=u.GeometryScript_MeshQueries
B=u.GeometryScript_BoneWeights
E=u.GeometryScript_AssetUtils
def read(m,r):
    r['lods']=[sk.get_num_verts(m,i) for i in range(sk.get_lod_count(m))]
    r['slots']=[str(x.material_slot_name) for x in m.materials]
    r['materials']=[x.material_interface.get_path_name() if x.material_interface else '' for x in m.materials]
    r['skeleton']=m.skeleton.get_path_name()
    r['sections']=[sk.get_num_sections(m,i) for i in range(sk.get_lod_count(m))]
    if not ('Jason' in m.get_name() or 'Kaitlin_Base' in m.get_name() or 'Gloves_Kaitlin' in m.get_name() or 'M1911' in m.get_name() or 'Owner' in m.get_name()):return
    dm,ok=E.copy_mesh_from_skeletal_mesh(m,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    if ok!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('source mesh unavailable')
    _,bones=B.get_all_bones_info(dm)
    _,tl,_=Q.get_all_triangle_indices(dm,False);triangles=u.GeometryScript_List.convert_triangle_list_to_array(tl)
    per_slot=collections.defaultdict(set)
    for i,t in enumerate(triangles):
        idx=u.GeometryScript_Materials.get_triangle_material_id(dm,i)
        idx=int(idx[0] if isinstance(idx,tuple) else idx)
        per_slot[idx].update([t.x,t.y,t.z])
    r['vertex_groups']={}
    r['bones']=[str(b.name) for b in bones]
    for idx,vs in per_slot.items():
        ct=collections.Counter()
        for v in vs:
            ret=B.get_vertex_bone_weights(dm,v)
            weights=next(z for z in ret if isinstance(z,(list,u.Array)))
            b=max(weights,key=lambda x:float(x.weight),default=None)
            ct[str(bones[b.bone_index].name) if b else 'none']+=1
        r['vertex_groups'][str(idx)]=dict(ct)
for k in sorted(cfg['meshes']):
    r=result[k]={}
    try:
        m=u.load_asset('/Game/'+k[:-7])
        read(m,r)
    except Exception:r['error']=traceback.format_exc()
    (work/'readback.json').write_text(json.dumps(result,indent=2))
u.log('PISTOL_MESHES Wear readback '+str(len(result)))
