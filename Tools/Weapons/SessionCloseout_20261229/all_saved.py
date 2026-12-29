from pathlib import Path
import sys, json, traceback
project=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=project: raise RuntimeError('FPSGAME host required')
work=project/'Work/WeaponSessionCloseout_20261229'
work.mkdir(parents=True,exist_ok=True)
st=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def get(o,k,default=None):
    try:return o.get_editor_property(k)
    except Exception:return default
def path(o):return o.get_path_name().split('.')[0] if o else None
out=dict(meshes={},materials={},textures={},sequences={},errors={})
def texture(o):
    key=path(o)
    if not key or key in out['textures'] or not isinstance(o,u.Texture2D):return
    out['textures'][key]=dict(size=[o.blueprint_get_size_x(),o.blueprint_get_size_y()],compression=str(get(o,'compression_settings')),srgb=get(o,'srgb'),never=get(o,'never_stream'),mips=str(get(o,'mip_gen_settings')),group=str(get(o,'lod_group')),bias=get(o,'lod_bias'),virtual=get(o,'virtual_texture_streaming'))
def mat(m):
    p=path(m)
    if not p or p in out['materials']:return p
    b=m;tex={}
    while True:
        for v in get(b,'texture_parameter_values',[]):
            o=get(v,'parameter_value')
            if o:tex[path(o)]=o
        if not get(b,'parent'):break
        b=get(b,'parent')
    try:
        for o in u.MaterialEditingLibrary.get_used_textures(b):
            if o:tex[path(o)]=o
    except Exception:pass
    for o in tex.values():texture(o)
    out['materials'][p]=dict(base=path(b),blend=str(get(b,'blend_mode')),nanite=get(b,'used_with_nanite'),two_sided=get(b,'two_sided'),textures=sorted(tex))
    return p
def read(key,scope):
    o=u.load_asset(key)
    if not o:raise RuntimeError(key)
    if isinstance(o,u.Texture2D):texture(o)
    elif isinstance(o,u.MaterialInterface):mat(o)
    elif isinstance(o,u.AnimSequence):
        out['sequences'][key]=dict(length=o.get_play_length(),skeleton=path(get(o,'skeleton')),additive=str(get(o,'additive_anim_type')))
    elif isinstance(o,u.StaticMesh):
        n=st.get_lod_count(o);body=get(o,'body_setup');agg=get(body,'agg_geom');ns=get(o,'nanite_settings');bs=st.get_lod_build_settings(o,0)
        d=dict(scope=scope,nanite=get(ns,'enabled'),fallback=get(ns,'fallback_percent_triangles'),lods=n,
               triangles=[o.get_num_triangles(i) for i in range(n)],vertices=[st.get_number_verts(o,i) for i in range(n)],
               screen=list(st.get_lod_screen_sizes(o)),sections=[o.get_num_sections(i) for i in range(n)] if hasattr(o,'get_num_sections') else [],
               collision=[len(get(agg,k,[])) for k in ('box_elems','sphere_elems','sphyl_elems','convex_elems')],trace=str(get(body,'collision_trace_flag')),
               slots=[mat(x.material_interface) for x in o.static_materials],high_tangent=get(bs,'use_high_precision_tangent_basis'),full_uv=get(bs,'use_full_precision_u_vs'),
               df=get(bs,'distance_field_resolution_scale'),rt=get(o,'support_ray_tracing'))
        source=get(o,'asset_import_data')
        if source:d['source']=source.get_first_filename()
        out['meshes'][key]=d
weapons=project/'Content/Weapons'
for scope,folder in [('SD01','TacticalDevices20260913/SD01_R2'),('M249','TacticalDevices20260913/M249_R3'),('HX10','Holographic_20261223/SteppedR5'),('optics','Holographic_20261223/Textures'),('arc','AKMBlackFalcon/R6/GunShield'),('DE50','DesertEagle/TacticalSprint_20261228/Single/Animations'),('PKM','PKM_MW19_R2/InspectReturnR1/Animations'),('PKM','PKM_MW19_R2/ReloadR9/Animations')]:
    for f in sorted((weapons/folder).rglob('*.uasset')):
        key='/Game/Weapons/'+f.relative_to(weapons).with_suffix('').as_posix()
        try:read(key,scope)
        except Exception:out['errors'][key]=traceback.format_exc()
for p in ['ExtMagContinuity20260919/SM_ExtMag_AKM40_Continuous','DroppedMagazines_20261218/SM_DropMag_akm','DroppedMagazines_20261218/SM_DropMag_a762','A762/Accessories05/Meshes/SM_A762_ext_mag','ResonanceGrip_20261220/Meshes/SM_HRX8M_AKM','ResonanceGrip_20261220/Meshes/SM_HRX8M_A762']+['AKM_MW19_R1/'+g+'/Animations/A_'+g+'_MW19_'+clip for g in ('AKM','A762') for clip in ('reload','reload_empty','reload_drum','reload_empty_drum')]:
    try:read('/Game/Weapons/'+p,'AKM40' if p.startswith('ExtMag') else 'linked')
    except Exception:out['errors'][p]=traceback.format_exc()
try:
    key725='/Game/Weapons/OverUnder725/Fittings/Meshes/SM_725_SD01'
    read(key725,'SD725')
    device=u.load_asset(key725)
    out['meshes'][key725]['sockets']={k:str(device.find_socket(k).get_editor_property('relative_location')) for k in ('Emitter','AimGuide')}
except Exception:out['errors']['725']=traceback.format_exc()
try:read('/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/tactical_secondary_shield','icon')
except Exception:out['errors']['icon']=traceback.format_exc()
(work/(Path(__file__).stem+'.json')).write_text(json.dumps(out,default=str,indent=2),'utf8')
u.log('WEAPON-CLOSEOUT '+str({k:len(v) for k,v in out.items()}))
