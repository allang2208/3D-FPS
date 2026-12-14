"""Author Frost Arcane cryo vent smoke by reusing & extending the project's V15 muzzle smoke Niagara asset.

IMPORTANT:
- Never modifies /Game/Weapons/GunplayFX/NS_FPS_MuzzleSmokeStreamV15 or M_MuzzleSmokeLayeredV15.
- Never deletes or modifies the existing 6-Way Fluid Mist assets
  (T_M4Frost_CryoMist_6WayA/B, SM_M4Frost_MistCard, M_M4Frost_VentMist) - they remain saved & preserved!
- Outputs:
    /Game/Weapons/M4/FrostArcane_20261213/VFX/M_M4Frost_CryoSmokeV15
    /Game/Weapons/M4/FrostArcane_20261213/VFX/NS_M4Frost_CryoSmokeStream

Run via:
  UnrealEditor-Cmd.exe FPSGAME.uproject -run=pythonscript -script=... -NullRHI -NoSound -Unattended -NoSplash -nop4
"""
import json
from pathlib import Path
import unreal as u

SRC_DIR = '/Game/Weapons/GunplayFX'
DST_DIR = '/Game/Weapons/M4/FrostArcane_20261213/VFX'
LIB = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
API = u.get_default_object(u.NiagaraToolset_System)

EMITTER = 'Muzzle_Smoke'
FLOAT = '/Script/Niagara.NiagaraFloat'
VEC3 = '/Script/CoreUObject.Vector3f'
VEC4 = '/Script/CoreUObject.Vector4f'
EXPR = '/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression'


def ref(system, script='', module='', renderer=-1):
    r = u.NiagaraExt_StackItemReference()
    for k, v in dict(system=system, emitter_name=EMITTER, script_name=script,
                     module_name=module, renderer_index=renderer).items():
        r.set_editor_property(k, v)
    return r


def ensure_duplicate(src_pkg, dst_name):
    dst_path = f'{DST_DIR}/{dst_name}'
    if u.EditorAssetLibrary.does_asset_exist(dst_path):
        u.EditorAssetLibrary.delete_asset(dst_path)
    src = u.load_asset(src_pkg)
    if src is None:
        raise RuntimeError('Missing source asset: ' + src_pkg)
    u.EditorAssetLibrary.make_directory(DST_DIR)
    dup = TOOLS.duplicate_asset(dst_name, DST_DIR, src)
    if dup is None:
        raise RuntimeError('Failed to duplicate ' + src_pkg + ' -> ' + dst_path)
    return dup


def put(system, script, module, name, value, typ=FLOAT):
    if not u.RainAssetEditor.set_input(system, EMITTER, script, module, name, typ, value):
        raise RuntimeError(f'Cannot set {module}/{name}')


def expression(system, script, module, name, code):
    put(system, script, module, name, '(HlslExpression="' + code + '")', EXPR)


def smooth(start, end):
    t = f'saturate((Particles.NormalizedAge-{start})/{end-start})'
    return f'(({t})*({t})*(3-2*({t})))'


def save_asset(asset):
    if isinstance(asset, u.NiagaraSystem):
        if not u.RainAssetEditor.compile_rain(asset):
            raise RuntimeError('Niagara compile failed: ' + asset.get_path_name())
    if not u.EditorLoadingAndSavingUtils.save_packages([asset.get_outermost()], False):
        raise RuntimeError('Failed to save: ' + asset.get_path_name())
    u.log('CRYO_SMOKE_SAVED ' + asset.get_path_name())


def author_cryo_material():
    mat = ensure_duplicate(f'{SRC_DIR}/M_MuzzleSmokeLayeredV15', 'M_M4Frost_CryoSmokeV15')
    nodes = LIB.get_material_expressions(mat)
    # V4.2: Match the M4 Frost Arcane gun body's vivid glacial arcane-blue glow (0.035, 0.62, 1.00)
    # while keeping smoke airy, gossamer-thin and translucent across both daylight and dark rooms!
    pcolor = next((n for n in nodes if isinstance(n, u.MaterialExpressionParticleColor)), None)
    if pcolor is not None:
        # Ice-cyan arcane scatter matching the gun body's glowing frost louvers & top hairline seam
        # (bright glacier cyan without deep royal-blue darkening or chalky white washout).
        c_lift = LIB.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, 260)
        c_lift.set_editor_property('constant', u.LinearColor(0.34, 0.88, 1.06, 1.0))
        mul_em = LIB.create_material_expression(mat, u.MaterialExpressionMultiply, -180, 220)
        LIB.connect_material_expressions(pcolor, '', mul_em, 'A')
        LIB.connect_material_expressions(c_lift, '', mul_em, 'B')
        LIB.connect_material_property(mul_em, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        u.log('CRYO_SMOKE_MAT V4.2 wired arcane glacial-blue emissive scatter matching gun body glow')
    else:
        u.log('CRYO_SMOKE_MAT no ParticleColor node found; keeping source shading intact')

    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)
    errors = LIB.recompile_material(mat)
    if errors:
        raise RuntimeError('Cryo smoke material compile failed: ' + str(errors))
    save_asset(mat)
    return mat


def author_cryo_niagara(mat):
    system = ensure_duplicate(f'{SRC_DIR}/NS_FPS_MuzzleSmokeStreamV15', 'NS_M4Frost_CryoSmokeStream')
    v9 = u.load_asset(f'{SRC_DIR}/NS_FPS_MuzzleSmokeStreamV9')
    if v9 is None:
        raise RuntimeError('Missing reference V9 system for module tag lookup')
    rise_mod = u.EditorAssetLibrary.get_metadata_tag(v9, 'GunplayV9.Rise')
    spread_mod = u.EditorAssetLibrary.get_metadata_tag(v9, 'GunplayV9.Spread')
    u.log(f'CRYO_SMOKE_MODS rise={rise_mod} spread={spread_mod}')

    # 1. Crisp lingering lifetime (lean enough for high-density continuous sheet without sprite pileup!)
    expression(system, 'ParticleSpawnScript', 'InitializeParticle', 'Lifetime Min',
               'lerp(1.15,1.65,saturate(User.SmokeTailBlend))')
    expression(system, 'ParticleSpawnScript', 'InitializeParticle', 'Lifetime Max',
               'lerp(1.55,2.25,saturate(User.SmokeTailBlend))')

    # 2. Wide continuous-sheet fan + lower aerodynamic drag (faster/wider outward spread) + strong downward sink (-28 Z)!
    put(system, 'ParticleSpawnScript', 'AddVelocity', 'Cone Angle', '(Value=88)')
    put(system, 'ParticleUpdateScript', 'Drag', 'Drag', '(Value=1.05)')
    put(system, 'ParticleUpdateScript', rise_mod, 'Gravity', '(X=0,Y=0,Z=-28.0)', VEC3)

    # 3. Faster & broader natural isotropic diffusion expansion (quick early bloom so sprites knit into a thin continuous veil!)
    size_expr = (
        'Particles.SmokeBirthSize * float2(0.76+3.95*pow(Particles.NormalizedAge,0.64),'
        '0.76+3.95*pow(Particles.NormalizedAge,0.64))'
        ' * lerp(1.0,clamp(User.SmokeSpreadScale,1.0,3.4),' + smooth(0.02, 0.68) + ')'
    )
    expression(system, 'ParticleUpdateScript', spread_mod, 'Particles.SpriteSize', size_expr)

    # 4. Rapid feathered birth (seamless right under lower gun vents) + long delicate gossamer dissipation tail
    alpha_expr = (
        smooth(0.0, 0.08) + '*(1-' + smooth(0.24, 1.0) + ')'
        '/(1+0.45*Particles.NormalizedAge)'
    )
    expression(system, 'ParticleUpdateScript', 'ScaleColor', 'Scale Alpha', alpha_expr)

    # 5. Bind our V4.2 arcane-blue Mantaflow V15 material
    renderer = u.NiagaraExt_RendererData()
    renderer.set_editor_property('property_values', json.dumps({
        'Material': mat.get_path_name(),
        'Alignment': 'Unaligned',
        'FacingMode': 'FaceCamera',
        'SubImageSize': {'X': 1.0, 'Y': 1.0},
        'bSubImageBlend': False,
    }))
    API.call_method('SetRendererData', (ref(system, renderer=0), renderer))

    u.EditorAssetLibrary.set_metadata_tag(system, 'CryoSmoke.Source',
                                          'V4.2 Duplicated from NS_FPS_MuzzleSmokeStreamV15: gun-blue tint, thin continuous sheet, lower-half downward sink & fast wide diffusion')
    save_asset(system)
    return system


u.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([SRC_DIR, DST_DIR], force_rescan=True)
cryo_mat = author_cryo_material()
cryo_sys = author_cryo_niagara(cryo_mat)
u.log('CRYO_SMOKE_AUTHORING_COMPLETE')
