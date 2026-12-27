"""Rebuild only R22 in the isolated project. Preserve slot IDs and independent collision hulls."""
from pathlib import Path
import sys,re,json,traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(base/'Kit').resolve():guard(u)
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
room=read(base/'Rooms/index.json');bay=read(base/'Bay/bay.json')
source=read(base/'extract.json')
fin=read(base/'finishes.json')
frames=read(base/'uv_audit.json')
if set(room)!=set(source):raise RuntimeError('Unfinished room source')
dst=base/'imported.json'
made=read(dst) if dst.exists() else {}
fail={}
def asset(p):
    obj=u.load_asset(p)
    if not obj:raise RuntimeError('Asset missing '+p)
    return obj
def save(obj):
    if not obj.get_path_name().startswith(out+'/') or not E.save_loaded_asset(obj,False):raise RuntimeError('Save '+obj.get_path_name())
def emit(key):
    if key in ('Frame','Roof','Stone'):return asset('/Game/Props/CyberpunkBayBuildings20261022/Materials/M_DetailedBay_'+key)
    if key in ('WarmBands','AmberTerrace'):return asset('/Game/Props/CyberpunkApartmentRebuild20261022/RefinementV19/Materials/M_AP19_'+key)
    if key.startswith('Light'):return asset('/Game/Props/CyberpunkApartmentRebuild20261022/RefinementV17/Materials/MI_AP17_'+key)
    if key!='Signal':raise KeyError(key)
    dest=out+'/Materials/MI_AP22_Signal'
    mi=asset(dest) if E.does_asset_exist(dest) else A.duplicate_asset('MI_AP22_Signal',out+'/Materials',emit('LightGold'))
    L.set_material_instance_scalar_parameter_value(mi,'Gain',.86)
    L.set_material_instance_vector_parameter_value(mi,'Tint',u.LinearColor(1,.07,.023,1))
    L.update_material_instance(mi);save(mi);return mi
def collision(m,original):
    body=m.get_editor_property('body_setup')
    if not original:return []
    old=original.get_editor_property('body_setup')
    if not old:return []
    data=old.get_editor_property('agg_geom')
    body.set_editor_property('agg_geom',data.copy())
    for k in ['collision_trace_flag','phys_material','double_sided_geometry']:
        body.set_editor_property(k,old.get_editor_property(k))
    return [len(data.get_editor_property(k+'_elems')) for k in ['box','sphere','sphyl','convex']]
def build(key,row,coast=False):
    explicit=not coast and frames[key]['explicit']
    folder='Bay' if coast else 'RoomsT' if explicit else 'Rooms'
    p=out+'/'+folder+'/'+key
    file=base/folder/(key+'.fbx')
    digest=sha(file)
    if key in made and made[key]['sha']==digest and E.does_asset_exist(p):return
    t=u.AssetImportTask();t.automated=True;t.replace_existing=True;t.replace_existing_settings=True;t.save=False
    t.filename=str(file);t.destination_name=key;t.destination_path=out+'/'+folder
    opts=u.FbxImportUI();opts.automated_import_should_detect_type=False;opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh=True;opts.import_textures=False;opts.import_materials=False;opts.import_animations=False
    d=opts.static_mesh_import_data
    for k,v in dict(combine_meshes=True,convert_scene=True,convert_scene_unit=True,transform_vertex_to_absolute=True,auto_generate_collision=False,generate_lightmap_u_vs=False,import_uniform_scale=1.,remove_degenerates=True,build_nanite=False).items():
        d.set_editor_property(k,v)
    d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS if explicit else u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.normal_generation_method=u.FBXNormalGenerationMethod.MIKK_T_SPACE
    t.factory=u.FbxFactory()
    t.options=opts
    A.import_asset_tasks([t])
    m=asset(p);original=None if coast else asset(row['path'])
    slots=list(m.get_editor_property('static_materials'))
    source_slots=[] if coast else list(original.get_editor_property('static_materials'))
    mapping=[]
    for i,s in enumerate(slots):
        n=str(s.material_slot_name)
        if coast:
            role=n.split('.')[0]
            if role not in row['roles']:raise ValueError(('bay slot',key,i,n,row['roles']))
            s.material_interface=emit(role);mapping.append(role)
        else:
            match=re.fullmatch(r'S(\d{3})(?:_\d+)?',n)
            if not match:raise ValueError(('room slot',key,i,n))
            j=int(match.group(1));mapping.append(j)
            if j!=i:raise ValueError(('slot order changed',key,i,j))
            role=row['roles'][j]
            s.material_interface=asset(fin[role]['path']) if role in fin else source_slots[j].material_interface
            s.material_slot_name=source_slots[j].material_slot_name
        slots[i]=s
    if not coast:
        if sorted(mapping)!=row['used'] and len(mapping)!=len(row['slots']):raise ValueError(('incomplete',mapping,row['used']))
        slots+=source_slots[len(slots):]
    m.set_editor_property('static_materials',slots)
    ns=m.get_editor_property('nanite_settings').copy();ns.enabled=False;m.set_editor_property('nanite_settings',ns)
    cfg=S.get_lod_build_settings(m,0)
    for k,v in dict(use_mikk_t_space=True,recompute_tangents=not explicit,recompute_normals=False,use_full_precision_u_vs=True,use_high_precision_tangent_basis=True,generate_lightmap_u_vs=False).items():cfg.set_editor_property(k,v)
    S.set_lod_build_settings(m,0,cfg)
    tri=m.get_num_triangles(0)
    if not tri:raise ValueError('empty mesh '+p)
    # Distant architectural vanes depend on the full silhouette. Fewer than 13k triangles total.
    if not coast and tri>=230 and not row['proxy'] and not re.search('Glass|TVDisplay|FixtureGlass|Door_.*Leaf|WindowPane',key):
        levels=[(1.,1.),(.73,.085),(.44,.034)] if row['atlas'] else [(1.,1.),(.62,.15),(.33,.060),(.17,.019)] if tri>4500 else [(1.,1.),(.64,.108),(.36,.039)]
        red=u.StaticMeshReductionOptions();red.auto_compute_lod_screen_size=False
        red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=s) for f,s in levels]
        S.set_lods(m,red)
    hulls=collision(m,original)
    uv=S.get_num_uv_channels(m,0)
    if uv<1:raise RuntimeError('UV loss')
    b=m.get_bounding_box()
    bounds=[list(v.to_tuple()) for v in [b.min,b.max]]
    diff=0. if coast else max(abs(a-b) for a,b in zip(sum(bounds,[]),sum(source[key]['bounds'],[])))
    if diff>2.0:raise RuntimeError(('pivot or unit drift',key,bounds,source[key]['bounds']))
    save(m)
    made[key]=dict(path=p,sha=digest,mapping=mapping,slots=len(slots),hulls=hulls,uv=uv,bounds=bounds,delta_cm=diff,lods=[m.get_num_triangles(i) for i in range(S.get_lod_count(m))])
    write(dst,made)
    if len(made)%10==0:print('AP22 imported',len(made),flush=True)
for key,row in list(room.items())+[(v['name'],v) for v in bay.values()]:
    try:build(key,row,key not in room)
    except Exception:
        fail[key]=traceback.format_exc();write(base/'import_error.json',fail)
        if len(fail)>4:break
write(dst,made);write(base/'import_error.json',fail)
print('AP22 saved',len(made),'failed',len(fail))
if fail:raise RuntimeError(next(iter(fail.values())))
