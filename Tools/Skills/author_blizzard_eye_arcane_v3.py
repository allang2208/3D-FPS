"""Headless UE5 authoring script for Blizzard Typhoon Eye Arcane Circle V3 (2026-11-29).

Imports T_BlizzardEyeArcaneV3 (2048x2048 4-channel linear BC7, sRGB=False, TA_CLAMP, TF_TRILINEAR,
TMGS_Sharpen2, never_stream=True) and authors /Game/Skills/Blizzard/TyphoonV6/M_BlizzardEyeSigil
matching the exact ArcaneCirclesV3 standard of M_ThunderLanceCircle & M_AbsoluteZeroSigil.
Run via UnrealEditor-Cmd.exe -run=pythonscript while UE is closed.
"""
import json
from datetime import datetime
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
DEST = '/Game/Skills/Blizzard/TyphoonV6'
PNG_PATH = ROOT / 'SourceAssets/ArcaneCirclesV3_20261127/T_BlizzardEyeArcaneV3.png'
HLSL_PATH = ROOT / 'SourceAssets/BlizzardSpec20261128/BlizzardEyeSigil.hlsl'
OUT_DIR = ROOT / 'SourceAssets/BlizzardSpec20261128'

EAL = u.EditorAssetLibrary
LIB = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def save_asset(asset):
    if isinstance(asset, u.Material):
        errors = [str(e) for e in LIB.recompile_material(asset)]
        if errors:
            raise RuntimeError(f'Material compile failed {asset.get_path_name()}: {errors}')
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f'Save failed {asset.get_path_name()}')
    print('BLIZZARD_EYE_ARCANE_SAVED', asset.get_path_name(), flush=True)


def import_texture():
    if not PNG_PATH.is_file():
        raise RuntimeError(f'Missing source PNG: {PNG_PATH}')
    asset_name = 'T_BlizzardEyeArcaneV3'
    asset_path = f'{DEST}/{asset_name}'
    task = u.AssetImportTask()
    task.filename = str(PNG_PATH)
    task.destination_path = DEST
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = EAL.load_asset(asset_path)
    if not tex:
        raise RuntimeError(f'Failed to load imported texture: {asset_path}')

    tex.set_editor_property('srgb', False)
    tex.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property('address_x', u.TextureAddress.TA_CLAMP)
    tex.set_editor_property('address_y', u.TextureAddress.TA_CLAMP)
    tex.set_editor_property('filter', u.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property('lod_group', u.TextureGroup.TEXTUREGROUP_EFFECTS)
    tex.set_editor_property('max_texture_size', 2048)
    tex.set_editor_property('never_stream', True)
    for enum_name in ('TMGS_SHARPEN2', 'TMGS_SHARPEN_2', 'TMGS_SHARPEN1', 'TMGS_FROM_TEXTURE_GROUP'):
        if hasattr(u.TextureMipGenSettings, enum_name):
            tex.set_editor_property('mip_gen_settings', getattr(u.TextureMipGenSettings, enum_name))
            print(f'TEX_MIP_SETTING {asset_name} -> {enum_name}', flush=True)
            break
    EAL.set_metadata_tag(tex, 'ArcaneCirclesV3.Revision', 'BlizzardEyeArcaneV3_20261129')
    save_asset(tex)
    return tex


def build_material(tex):
    name = 'M_BlizzardEyeSigil'
    path = f'{DEST}/{name}'
    mat = u.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError('Failed to create/load ' + path)

    for old in list(LIB.get_material_expressions(mat)):
        LIB.delete_material_expression(mat, old)

    mat.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('shading_model', u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('material_domain', u.MaterialDomain.MD_SURFACE)
    mat.set_editor_property('two_sided', True)
    mat.set_editor_property('disable_depth_test', False)
    mat.set_editor_property('output_translucent_velocity', False)
    mat.set_editor_property('is_translucency_velocity_from_depth', False)
    mat.set_editor_property('allow_front_layer_translucency', False)
    mat.set_editor_property('translucency_pass', u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    def node(cls, **props):
        n = LIB.create_material_expression(mat, cls)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(a, b, pin):
        if isinstance(pin, int):
            pin = str(LIB.get_material_expression_input_names(b)[pin])
        if not LIB.connect_material_expressions(a, '', b, pin):
            raise RuntimeError('Sigil wire failed ' + str(pin))

    uv = node(u.MaterialExpressionTextureCoordinate)
    tm = node(u.MaterialExpressionTime)
    progress = node(u.MaterialExpressionScalarParameter, parameter_name='Progress', default_value=1.0)
    fade = node(u.MaterialExpressionScalarParameter, parameter_name='Fade', default_value=1.0)
    pulse = node(u.MaterialExpressionScalarParameter, parameter_name='SpirePulse', default_value=0.0)
    seed = node(u.MaterialExpressionScalarParameter, parameter_name='ColorSeed', default_value=0.0)
    tex_obj = node(u.MaterialExpressionTextureObject)
    tex_obj.set_editor_property('texture', tex)

    hlsl = HLSL_PATH.read_text(encoding='utf-8')
    packed = node(u.MaterialExpressionCustom, description='BlizzardEyeSigil.ArcaneV3',
                  output_type=u.CustomMaterialOutputType.CMOT_FLOAT4, code=hlsl)
    inputs = {
        'UV': uv, 'Time': tm, 'Progress': progress, 'Fade': fade,
        'SpirePulse': pulse, 'ColorSeed': seed, 'ArcaneTex': tex_obj,
    }
    pins = []
    for k in inputs:
        p = u.CustomInput()
        p.set_editor_property('input_name', k)
        pins.append(p)
    packed.set_editor_property('inputs', pins)
    for k, src in inputs.items():
        wire(src, packed, k)

    em_rgb = node(u.MaterialExpressionComponentMask, r=True, g=True, b=True, a=False)
    op_raw = node(u.MaterialExpressionComponentMask, r=False, g=False, b=False, a=True)
    wire(packed, em_rgb, 0)
    wire(packed, op_raw, 0)

    LIB.connect_material_property(em_rgb, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.connect_material_property(op_raw, '', u.MaterialProperty.MP_OPACITY)
    EAL.set_metadata_tag(mat, 'ArcaneCirclesV3.Revision', 'BlizzardEyeArcaneV3_20261129')
    save_asset(mat)
    return mat


def main():
    EAL.make_directory(DEST)
    tex = import_texture()
    mat = build_material(tex)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    receipt = {
        'revision': 'BlizzardEyeArcaneV3_20261129',
        'saved_at': datetime.now().isoformat(),
        'texture': tex.get_path_name(),
        'material': mat.get_path_name(),
        'source_png': str(PNG_PATH),
        'hlsl': str(HLSL_PATH),
        'r_clear': 0.425,
        'band_splits': [0.585, 0.855],
    }
    (OUT_DIR / 'blizzard-eye-arcane-v3.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    print('BLIZZARD_EYE_ARCANE_V3_ALL_SAVED ' + json.dumps(receipt), flush=True)


if __name__ == '__main__':
    main()
