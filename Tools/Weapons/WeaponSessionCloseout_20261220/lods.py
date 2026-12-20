import unreal as u,json,os
from pathlib import Path
W=Path(os.environ['PISTOL_JOB'])
step=os.environ['PISTOL_STEP']
stage=Path('F:/FPSGAMEData/ArtProduction/WeaponSessionCloseout_20261220/Stage')
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise ValueError('private only')
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def pose(asset):
    s=asset.find_socket('MagazineExit')
    if not s:return None
    p=s.get_editor_property('relative_location');q=s.get_editor_property('relative_rotation');r=s.get_editor_property('relative_scale')
    return [p.x,p.y,p.z,q.pitch,q.yaw,q.roll,r.x,r.y,r.z]
def inspect(a):
    lod=sm.get_lod_count(a);g=a.get_editor_property('body_setup').get_editor_property('agg_geom')
    return dict(lods=lod,nanite=a.get_editor_property('nanite_settings').enabled,
                tris=[a.get_num_triangles(i) for i in range(lod)],screen=list(sm.get_lod_screen_sizes(a)),exit=pose(a),
                collision=[len(g.get_editor_property(s)) for s in ('box_elems','sphere_elems','sphyl_elems','convex_elems')],
                slots=[[str(x.material_slot_name),x.material_interface.get_path_name() if x.material_interface else None] for x in a.static_materials])
out={}
for key,j in json.loads((W/'lod_jobs.json').read_text('utf8')).items():
    a=u.load_asset(key)
    if not a:raise RuntimeError(key)
    base=inspect(a)
    if step=='lod_build' and base['lods']==1:
        settings=u.StaticMeshReductionOptions()
        settings.auto_compute_lod_screen_size=False
        settings.reduction_settings=[u.StaticMeshReductionSettings(screen_size=size,percent_triangles=ratio) for size,ratio in zip(j['lods'],(1.,.47,.195))]
        sm.set_lods(a,settings);sm.set_lod_screen_sizes(a,j['lods'])
        if not u.EditorAssetLibrary.save_loaded_asset(a,False):raise RuntimeError(key)
    out[key]=base
    (W/(step+'.json')).write_text(json.dumps(out,indent=1),'utf8')
u.log('SESSION_AUDIT '+step+' '+str(len(out)))
