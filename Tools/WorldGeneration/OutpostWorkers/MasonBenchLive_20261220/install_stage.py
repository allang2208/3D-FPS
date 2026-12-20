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
box(-41.25,-34.,58.1,41.25,14.3,78.195)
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
att_name='ATT_QRY_MasonTap'
att=u.load_asset(dst+'/'+att_name) if E.does_asset_exist(dst+'/'+att_name) else tools.create_asset(att_name,dst,u.SoundAttenuation,u.SoundAttenuationFactory())
cfg=att.get_editor_property('attenuation')
cfg.set_editor_property('attenuate',True);cfg.set_editor_property('spatialize',True)
cfg.set_editor_property('attenuation_shape_extents',vec(165.,0.,0.))
cfg.set_editor_property('falloff_distance',2235.)
att.set_editor_property('attenuation',cfg);save(att)
name='SW_QRY_MasonTap'
task=u.AssetImportTask();task.filename=str(src/(name+'.wav'));task.destination_path=dst
task.destination_name=name;task.automated=True;task.replace_existing=True;task.save=False;task.factory=u.SoundFactory()
tools.import_asset_tasks([task])
assert task.imported_object_paths
wave=u.load_asset(dst+'/'+name)
wave.set_editor_property('attenuation_settings',att)
wave.set_editor_property('loading_behavior',u.SoundWaveLoadingBehavior.FORCE_INLINE)
save(wave)
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
assert levels.load_level(qa+'/L_ForestQuarry')
actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
def station():
 for a in actors:
    if a.get_actor_label()!='QuarryCamp_Compound':continue
    for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
        sm=c.get_editor_property('static_mesh')
        if not sm or sm.get_name() not in ('SM_QRY_ChiselStation','SM_QRY_MasonBench'):continue
        if 'QuarryCamp.Restored' not in [str(t) for t in c.get_editor_property('component_tags')]:continue
        for i in range(c.get_instance_count()):
            tf=c.get_instance_transform(i,world_space=True)
            if math.dist(V(tf.translation),[-420,-1080,186.66556])<7:yield a,c,i,tf
matches=list(station())
assert len(matches)==1,len(matches)
a,c,i,tf=matches[0]
u.log('WORKFIT scoped station '+str((c.get_name(),c.get_instance_count(),str(tf))))
assert c.get_instance_count()==1
assert abs(tf.rotation.rotator().yaw-78.)<.001
target=json.loads((w.parent/'MasonBench_20261220/scene.json').read_text())['bench_transform']
assert math.dist(V(tf.translation),target[:3])<5.01
a.modify();c.modify()
if c.get_editor_property('static_mesh')!=mesh:assert c.set_static_mesh(mesh)
tf.translation=vec(*target[:3])
assert c.update_instance_transform(i,tf,world_space=True,mark_render_state_dirty=True,teleport=True)
assert math.dist(V(c.get_instance_transform(i,world_space=True).translation),target[:3])<.01
assert levels.save_current_level()
(w/'map_save.json').write_text(json.dumps(dict(actors=len(actors),component=c.get_name(),transform=target,boxes=len(boxes),wave=wave.get_path_name()),indent=2))
u.log('WORKFIT saved L_ForestQuarry '+str(len(actors)))
