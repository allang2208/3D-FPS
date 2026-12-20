from pathlib import Path
import os,json,math,unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert project.as_posix().endswith('MasonBenchLive_20261220/Stage')
batch=project.parent.name
w=Path(os.environ.get('FPSGAME_ROOT','D:/FPS3D/FPSGAME'))/'Work/OutpostWorkers'/batch
src=Path(os.environ.get('FPSGAME_SOURCE_ASSETS','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'WorldGeneration/OutpostWorkers'/batch
qa='/Game/ForestPathStudy/VillageRegion/Quarry'
dst=qa+'/WorkersR2'
E=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
vec=u.Vector
new=dst+'/SM_QRY_MasonBench'
old=dst+'/SM_QRY_BenchCandidate'
V=lambda a:[a.x,a.y,a.z]
def save(a):
    assert a.get_path_name().startswith(dst+'/')
    assert E.save_loaded_asset(a,False)
    u.log('WORKFIT saved '+a.get_path_name())
mesh=u.load_asset(new) if E.does_asset_exist(new) else E.duplicate_asset(old,new)
assert mesh
spec=json.loads((src/'support.json').read_text())
A=u.GeometryScript_AssetUtils;Q=u.GeometryScript_MeshQueries;L=u.GeometryScript_List
dm,ok=A.copy_mesh_from_static_mesh(mesh,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
assert ok==u.GeometryScriptOutcomePins.SUCCESS
_,p,_=Q.get_all_vertex_positions(dm,False)
vs=L.convert_vector_list_to_array(p)
assert len(vs)==len(spec['original']) and max(math.dist((a.x,a.y,a.z),b) for a,b in zip(vs,spec['original']))<.002
values=[u.Vector(*row) for row in spec['new']]
u.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(dm,L.convert_array_to_vector_list(values))
opts=u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=True,enable_recompute_tangents=True,replace_materials=False)
_,ok=A.copy_mesh_to_static_mesh(dm,mesh,opts,u.GeometryScriptMeshWriteLOD())
assert ok==u.GeometryScriptOutcomePins.SUCCESS
mesh.modify()
body=mesh.get_editor_property("body_setup")
agg=body.get_editor_property("agg_geom")
for k in ("sphere_elems","sphyl_elems","convex_elems","box_elems"):agg.set_editor_property(k,[])
# World units are cm. Keep the open gap under the trestle; the slab's top follows the actual strike face.
boxes=[]
def box(x0,y0,z0,x1,y1,z1):
 b=u.KBoxElem()
 b.set_editor_property('center',vec((x0+x1)/2,(y0+y1)/2,(z0+z1)/2))
 for k,val in [('x',x1-x0),('y',y1-y0),('z',z1-z0)]:b.set_editor_property(k,float(val))
 boxes.append(b)
box(-91.,-44.,51.7,91.,44.,58.1)
box(-41.25,-34.,59.70,41.25,14.3,78.195)
for x in (-28.,28.):box(x-4.,-35.,58.10,x+4.,15.,59.70)
box(-57.,-26.,25.8,57.,26.,29.4)
box(-76.,-6.,12.1,76.,6.,26.2)
for x in [-62.,62.]:
 box(x-8.,-47.,-19.,x+8.,47.,7.)
 box(x-9.,-45.,37.,x+9.,45.,52.)
 for y in [-31.,31.]:box(x-6.25,y-10.5,-3.,x+6.25,y+10.5,43.)
agg.set_editor_property("box_elems",boxes)
body.set_editor_property("agg_geom",agg)
body.set_editor_property("collision_trace_flag",u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
mesh.set_editor_property('body_setup',body)
cook=u.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
u.GeometryScript_Collision.set_simple_collision_of_static_mesh(cook,mesh,u.GeometryScriptSetSimpleCollisionOptions())
assert len(mesh.get_editor_property('body_setup').get_editor_property('agg_geom').get_editor_property('box_elems'))==len(boxes)
save(mesh)

import unreal as u,math,json,os
from pathlib import Path
w=Path(__file__).resolve().parent
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert 'MasonBenchLive_20261220' in str(root)
qa='/Game/ForestPathStudy/VillageRegion/Quarry'
folder=qa+'/WorkersR2/'
level=qa+'/L_ForestQuarry'
assert u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(level)
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
def v(p):return [p.x,p.y,p.z]
def xf(t):
 q=t.rotation;return v(t.translation)+[q.x,q.y,q.z,q.w]+v(t.scale3d)
actions=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
part=None
actors=[]
for a in actions:
 for c in a.get_components_by_class(u.StaticMeshComponent):
    tags=list(map(str,c.get_editor_property('component_tags')))
    if 'QuarryCamp.Ruin' in tags:c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    if 'QuarryCamp.Restored' in tags and 'QuarryCamp.Solid' in tags:c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    mesh=c.get_editor_property('static_mesh')
    if not mesh:continue
    ism=isinstance(c,u.InstancedStaticMeshComponent)
    if mesh.get_name()=='SM_QRY_MasonBench':
        assert not part and ism and c.get_instance_count()==1
        part=c
    actors.append([a.get_actor_label(),c.get_name(),mesh.get_path_name(),tags,c.get_instance_count() if ism else 1])
assert part and part.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION
tf=part.get_instance_transform(0,world_space=True)
mesh=part.get_editor_property('static_mesh')
d=dict(count=len(actions),component=part.get_name(),station=xf(tf),name=mesh.get_path_name(),collision=str(part.get_collision_enabled()),nanite=mesh.get_editor_property('nanite_settings').get_editor_property('enabled'),lods=mesh.get_num_lods(),actors=actors)
body=mesh.get_editor_property('body_setup');agg=body.get_editor_property('agg_geom')
d['boxes']=[[v(b.get_editor_property('center'))]+[b.get_editor_property(k) for k in ('x','y','z')] for b in agg.get_editor_property('box_elems')]
d['flag']=str(body.get_editor_property('collision_trace_flag'))
Q=u.GeometryScript_MeshQueries;L=u.GeometryScript_List
dm,ok=u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(mesh,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
assert ok==u.GeometryScriptOutcomePins.SUCCESS
_,p,_=Q.get_all_vertex_positions(dm,False);_,t,_=Q.get_all_triangle_indices(dm,False)
d['verts']=[v(i) for i in L.convert_vector_list_to_array(p)]
d['tri']=[v(i) for i in L.convert_triangle_list_to_array(t)]
d['materials']=[x.material_interface.get_path_name() if x.material_interface else None for x in mesh.static_materials]
def ray(x,y):
 a=math.radians(78);tx,ty,tz=v(tf.translation)
 px=tx+x*math.cos(a)-y*math.sin(a);py=ty+x*math.sin(a)+y*math.cos(a)
 hits=u.SystemLibrary.line_trace_multi_for_objects(world,u.Vector(px,py,tz+143),u.Vector(px,py,tz-35),[u.ObjectTypeQuery.ECC_WORLD_STATIC,u.ObjectTypeQuery.ECC_WORLD_DYNAMIC],False,[],u.DrawDebugTrace.NONE,True)
 return [str(h.to_tuple())[:660] for h in hits or []]
d['surface']=ray(5,-28);d['stand']=ray(0,-83);d['top']=ray(47,-15)
snd=u.load_asset(folder+'SW_QRY_MasonTap');clip=u.load_asset(folder+'A_WF2_Bench_ChiselStone')
d.update(audio=snd.get_path_name(),duration=snd.get_editor_property('duration'),attenuation=snd.get_editor_property('attenuation_settings').get_path_name(),clip=clip.get_path_name(),seconds=clip.get_play_length())
shard=u.load_asset('/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip04')
d['chip']=shard.get_path_name();d['chip_size']=v(shard.get_bounds().box_extent)
(w/'stage_seated.json').write_text(json.dumps(d,indent=1))
u.log('WORKFIT saved '+str([d['count'],d['station'],len(d['verts']),len(d['boxes']),d['seconds'],d['duration'],d['chip_size']]))
