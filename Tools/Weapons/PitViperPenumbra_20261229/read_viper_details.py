"""Supplement the family audit with saved LOD policy, render edge and FX data. No writes to Content."""
from pathlib import Path
import os,sys,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=False)
import unreal as u

out=Path(os.environ['VIPER_CLOSEOUT'])
rigs=json.loads((out/'viper_render_data.json').read_text(encoding='utf8'))['rigs']
L=u.GeometryScript_List
Q=u.GeometryScript_MeshQueries
def prop(o,k):
    try:return o.get_editor_property(k)
    except Exception:return None
def inspect(sk):
    settings=prop(sk,'lod_settings')
    groups=prop(settings,'lod_groups') or []
    result=dict(policy=settings.get_path_name() if settings else None,
                screen_default=[prop(prop(g,'screen_size'),'default') for g in groups])
    dm,outcome=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(sk,u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=0))
    pos=[(v.x,v.y,v.z) for v in L.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1])]
    tris=L.convert_triangle_list_to_array(Q.get_all_triangle_indices(dm,False)[1])
    mats=L.convert_index_list_to_array(u.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)[1])
    slots=[str(s.material_slot_name) for s in sk.materials]
    unique={}
    weld=[unique.setdefault(p,i) for i,p in enumerate(pos)]
    zero=Counter()
    raw=Counter()
    same=Counter()
    gun=0
    for f,m in zip(tris,mats):
        if 'manny_skin' in slots[m].lower():continue
        gun+=1
        i,j,k=f.x,f.y,f.z
        a,b,c=pos[i],pos[j],pos[k]
        x,y,z=b[0]-a[0],b[1]-a[1],b[2]-a[2]
        p,q,r=c[0]-a[0],c[1]-a[1],c[2]-a[2]
        if y*r==z*q and z*p==x*r and x*q==y*p:
            zero[slots[m]]+=1
            continue
        for e,h in ((i,j),(i,k),(j,k)):
            raw[(e,h) if e<h else (h,e)]+=1
            e,h=weld[e],weld[h]
            same[(e,h) if e<h else (h,e)]+=1
    result.update(gun=gun,zero_area=zero,shared_index_over_two=sum(v>2 for v in raw.values()),
                  coincident_over_two=sum(v>2 for v in same.values()))
    return result

result=dict(rigs={},static={},textures={},errors={})
for rig,group in rigs.items():
    rows=result['rigs'][rig]={}
    for name,entry in group.items():
        try:rows[name]=inspect(u.load_asset(entry['path']))
        except Exception as e:result['errors'][entry['path']]=repr(e)
    u.log('VIPER_EDGE_READ '+rig)
api=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
for path in ['GunplayFX/SM_BallisticTracerCapsule','Shields/WoodenBuckler20261128/SM_WoodenBuckler_Thrown','Shields/WoodenBuckler20261128/SM_WoodenBuckler']:
    try:
        m=u.load_asset('/Game/Weapons/'+path)
        record=result['static'][path]=dict(tris=[m.get_num_triangles(i) for i in range(m.get_num_lods())],
            nanite=prop(prop(m,'nanite_settings'),'enabled'),slots=len(m.static_materials))
        record['collision']=api.get_simple_collision_count(m)
    except Exception as e:result['errors'][path]=repr(e)
for folder,name in [('VenomBite_R5','VB05'),('VectorCalibration_R4','DEB01')]:
    for suffix in ['BC','N','ORM']:
        path='/Game/Weapons/PitViper2011/'+folder+'/Textures/T_'+name+'_'+suffix
        try:
            t=u.load_asset(path)
            result['textures'][path]=dict(w=t.blueprint_get_size_x(),h=t.blueprint_get_size_y(),
                srgb=prop(t,'srgb'),compression=str(prop(t,'compression_settings')),group=str(prop(t,'lod_group')),
                max_size=prop(t,'max_texture_size'),resident=prop(t,'never_stream'))
        except Exception as e:result['errors'][path]=repr(e)
(out/'geometry_details.json').write_text(json.dumps(result,indent=2,default=str),encoding='utf8')
u.log('VIPER_DETAIL_READ '+str(result['errors']))
