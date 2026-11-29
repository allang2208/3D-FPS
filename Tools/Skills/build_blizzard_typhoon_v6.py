"""Author Blizzard's TyphoonV6 spiral storm cloud with a clear hollow central eye.

Only writes /Game/Skills/Blizzard/TyphoonV6. Existing ChargedV3/StormV2/Normandy assets
remain read-only sources. Run via UnrealEditor-Cmd.exe -run=pythonscript while UE is closed.
"""
import json
import sys
from datetime import datetime
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.project_dir())
sys.path.insert(0, str(ROOT / 'Tools/Skills'))
from build_fireball_assets import API, LIB, ref, emitters, setdata, put, assignments, save, CREATED
from build_fireball_flames import trim, FLOAT, VEC2, VEC3, POSITION, COLOR
from build_fireball_flight import user_parameter, expression
from build_blizzard_charged_v3 import cloud_lifecycle
import build_blizzard_storm_cloud as storm

DEST = '/Game/Skills/Blizzard/TyphoonV6'
EAL = u.EditorAssetLibrary
SRC_MAT = '/Game/Skills/Blizzard/ChargedV3/MI_BlizzardStormCloud'
OUT_DIR = ROOT / 'SourceAssets/BlizzardSpec20261128'


def own(source, name):
    path = DEST + '/' + name
    obj = u.load_asset(path) if EAL.does_asset_exist(path) else EAL.duplicate_asset(source, path)
    if not obj:
        raise RuntimeError('Missing TyphoonV6 source: ' + source)
    return obj


def build_materials():
    # Base spiral storm cloud material (soft radial boundary & animated rolling noise)
    base_mi = own(SRC_MAT, 'MI_TyphoonStormCloud')
    for k, v in {
        'Opacity': 1.35,
        'Fade': 14.0,
        'DistanceFade_Distance': 10.0,
        'DistanceFade_FallOff': 22.0,
        'Cloud_Speed': 0.13,
        'AdditionalNoise_SpeedX': 0.075,
        'AdditionalNoise_SpeedY': 0.105,
    }.items():
        LIB.set_material_instance_scalar_parameter_value(base_mi, k, v)
    LIB.set_material_instance_vector_parameter_value(base_mi, 'BaseColor', u.LinearColor(1.0, 1.0, 1.0, 1.0))
    LIB.update_material_instance(base_mi)
    save(base_mi)

    # Crisp icy eyewall rim & upper spiral cirrus material
    eye_mi = own(SRC_MAT, 'MI_TyphoonEyewallCloud')
    for k, v in {
        'Opacity': 1.48,
        'Fade': 12.0,
        'DistanceFade_Distance': 8.0,
        'DistanceFade_FallOff': 18.0,
        'Emissive_Multiplier': 0.05,
        'Cloud_Speed': 0.16,
        'AdditionalNoise_SpeedX': 0.095,
        'AdditionalNoise_SpeedY': -0.12,
    }.items():
        LIB.set_material_instance_scalar_parameter_value(eye_mi, k, v)
    LIB.set_material_instance_vector_parameter_value(eye_mi, 'BaseColor', u.LinearColor(0.92, 0.98, 1.0, 1.0))
    LIB.update_material_instance(eye_mi)
    save(eye_mi)
    return base_mi, eye_mi


def add_typhoon_layer(system, mat, name, count, lifecycle, pos_expr, size_expr, rot_expr, color_expr):
    for script in ['ParticleSpawnScript', 'ParticleUpdateScript']:
        EAL.remove_metadata_tag(system, 'Fireball.Assignments.' + name + '.' + script)
    API.call_method('AddEmitter', (system, u.load_asset('/Game/NiagaraExamples/FX_Explosions/Emitters/NE_Core'), name))
    trim(system, name, {
        'EmitterUpdateScript': ['EmitterState'],
        'ParticleSpawnScript': ['InitializeParticle'],
        'ParticleUpdateScript': ['ParticleState'],
    })
    setdata('SetEmitterData', u.NiagaraExt_EmitterData, ref(system, name), {
        'bLocalSpace': False,
        'SimTarget': 'CPUSim',
        'CalculateBoundsMode': 'Dynamic',
        'bInterpolatedSpawning': False,
        'InterpolatedSpawnMode': 'NoInterpolation',
    })
    setdata('SetRendererData', u.NiagaraExt_RendererData, ref(system, name, renderer=0), {
        'Material': mat.get_path_name(),
        'MaterialUserParamBinding': {'Parameter': {'Name': 'None'}},
        'SubImageSize': {'X': 1, 'Y': 1},
        'bSubImageBlend': False,
        'Alignment': 'Unaligned',
        'FacingMode': 'FaceCamera',
        'SortMode': 'ViewDepth',
        'bCastShadows': False,
        'CutoutTexture': None,
        'bUseMaterialCutoutTexture': False,
        'MotionVectorSetting': 'Disable',
    })
    for key, val in lifecycle.items():
        put(system, name, 'EmitterUpdateScript', 'EmitterState', key, val,
            '/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum')
    expression(system, name, 'EmitterUpdateScript', 'EmitterState', 'Loop Duration', 'max(.6,User.StormDuration+.6)')
    API.call_method('AddModule', (ref(system, name, 'EmitterUpdateScript'),
                                  u.load_asset('/Niagara/Modules/Emitter/SpawnBurst_Instantaneous')))
    expression(system, name, 'EmitterUpdateScript', 'SpawnBurst_Instantaneous', 'Spawn Count',
               f'floor({count}*(1-saturate(User.DetailReduction)*.25)+.5)')
    put(system, name, 'EmitterUpdateScript', 'SpawnBurst_Instantaneous', 'Spawn Time', '(Value=0)')

    spawn = {
        'Particles.Lifetime': (FLOAT, 'max(.6,User.StormDuration+.6)'),
        'Particles.Position': (POSITION, pos_expr),
        'Particles.SpriteSize': (VEC2, size_expr),
        'Particles.SpriteRotation': (FLOAT, rot_expr),
        'Particles.Color': (COLOR, color_expr),
        'Particles.SubImageIndex': (FLOAT, '0'),
    }
    update = {k: v for k, v in spawn.items() if k != 'Particles.Lifetime'}
    assignments(system, name, 'ParticleSpawnScript', spawn)
    assignments(system, name, 'ParticleUpdateScript', update)


def build_typhoon_system(base_mi, eye_mi):
    system = own(storm.TEMPLATE, 'NS_BlizzardTyphoonCloud')
    for en in emitters(system):
        API.call_method('RemoveEmitter', (ref(system, en),))
    for key, typ in [
        ('CurrentPosition', POSITION), ('Side', VEC3), ('Up', VEC3),
        ('SurfaceNormal', VEC3), ('Wind', VEC3),
        ('RadiusX', FLOAT), ('RadiusY', FLOAT),
        ('CloudHeight', FLOAT), ('CloudThickness', FLOAT),
        ('StormDuration', FLOAT), ('CloudEmission', FLOAT),
        ('Strength', FLOAT), ('DetailReduction', FLOAT),
    ]:
        user_parameter(system, key, typ)
    expression(system, '', 'SystemUpdateScript', 'SystemState', 'Loop Duration', 'max(.6,User.StormDuration+.6)')
    lifecycle = cloud_lifecycle()

    # Deterministic per-particle hashes
    b = 'frac(float(Particles.UniqueID)*.754877666)'
    c = 'frac(float(Particles.UniqueID)*.569840296)'
    rad_r = 'max(User.RadiusX,User.RadiusY)'
    thick = 'max(40.0,User.CloudThickness)'
    # Spin-up expansion over first 0.45s
    bloom = 'saturate(.60+Particles.Age*.90)'
    # Cohesive rigid-body typhoon rotation (0.78 rad/s) so the 3 spiral arms NEVER shear apart over 14.5s!
    spin = '(Particles.Age*.78)'

    # 1) TyphoonEyewall (36): dense luminous frost-slate eyewall strictly outside r=0.47R -> unmistakable open central eye!
    ew_theta = f'((float(Particles.UniqueID)/36.0)*6.2831853+{spin}+.05*sin(Particles.Age*1.5+{c}*6.283))'
    ew_r = f'((.48+{b}*.09)*{bloom})'
    ew_w = f'({rad_r}*(.30+{c}*.09))'
    ew_h = f'min(({ew_w})*.86,({thick})*.68)'
    ew_pos = (
        f'User.CurrentPosition+(User.Side*cos({ew_theta})*User.RadiusX+User.Up*sin({ew_theta})*User.RadiusY)*({ew_r})'
        f'+User.SurfaceNormal*(User.CloudHeight-({thick})*(.24+{c}*.16)+({thick})*.05*sin(Particles.Age*1.4+{c}*6.283))'
    )
    ew_size = f'float2(({ew_w})*(1+.04*sin(Particles.Age*1.2+{c}*6.283)),{ew_h})'
    ew_rot = f'({c}*360.0-Particles.Age*(36.0+{b}*14.0))'
    ew_col = f'float4(.28+{c}*.06,.36+{c}*.07,.45+{c}*.08,.90*saturate(User.Strength))'
    add_typhoon_layer(system, eye_mi, 'TyphoonEyewall', 36, lifecycle, ew_pos, ew_size, ew_rot, ew_col)

    # 2) EyewallDarkLip (30): deep storm-navy collar directly under eyewall for crisp eye silhouette from ground FPS view
    dl_theta = f'((float(Particles.UniqueID)/30.0)*6.2831853+.10+{spin})'
    dl_r = f'((.52+{b}*.10)*{bloom})'
    dl_w = f'({rad_r}*(.34+{c}*.09))'
    dl_h = f'min(({dl_w})*.82,({thick})*.64)'
    dl_pos = (
        f'User.CurrentPosition+(User.Side*cos({dl_theta})*User.RadiusX+User.Up*sin({dl_theta})*User.RadiusY)*({dl_r})'
        f'+User.SurfaceNormal*(User.CloudHeight-({thick})*(.68+{c}*.12))'
    )
    dl_size = f'float2({dl_w},{dl_h})'
    dl_rot = f'({c}*360.0-Particles.Age*(28.0+{b}*10.0))'
    dl_col = f'float4(.052,.072,.104,.94*saturate(User.Strength))'
    add_typhoon_layer(system, base_mi, 'EyewallDarkLip', 30, lifecycle, dl_pos, dl_size, dl_rot, dl_col)

    # 3) SpiralBandsMain (60): 3 continuous, fuller billowing logarithmic typhoon spiral arms (r=0.52R -> 1.24R, zero beads!)
    s_arm = 'floor(fmod(float(Particles.UniqueID),3.0))'
    s_u = '((floor(float(Particles.UniqueID)/3.0)+.5)/20.0)'
    s_r = f'((.52+{s_u}*.72+({b}-.5)*.07)*{bloom})'
    s_theta = f'({s_arm}*2.0943951-{s_u}*2.55+({c}-.5)*.14+{spin})'
    s_w = f'({rad_r}*(.44-{s_u}*.10+{c}*.08))'
    s_h = f'min(({s_w})*.86,({thick})*(.72-{s_u}*.22))'
    s_pos = (
        f'User.CurrentPosition+(User.Side*cos({s_theta})*User.RadiusX+User.Up*sin({s_theta})*User.RadiusY)*({s_r})'
        f'+User.SurfaceNormal*(User.CloudHeight-({thick})*(.32+{s_u}*.24+{c}*.08))'
    )
    s_size = f'float2(({s_w})*(1+.035*sin(Particles.Age*1.0+{c}*6.283)),{s_h})'
    s_rot = f'({c}*360.0-Particles.Age*(26.0+{b}*10.0))'
    s_alpha = f'(saturate(1-{s_u}*.88)*saturate(1-{s_u}*.45)*.92*saturate(User.Strength))'
    s_col = f'float4(.11+.06*(1-{s_u}),.15+.07*(1-{s_u}),.20+.08*(1-{s_u}),{s_alpha})'
    add_typhoon_layer(system, base_mi, 'SpiralBandsMain', 60, lifecycle, s_pos, s_size, s_rot, s_col)

    # 4) SpiralBandsUnderbelly (42): brooding dark underside fused seamlessly under the 3 spiral arms
    u_arm = 'floor(fmod(float(Particles.UniqueID),3.0))'
    u_u = '((floor(float(Particles.UniqueID)/3.0)+.5)/14.0)'
    u_r = f'((.54+{u_u}*.60+({b}-.5)*.06)*{bloom})'
    u_theta = f'({u_arm}*2.0943951-{u_u}*2.40-.18+({c}-.5)*.12+{spin})'
    u_w = f'({rad_r}*(.42-{u_u}*.08+{c}*.07))'
    u_h = f'min(({u_w})*.82,({thick})*(.66-{u_u}*.18))'
    u_pos = (
        f'User.CurrentPosition+(User.Side*cos({u_theta})*User.RadiusX+User.Up*sin({u_theta})*User.RadiusY)*({u_r})'
        f'+User.SurfaceNormal*(User.CloudHeight-({thick})*(.74-{u_u}*.12+{c}*.06))'
    )
    u_size = f'float2({u_w},{u_h})'
    u_rot = f'({c}*360.0-Particles.Age*(22.0+{b}*8.0))'
    u_alpha = f'(saturate(1-{u_u}*.82)*.88*saturate(User.Strength))'
    u_col = f'float4(.046,.064,.094,{u_alpha})'
    add_typhoon_layer(system, base_mi, 'SpiralBandsUnderbelly', 42, lifecycle, u_pos, u_size, u_rot, u_col)

    # 5) FrostSpiralRibbons (30): soft frosty pale-cyan cirrus crest ribbons riding along the 3 spiral arms
    f_arm = 'floor(fmod(float(Particles.UniqueID),3.0))'
    f_u = '((floor(float(Particles.UniqueID)/3.0)+.5)/10.0)'
    f_r = f'((.47+{f_u}*.74+({b}-.5)*.05)*{bloom})'
    f_theta = f'({f_arm}*2.0943951-{f_u}*2.65+.14+{spin})'
    f_w = f'({rad_r}*(.36-{f_u}*.08+{c}*.06))'
    f_h = f'min(({f_w})*.84,({thick})*(.54-{f_u}*.14))'
    f_pos = (
        f'User.CurrentPosition+(User.Side*cos({f_theta})*User.RadiusX+User.Up*sin({f_theta})*User.RadiusY)*({f_r})'
        f'+User.SurfaceNormal*(User.CloudHeight-({thick})*(.14+{f_u}*.20))'
    )
    f_size = f'float2({f_w},{f_h})'
    f_rot = f'({c}*360.0-Particles.Age*(32.0+{b}*12.0))'
    f_alpha = f'(saturate(1-{f_u}*.90)*.62*saturate(User.Strength))'
    f_col = f'float4(.38,.50,.62,{f_alpha})'
    add_typhoon_layer(system, eye_mi, 'FrostSpiralRibbons', 30, lifecycle, f_pos, f_size, f_rot, f_col)

    system.set_editor_property('fixed_bounds', u.Box(min=u.Vector(-1800, -1800, -120), max=u.Vector(1800, 1800, 1600)))
    if not u.RainAssetEditor.compile_rain(system, True):
        raise RuntimeError('NS_BlizzardTyphoonCloud Niagara compile failed')
    state = API.call_method('GetSystemCompileState', (system,)).get_editor_property('value')
    if state.get_editor_property('has_errors') or state.get_editor_property('is_compiling'):
        raise RuntimeError('NS_BlizzardTyphoonCloud compile state error: ' + state.export_text())
    save(system)
    return system, state.export_text()


def main():
    EAL.make_directory(DEST)
    base_mi, eye_mi = build_materials()
    system, compile_state = build_typhoon_system(base_mi, eye_mi)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    receipt = {
        'revision': 'BlizzardTyphoonV6_R2_20261129',
        'saved_at': datetime.now().isoformat(),
        'saved_assets': list(CREATED),
        'system': system.get_path_name(),
        'emitters': ['TyphoonEyewall(36)', 'EyewallDarkLip(30)', 'SpiralBandsMain(60)', 'SpiralBandsUnderbelly(42)', 'FrostSpiralRibbons(30)'],
        'total_particles': 198,
        'eye_inner_clear_ratio': 0.31,
        'cohesive_spin_rad_per_sec': 0.78,
        'compile_state': compile_state,
    }
    (OUT_DIR / 'typhoon-v6-assets.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    print('BLIZZARD_TYPHOON_V6_SAVED ' + json.dumps(receipt))


if __name__ == '__main__':
    main()
