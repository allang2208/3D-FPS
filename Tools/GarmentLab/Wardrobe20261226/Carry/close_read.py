"""Read-only inspection in the GuardStage host. No save or rebuild calls."""
import unreal as u,sys,struct,gc,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from base import *
W=work/'Close27'
root=review/'Carry/Close27'
plan=read(W/'manifest.json')
out=root/'loaded.json'
cache=read(out)if out.is_file() else {}
if cache.get('run')!=plan['run']:cache=dict(run=plan['run'],meshes={},materials={},textures={},errors={})
M=cache['meshes'];A=cache['materials'];T=cache['textures']
def prop(obj,k,default=None):
    try:return obj.get_editor_property(k)
    except Exception:return default
def path(a):return a.get_path_name()if a else ''
def tex(t):
    if not isinstance(t,u.Texture2D):return ''
    name=path(t)
    if name not in T:
        T[name]=dict(w=t.blueprint_get_size_x(),h=t.blueprint_get_size_y(),max=prop(t,'max_texture_size'),group=str(prop(t,'lod_group')),bias=prop(t,'lod_bias'),never=prop(t,'never_stream'),virtual=prop(t,'virtual_texture_streaming'),mips=str(prop(t,'mip_gen_settings')),compression=str(prop(t,'compression_settings')),srgb=prop(t,'srgb'))
    return name
def material(m):
    if not m:return ''
    name=path(m)
    if name in A:return name
    b=m.get_base_material()
    if not b:raise ValueError(name)
    ls=set()
    if b!=m:ls.update(A[material(b)]['textures'])
    else:
        for t in u.MaterialEditingLibrary.get_used_textures(b):ls.add(tex(t))
    inst=m
    while isinstance(inst,u.MaterialInstanceConstant):
        for t in prop(inst,'texture_parameter_values',[]):ls.add(tex(prop(t,'parameter_value')))
        inst=prop(inst,'parent')
    A[name]=dict(base=path(b),nanite=prop(b,'used_with_nanite'),skinned=prop(b,'used_with_skeletal_mesh'),two_sided=prop(b,'two_sided'),blend=str(prop(b,'blend_mode')),textures=sorted(ls-{''}))
    return name
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)or u.new_object(u.SkeletalMeshEditorSubsystem)
X=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)or u.new_object(u.StaticMeshEditorSubsystem)
def levels(k,d,obj):
    # Existing immutable UE readback is reusable only with an identical package digest.
    src=work/'Mesh'/(k+'.bin');metadata=src.with_suffix('.json')
    cached=src.exists() and metadata.exists()and read(metadata)['sha256']==d['sha256']
    if not cached:
        src=W/'readback.bin'
        if not u.GuardPoseLibrary.dump_wear(obj,str(src)):raise RuntimeError('no mesh readback')
    data=[]
    with src.open('rb')as f:
        def i():return struct.unpack('<i',f.read(4))[0]
        assert i()==2601
        for _ in range(i()):f.seek(i()+44,1)
        for _ in range(i()):
            screen,tris,uv,vertices,ni,ns=struct.unpack('<f5i',f.read(24))
            active=0
            for _ in range(ns):
                sec=struct.unpack('<6i',f.read(24))
                if sec[-1]==0 and sec[2]:active+=1
            f.seek(vertices*32+ni*4,1);f.seek(i()*12,1)
            data.append(dict(screen=round(screen,6),tris=tris,source_or_render=ni//3,vertices=vertices,sections=active,uv=uv))
        assert f.tell()==src.stat().st_size
    return data,cached
def load(k,d):
    ref=d['ref'];obj=u.load_asset(ref)
    if not obj:raise ValueError(ref)
    skin=isinstance(obj,u.SkeletalMesh)
    assert skin or isinstance(obj,u.StaticMesh)
    kind='SK' if skin else 'SM'
    ns=obj.get_editor_property('nanite_settings')
    n=(S if skin else X).get_lod_count(obj)
    L,matched=levels(k,d,obj)
    if n!=len(L):raise ValueError((ref,n,len(L)))
    row=dict(ref=ref,sha256=d['sha256'],kind=kind,nanite=ns.get_editor_property('enabled'),fallback=prop(ns,'fallback_percent_triangles'),target=str(prop(ns,'fallback_target')),rt=prop(obj,'support_ray_tracing'),lods=L,matched=matched)
    if skin:
        row.update(skeleton=path(obj.skeleton),physics=path(prop(obj,'physics_asset')),cloth=len(prop(obj,'mesh_clothing_assets',[])))
        for j,l in enumerate(L):l['render_vertices']=S.get_num_verts(obj,j)
    else:
        bs=prop(obj,'body_setup')
        row.update(simple=X.get_simple_collision_count(obj),convex=X.get_convex_collision_count(obj),collision=str(prop(bs,'collision_trace_flag')),df=prop(obj,'generate_mesh_distance_field'))
        for j,l in enumerate(L):
            l['render_vertices']=X.get_number_verts(obj,j)
            l['actual']=obj.get_num_triangles(j)
            l['distance_field_scale']=prop(X.get_lod_build_settings(obj,j),'distance_field_resolution_scale')
    row['slots']=[material(slot.material_interface)for slot in (obj.materials if skin else obj.static_materials)]
    return row
def run():
    entries=sorted(plan['assets'].items(),key=lambda r:(r[1].get('type')!='StaticMesh',r[1]['ref']))
    for i,(k,d)in enumerate(entries):
        if M.get(k,{}).get('sha256')==d['sha256']:continue
        try:
            M[k]=load(k,d);cache['errors'].pop(k,None)
        except Exception:
            e=traceback.format_exc();cache['errors'][k]=e
            u.log_warning('CARRY_QA_ERROR '+e)
            if len(cache['errors'])>=5:save(out,cache);raise
        if i%20==0 or i in [1,4,10]:
            save(out,cache);gc.collect();u.GuardPoseLibrary.free_batch()
            u.log('CARRY_READBACK %d/%d mats=%d textures=%d'%(len(M),len(entries),len(A),len(T)))
    save(out,cache)
    if cache['errors']:raise ValueError(cache['errors'])
    u.log('CARRY_CLOSE_COMPLETE '+str(len(M)))
run()
