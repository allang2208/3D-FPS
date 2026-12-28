"""Read saved 725 meshes, motion, audio, textures and shared optics under UE -NullRHI."""
from pathlib import Path
import sys, os, json, traceback
root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__, writes=False)
import unreal as u
work = root/'Work/AutumnPheasant_20261227'
out = work/'Closeout_R1'
base = '/Game/Weapons/OverUnder725'
def get(obj,key,default=None):
    try: return obj.get_editor_property(key)
    except Exception: return default
def path(obj):
    return obj.get_path_name().split('.')[0] if obj else None
def sub(cls):
    return u.get_editor_subsystem(cls) or u.new_object(cls)
u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
sm, sk = sub(u.StaticMeshEditorSubsystem), sub(u.SkeletalMeshEditorSubsystem)
report = {k:{} for k in ('mesh','tex','mat','anim','sound','errors','other')}
paths = {base+'/'+f.relative_to(root/'Content/Weapons/OverUnder725').with_suffix('').as_posix() for f in (root/'Content/Weapons/OverUnder725').rglob('*.uasset')}
optics = (work/'Game_R2/Source/optics_ue.json')
if not optics.exists():
    optics = Path(os.getenv('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/'AutumnPheasant_20261227/Game_R2/optics_ue.json'
paths.update(v['path'].split('.')[0] for v in json.loads(optics.read_text('utf-8-sig')).values())
paths.update(['/Game/Weapons/LPVO1to6X_20261223/Meshes/SM_VX16_ZoomRing',
              '/Game/Weapons/ThermalScope_20261223/Meshes/SM_TX800R_Selector'])
def material(m):
    if not m: return None
    b=m
    while get(b,'parent'): b=get(b,'parent')
    report['mat'][path(m)] = dict(parent=path(b),blend=str(get(b,'blend_mode')),maps=[path(get(v,'parameter_value')) for v in get(m,'texture_parameter_values',[])])
    return path(m)
def mesh(p,obj):
    rig=isinstance(obj,u.SkeletalMesh)
    editor=sk if rig else sm
    n=editor.get_lod_count(obj)
    r=report['mesh'][p]=dict(rig=rig,nanite=get(get(obj,'nanite_settings'),'enabled'),lod=n,tri=[],verts=[],screen=[],slots=[material(get(v,'material_interface')) for v in (obj.materials if rig else obj.static_materials)],rt=get(obj,'support_ray_tracing'))
    if rig:
        r.update(policy=path(get(obj,'lod_settings')),skeleton=path(get(obj,'skeleton')),physics=path(get(obj,'physics_asset')))
        mod=u.SkeletonModifier()
        if not mod.set_skeletal_mesh(obj): raise ValueError(p)
        r['bones']=[str(b) for b in mod.get_all_bone_names()]
        r['screen']=[get(get(v,'screen_size'),'default',str(get(v,'screen_size'))) for v in get(obj,'lod_info',[])]
        for i in range(n):
            r['verts'].append(sk.get_num_verts(obj,i))
            dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
            r['tri'].append(dm.get_triangle_count())
    else:
        component=u.new_object(u.StaticMeshComponent)
        component.set_static_mesh(obj)
        r.update(screen=[round(x,5) for x in sm.get_lod_screen_sizes(obj)],tri=[obj.get_num_triangles(i) for i in range(n)],verts=[sm.get_number_verts(obj,i) for i in range(n)],simple=sm.get_simple_collision_count(obj),convex=sm.get_convex_collision_count(obj),df=get(sm.get_lod_build_settings(obj,0),'distance_field_resolution_scale'),sockets=sorted(str(v) for v in component.get_all_socket_names()))
        component.set_static_mesh(None)
for p in sorted(paths):
    try:
        obj=u.load_asset(p)
        if not obj: raise ValueError('Could not load '+p)
        if isinstance(obj,(u.SkeletalMesh,u.StaticMesh)): mesh(p,obj)
        elif isinstance(obj,u.Texture2D):
            report['tex'][p]=dict(size=[obj.blueprint_get_size_x(),obj.blueprint_get_size_y()],mips=str(get(obj,'mip_gen_settings')),never=get(obj,'never_stream'),srgb=get(obj,'srgb'),compression=str(get(obj,'compression_settings')),bias=get(obj,'lod_bias'))
        elif isinstance(obj,u.MaterialInterface): material(obj)
        elif isinstance(obj,u.AnimSequence): report['anim'][p]=dict(skeleton=path(get(obj,'skeleton')),length=obj.get_play_length())
        elif isinstance(obj,u.SoundWave): report['sound'][p]=dict(duration=get(obj,'duration'),loop=get(obj,'looping'))
        else: report['other'][p]=obj.get_class().get_name()
    except Exception:
        report['errors'][p]=traceback.format_exc()
out.mkdir(exist_ok=True,parents=True)
(out/'assets.json').write_text(json.dumps(report,indent=2,default=str),'utf8')
u.log('AP725_READ '+str({k:len(v) for k,v in report.items()}))
if report['errors']: raise RuntimeError(str(list(report['errors'].items())[:2]))
