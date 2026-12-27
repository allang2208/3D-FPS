"""Read back the live BP and its render dependencies. Never save packages."""
import unreal as u, json
from pathlib import Path
import os
out=Path(os.environ['MONSTER_READBACK'])/'assets.json'
pg='/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard'
moth='/Game/Monsters/CrimsonAntlerMoth'
asset=u.EditorAssetLibrary
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
def get(o,k,default=None):
    try:return o.get_editor_property(k)
    except Exception:return default
def call(o,k,*a):
    try:return getattr(o,k)(*a)
    except Exception:return None
def name(o):return o.get_path_name() if o else None
def props(o,names):
    return {k:str(get(o,k)) for k in names.split()}
bp=u.load_asset('/Game/Monsters/HandBrain/BP_HandBrain')
b=u.get_default_object(bp.generated_class())
s=get(b,'spectral_assets')
data=dict(blueprint=name(b),effect=name(s),skeletal={},static={},materials={},textures={},clips={},links={})
data['defaults']=props(b,'replicates replicate_movement net_update_frequency net_cull_distance_squared magic_attack physical_attack slam_reach slam_radius howl_radius')
data['body']=props(get(b,'mesh'),'enable_update_rate_optimizations visibility_based_anim_tick_option visible_in_ray_tracing cast_shadow')
def material(m):
    if not m or name(m) in data['materials']:return name(m)
    base=call(m,'get_base_material') or m
    info=props(base,'blend_mode used_with_nanite used_with_skeletal_mesh two_sided disable_depth_test')
    info['base']=name(base)
    tex=list(call(u.MaterialEditingLibrary,'get_used_textures',base) or [])
    tex.extend(get(k,'parameter_value') for k in get(m,'texture_parameter_values',[]))
    info['textures']=[]
    for t in tex:
        if not t or name(t) in info['textures']:continue
        info['textures'].append(name(t))
        data['textures'][name(t)]=dict(size=[call(t,'blueprint_get_size_x'),call(t,'blueprint_get_size_y')],**props(t,'max_texture_size compression_settings never_stream virtual_texture_streaming lod_group srgb'))
    data['materials'][name(m)]=info
    return name(m)
for key,m in [('body',get(b,'visual_mesh')),('crown',get(b,'grasp_crown_mesh')),('corpse',u.load_asset('/Game/Monsters/SoftCorpseV1/HandBrain/SK_HandBrain_SoftCorpse')),('ghost',get(s,'hand')),('moth',u.load_asset(moth+'/SK_CrimsonAntlerMoth')),('guard',u.load_asset(pg+'/Mesh/SK_PG_Guard_Halberd'))]:
    pa=get(m,'physics_asset')
    info=dict(path=name(m),nanite=get(get(m,'nanite_settings'),'enabled'),skeleton=name(get(m,'skeleton')),physics=name(pa),lods=[],
      materials=[material(get(x,'material_interface')) for x in get(m,'materials',[])])
    for j in range(sk.get_lod_count(m)):
        info['lods'].append(dict(vertices=sk.get_num_verts(m,j),sections=sk.get_num_sections(m,j),triangles=call(sk,'get_num_triangles',m,j)))
    info['policy']=name(get(m,'lod_settings'))
    info['screens']=[str(get(item,'screen_size')) for item in get(m,'lod_info',[])]
    data['skeletal'][key]=info
for key,m in [('pebble',get(s,'pebble')),('plane',get(s,'plane')),('halberd',u.load_asset(pg+'/Weapon/SM_PG_Halberd')),('wake',u.load_asset(pg+'/FX/SM_PG_WhirlwindWake'))]:
    data['static'][key]=dict(path=name(m),nanite=get(get(m,'nanite_settings'),'enabled'),simple=call(sm,'get_simple_collision_count',m),convex=call(sm,'get_convex_collision_count',m),
       lods=[dict(triangles=call(sm,'get_number_triangles',m,i),vertices=call(m,'get_num_vertices',i)) for i in range(sm.get_lod_count(m))],
       materials=[material(get(x,'material_interface')) for x in get(m,'static_materials',[])])
for k in 'idle_clip move_clip slam_clip howl_clip sweep_left_clip sweep_right_clip grasp_clip grasp_crown_clip death_clip curl view_grip'.split():
    a=get(s if k in ('curl','view_grip') else b,k)
    data['clips'][k]=dict(path=name(a),duration=call(a,'get_play_length'),skeleton=name(get(a,'skeleton')))
for k in 'slam_sound howl_sound move_sound'.split():data['links'][k]=name(get(b,k))
for k in 'apparition fingers pulse wind dust chip'.split():data['links'][k]=material(get(s,k))
for k in 'palm_material ground_ring_material'.split():data['links'][k]=material(get(b,k))
data['tracks']=[len(get(s,k,[])) for k in ('grip_frames','escape_frames')]
for path in [pg+'/Animations/A_PG_Death',pg+'/Animations/A_PG_DeathDown']+[moth+'/Animations/AS_CrimsonAntlerMoth_'+x for x in ['Attack_AntlerRam','Attack_MeleeSweep','Attack_Dive','Attack_WingGust','Skill_Lullaby']]:
    a=u.load_asset(path)
    data['clips'][path.split('/')[-1]]=dict(path=name(a),duration=call(a,'get_play_length'),skeleton=name(get(a,'skeleton')))
data['links']['filament']=material(u.load_asset(moth+'/VFX/M_Moth_Filament_R6'))
out.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')
u.log('HBC_ASSETS '+str(out))
