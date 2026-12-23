"""UE 5.8 Game R3 Importer for PX-20 (prism_scope_2x, 4 meshes / 17 weapons) & HX-10 (holographic, 9 meshes / 20 weapons).
Follows FPSGAME Attachment 4K PBR Upgrade Contracts strictly:
  - Isolated packages: /Game/Weapons/PrismScope2X_20261223/ and /Game/Weapons/Holographic_20261223/
  - replace_existing=True on ALL textures & meshes (never skips stale assets!)
  - used_with_static_lighting=True on ALL opaque materials (Housing & Controls)
  - 3 explicit Non-Nanite LODs [1.0, 0.072, 0.032], NoCollision, MikkTSpace tangents
  - All 4 exact ballistic sockets (SightRear, SightFront, SightUp, AimCenter) verified post-author
  - Exact material slot naming on PX-20 ('Scope2X_Glass', 'Scope2X_Reticle') for ScopeOpticalPresentation::ResolveFittedGlass
  - Analytical SDF Custom HLSL Unlit Additive shader on M_HX10_Reticle (65/1 MOA segmented ring + ticks + 7m CQB hold-under dot!)
  - Rebuilds M_PhysicalScopeLens (after SHA-256 backup!) with upgraded Reticle.hlsl / ReticleInk.hlsl family==2 CQB-BDC!
"""
from pathlib import Path
import unreal as u, os, json, shutil, hashlib, runpy

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Texture 0')

PX_SRC = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PrismScope2X_20261223\Model_R2')
HX_SRC = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Holographic_20261223\Model_R2')
PX_BASE = '/Game/Weapons/PrismScope2X_20261223'
HX_BASE = '/Game/Weapons/Holographic_20261223'

saved_packages = []

def persist(obj):
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError('Save failed: ' + obj.get_path_name())
    saved_packages.append(obj.get_path_name().split('.')[0])
    return obj

def import_task(fn, dst_path, dst_name, opt=None):
    item = u.AssetImportTask()
    item.filename = str(fn)
    item.destination_name = dst_name
    item.destination_path = dst_path
    item.automated = True
    item.replace_existing = True
    item.replace_existing_settings = True
    item.save = False
    if opt:
        item.options = opt
        item.factory = u.FbxFactory()
    A.import_asset_tasks([item])
    if not item.imported_object_paths:
        raise RuntimeError('Import failed: ' + str(fn))
    o = u.load_asset(dst_path + '/' + dst_name)
    if not o:
        raise RuntimeError('Load failed after import: ' + str(item.imported_object_paths))
    return o

def import_tex(src_dir, base, tag, group, key):
    tname = f'T_{tag}_{group}_{key}_4K'
    t = import_task(src_dir / 'Textures' / (tname + '.png'), base + '/Textures', tname)
    cap = (4096 if key != 'ORM' else 2048) if group == 'Housing' else (1024 if key == 'Emissive' else 2048)
    comp = {'NormalDX': 'TC_NORMALMAP', 'ORM': 'TC_MASKS'}.get(key, 'TC_DEFAULT')
    t.set_editor_property('compression_settings', getattr(u.TextureCompressionSettings, comp))
    t.set_editor_property('srgb', key in ('BaseColor', 'Emissive'))
    t.set_editor_property('lod_group', getattr(u.TextureGroup, 'TEXTUREGROUP_WEAPON_NORMAL_MAP' if key == 'NormalDX' else 'TEXTUREGROUP_WEAPON'))
    t.set_editor_property('max_texture_size', cap)
    t.set_editor_property('never_stream', False)
    if key == 'NormalDX':
        t.set_editor_property('flip_green_channel', False)
    return persist(t)

def build_pbr_mat(base, tag, group, T, has_emissive=False):
    folder = base + '/Materials'
    name = f'M_{tag}_{group}'
    m = E.load_asset(folder + '/' + name) if E.does_asset_exist(folder + '/' + name) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property('blend_mode', u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('shading_model', u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('two_sided', False)
    m.set_editor_property('used_with_static_lighting', True)

    def node(kind, **kw):
        n = L.create_material_expression(m, getattr(u, 'MaterialExpression' + kind), -400, 0)
        for k, v in kw.items():
            n.set_editor_property(k, v)
        return n
    def wire(a, b, pin='', out=''):
        if not L.connect_material_expressions(a, out, b, pin):
            raise RuntimeError(f'{name}: wire failed {b}.{pin}')
    def plug(a, prop, out=''):
        if not L.connect_material_property(a, out, getattr(u.MaterialProperty, 'MP_' + prop)):
            raise RuntimeError(f'{name}: plug failed {prop}')
    def sample(key):
        t = T[(group, key)]
        kind = {'NormalDX': 'NORMAL', 'ORM': 'MASKS'}.get(key, 'COLOR')
        return node('TextureSample', texture=t, sampler_type=getattr(u.MaterialSamplerType, 'SAMPLERTYPE_' + kind))

    plug(sample('BaseColor'), 'BASE_COLOR')
    orm = sample('ORM')
    for prop, ch in [('AMBIENT_OCCLUSION', 'R'), ('ROUGHNESS', 'G'), ('METALLIC', 'B')]:
        plug(orm, prop, ch)
    plug(sample('NormalDX'), 'NORMAL')
    if has_emissive:
        mul = node('Multiply')
        wire(sample('Emissive'), mul, 'A')
        wire(node('Constant', r=10.0), mul, 'B')
        plug(mul, 'EMISSIVE_COLOR')

    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f'Material compile error {name}: {errs}')
    return persist(m)

def build_glass_mat(base, name, tint_rgb, fres_base, fres_exp, op_mul, two_sided=True):
    folder = base + '/Materials'
    m = E.load_asset(folder + '/' + name) if E.does_asset_exist(folder + '/' + name) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property('shading_model', u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('two_sided', two_sided)
    m.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)
    fres = L.create_material_expression(m, u.MaterialExpressionFresnel, -400, 0)
    fres.set_editor_property('base_reflect_fraction', fres_base)
    fres.set_editor_property('exponent', fres_exp)
    mul = L.create_material_expression(m, u.MaterialExpressionMultiply, -200, 0)
    c_op = L.create_material_expression(m, u.MaterialExpressionConstant, -400, 120)
    c_op.set_editor_property('r', op_mul)
    L.connect_material_expressions(fres, '', mul, 'A')
    L.connect_material_expressions(c_op, '', mul, 'B')
    L.connect_material_property(mul, '', u.MaterialProperty.MP_OPACITY)
    col = L.create_material_expression(m, u.MaterialExpressionConstant3Vector, -200, -160)
    col.set_editor_property('constant', u.LinearColor(*tint_rgb, 1.0))
    L.connect_material_property(col, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f'Glass compile error {name}: {errs}')
    return persist(m)

def build_px20_fallback_reticle(base):
    """Non-ADS / 3P / Gunsmith preview CQB-BDC etched reticle (hidden automatically during ADS by ScopeOpticalPresentation!)."""
    folder = base + '/Materials'
    name = 'M_PX20_Reticle'
    m = E.load_asset(folder + '/' + name) if E.does_asset_exist(folder + '/' + name) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property('shading_model', u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('two_sided', True)
    m.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)

    uv = L.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -520, 0)
    code = r"""
float2 p = float2((UV.x - 0.5) * 2.0, (UV.y - 0.5) * 2.0);
float px = max(length(ddx(p)), length(ddy(p)));
float aa = max(px * 0.9, 0.004);
float r = length(p);
// 1. Center 2 MOA ruby dot
float dotC = 1.0 - smoothstep(0.020, 0.020 + aa, r);
// 2. Open-bottom CQB speed horseshoe (p.y > 0 is DOWN in UE UV!)
float hs = 1.0 - smoothstep(0.011, 0.011 + aa, abs(r - 0.215));
float openBot = 1.0 - smoothstep(-0.02, 0.02, p.y - abs(p.x) * 1.05);
float openTop = smoothstep(0.025, 0.045, abs(p.x)) + smoothstep(-0.02, 0.02, p.y);
hs *= saturate(openBot) * saturate(openTop);
// 3. Top needle
float topN = (1.0 - smoothstep(0.007, 0.007 + aa, abs(p.x)))
           * smoothstep(-0.35, -0.34, p.y) * (1.0 - smoothstep(-0.24, -0.23, p.y));
// 4. Subtle BDC spine & horizontal framing posts (dark etched)
float spine = (1.0 - smoothstep(0.006, 0.006 + aa, abs(p.x))) * smoothstep(0.11, 0.12, p.y) * (1.0 - smoothstep(0.92, 0.94, p.y));
float hPost = (1.0 - smoothstep(0.007, 0.007 + aa, abs(p.y))) * smoothstep(0.26, 0.27, abs(p.x)) * (1.0 - smoothstep(0.92, 0.94, abs(p.x)));
float illum = saturate(max(dotC, max(hs, topN)));
float etch = saturate(max(spine, hPost));
float alpha = saturate(max(illum, etch * 0.72));
float3 col = lerp(float3(0.02, 0.025, 0.03), float3(2.8, 0.04, 0.02), illum);
return float4(col, alpha);
"""
    pin = u.CustomInput(); pin.set_editor_property('input_name', 'UV')
    cust = L.create_material_expression(m, u.MaterialExpressionCustom, -240, 0)
    cust.set_editor_property('code', code)
    cust.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property('inputs', [pin])
    L.connect_material_expressions(uv, '', cust, 'UV')
    rgb = L.create_material_expression(m, u.MaterialExpressionComponentMask, -40, -60)
    rgb.set_editor_property('r', True); rgb.set_editor_property('g', True); rgb.set_editor_property('b', True); rgb.set_editor_property('a', False)
    alp = L.create_material_expression(m, u.MaterialExpressionComponentMask, -40, 120)
    alp.set_editor_property('r', False); alp.set_editor_property('g', False); alp.set_editor_property('b', False); alp.set_editor_property('a', True)
    L.connect_material_expressions(cust, '', rgb, '')
    L.connect_material_expressions(cust, '', alp, '')
    L.connect_material_property(rgb, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(alp, '', u.MaterialProperty.MP_OPACITY)
    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f'PX20 fallback reticle compile error: {errs}')
    return persist(m)

def build_hx10_sdf_reticle(base):
    """Razor-sharp Unlit Translucent analytical SDF 65/1 MOA holographic speed-ring + 4 ticks + 7m CQB hold-under dot!
    Uses BLEND_TRANSLUCENT (high-alpha core + soft ruby halo) so the reticle stays deep laser crimson even over bright daylight sky."""
    folder = base + '/Materials'
    name = 'M_HX10_Reticle'
    m = E.load_asset(folder + '/' + name) if E.does_asset_exist(folder + '/' + name) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property('shading_model', u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('two_sided', False)
    m.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)

    uv = L.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -520, 0)
    code = r"""
// UV in [0..1]x[0..1] over exact 23.0x23.0 mm eye-facing reticle plane centered at SightRear.
// Flip V so py > 0 is UP (12 o'clock) and py < 0 is DOWN (6 o'clock 7m CQB hold-under dot!).
float2 p = float2((UV.x - 0.5) * 2.0, (0.5 - UV.y) * 2.0);
float px = max(length(ddx(p)), length(ddy(p)));
float aa = max(px * 0.85, 0.004);
float r = length(p);
float2 ap = abs(p);

// 1. Razor-sharp 1 MOA center dot (deep ruby laser)
float rDot = max(0.022, px * 1.00);
float dDot = r - rDot;
float dotCore = 1.0 - smoothstep(-aa * 0.4, aa * 0.9, dDot);
float dotHalo = pow(1.0 - smoothstep(0.0, 0.075, max(dDot, 0.0)), 3.2);

// 2. 65 MOA Segmented Speed-Ring (R = 8.8/11.5 = 0.7652, razor-thin laser strokes)
float rRing = 0.7652;
float hwRing = max(0.0105, px * 0.65);
float dRing = abs(r - rRing) - hwRing;
float ang = atan2(ap.y, ap.x); // [0, pi/2]
float gapAng = 0.145;          // ~8.3 deg clean break around cardinal axes
float dGap = max(gapAng - ang, ang - (1.5707963 - gapAng));
float ringMask = smoothstep(0.02, -0.02, dGap);
float ringCore = (1.0 - smoothstep(-aa * 0.4, aa * 0.9, dRing)) * ringMask;
float ringHalo = pow(1.0 - smoothstep(0.0, 0.048, max(dRing, 0.0)), 3.2) * ringMask;

// 3. Four crisp inward-pointing cardinal hash ticks (12/3/6/9 o'clock)
float hwTick = max(0.0105, px * 0.65);
float tInTop = 0.574;   // (8.8 - 2.2) / 11.5
float tInBot = 0.591;   // (8.8 - 2.0) / 11.5
float tOut   = 0.843;   // (8.8 + 0.9) / 11.5
float dTickN = max(ap.x - hwTick, max(tInTop - p.y, p.y - tOut));
float dTickS = max(ap.x - hwTick, max(tInBot + p.y, -p.y - tOut));
float dTickH = max(ap.y - hwTick, max(tInTop - ap.x, ap.x - tOut));
float dTick  = min(min(dTickN, dTickS), dTickH);
float tickCore = 1.0 - smoothstep(-aa * 0.4, aa * 0.9, dTick);
float tickHalo = pow(1.0 - smoothstep(0.0, 0.044, max(dTick, 0.0)), 3.2);

// 4. 6 o'clock 7m CQB Hold-Under Micro-Dot (py = -0.4783)
float rCqb = max(0.018, px * 0.85);
float dCqb = length(p - float2(0.0, -0.4783)) - rCqb;
float cqbCore = 1.0 - smoothstep(-aa * 0.4, aa * 0.9, dCqb);
float cqbHalo = pow(1.0 - smoothstep(0.0, 0.055, max(dCqb, 0.0)), 3.2);

float core = saturate(max(max(dotCore, ringCore), max(tickCore, cqbCore)));
float halo = saturate(max(max(dotHalo, ringHalo * 0.65), max(tickHalo * 0.65, cqbHalo * 0.75)));
// Fade strictly to 0 before quad boundary so zero seam is ever possible
float edgeFade = 1.0 - smoothstep(0.92, 0.99, max(ap.x, ap.y));
// Pure saturated laser ruby with high core alpha so bright sky never washes red into pink!
float alpha = saturate(max(core * 0.96, halo * 0.28)) * edgeFade;
float3 col = lerp(float3(1.65, 0.010, 0.004), float3(3.10, 0.014, 0.004), core);
return float4(col, alpha);
"""
    pin = u.CustomInput(); pin.set_editor_property('input_name', 'UV')
    cust = L.create_material_expression(m, u.MaterialExpressionCustom, -240, 0)
    cust.set_editor_property('code', code)
    cust.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property('inputs', [pin])
    L.connect_material_expressions(uv, '', cust, 'UV')
    rgb = L.create_material_expression(m, u.MaterialExpressionComponentMask, -40, -60)
    rgb.set_editor_property('r', True); rgb.set_editor_property('g', True); rgb.set_editor_property('b', True); rgb.set_editor_property('a', False)
    alp = L.create_material_expression(m, u.MaterialExpressionComponentMask, -40, 120)
    alp.set_editor_property('r', False); alp.set_editor_property('g', False); alp.set_editor_property('b', False); alp.set_editor_property('a', True)
    L.connect_material_expressions(cust, '', rgb, '')
    L.connect_material_expressions(cust, '', alp, '')
    L.connect_material_property(rgb, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(alp, '', u.MaterialProperty.MP_OPACITY)

    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f'HX10 SDF reticle compile error: {errs}')
    return persist(m)

def import_family_meshes(src_dir, base, tag, manifest_name, mats_by_rule, expected_slots):
    manifest = json.loads((src_dir / manifest_name).read_text(encoding='utf-8'))
    for key, row in manifest['variants'].items():
        opt = u.FbxImportUI()
        opt.automated_import_should_detect_type = False
        opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_mesh = True
        opt.import_as_skeletal = False
        opt.import_materials = False
        opt.import_textures = False
        opt.import_animations = False
        opt.override_full_name = True
        d = opt.static_mesh_import_data
        d.combine_meshes = True
        d.auto_generate_collision = False
        d.remove_degenerates = False
        d.generate_lightmap_u_vs = False
        d.build_nanite = False
        d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

        fbx_paths = [src_dir / f['file'] for f in row['files']]
        asset_name = f'SM_{tag}_{key}'
        mesh = import_task(fbx_paths[0], base + '/Meshes', asset_name, opt)
        for j, p in enumerate(fbx_paths[1:], 1):
            if SM.import_lod(mesh, j, str(p)) != j:
                raise RuntimeError(f'LOD {j} import failed: {p}')
        if not SM.set_lod_screen_sizes(mesh, [1.0, 0.072, 0.032]):
            raise RuntimeError('LOD screen sizes failed: ' + asset_name)

        s_mats = mesh.get_editor_property('static_materials')
        if len(s_mats) != 4:
            raise RuntimeError(f'Expected 4 material slots on {asset_name}, got {len(s_mats)}')
        for idx, smat in enumerate(s_mats):
            sname = str(smat.material_slot_name)
            matched = None
            for substr, target_m in mats_by_rule:
                if substr.lower() in sname.lower():
                    matched = target_m
                    break
            if matched is None:
                raise RuntimeError(f'Unexpected slot name {sname} on {asset_name}')
            mesh.set_material(idx, matched)

        # Verify expected exact slot names if required (e.g. Scope2X_Glass / Scope2X_Reticle)
        slot_names = [str(x.material_slot_name) for x in mesh.get_editor_property('static_materials')]
        for req in expected_slots:
            if req not in slot_names:
                raise RuntimeError(f'Missing required slot "{req}" on {asset_name}: got {slot_names}')

        for sock_name, loc_cm in row['sockets_ue_cm'].items():
            vec = u.Vector(float(loc_cm[0]), float(loc_cm[1]), float(loc_cm[2]))
            sock = mesh.find_socket(sock_name)
            if sock:
                sock.set_editor_property('relative_location', vec)
            else:
                sock = u.StaticMeshSocket(outer=mesh)
                sock.set_editor_property('socket_name', sock_name)
                sock.set_editor_property('relative_location', vec)
                mesh.add_socket(sock)

        for sock_name in ('SightRear', 'SightFront', 'SightUp', 'AimCenter'):
            if not mesh.find_socket(sock_name):
                raise RuntimeError(f'Socket {sock_name} missing after author on {asset_name}')

        if SM.get_simple_collision_count(mesh) or SM.get_convex_collision_count(mesh):
            SM.remove_collisions(mesh)

        mesh.modify()
        persist(mesh)
        u.log(f'IMPORTED_OPTIC {base}/Meshes/{asset_name} lods={SM.get_lod_count(mesh)} slots={slot_names} sockets=4')

# ==============================================================================
# 1) IMPORT PX-20 (prism_scope_2x)
# ==============================================================================
import os as _os
_hx_only = _os.environ.get('HX10_ONLY', '0') == '1'
if not _hx_only:
    u.log('=== [1/3] IMPORTING PX-20 (/Game/Weapons/PrismScope2X_20261223) ===')
    T_px = {}
    for group, keys in (('Housing', ('BaseColor', 'NormalDX', 'ORM')), ('Controls', ('BaseColor', 'NormalDX', 'ORM', 'Emissive'))):
        for k in keys:
            T_px[(group, k)] = import_tex(PX_SRC, PX_BASE, 'PX20', group, k)
    m_px_hous = build_pbr_mat(PX_BASE, 'PX20', 'Housing',  T_px, False)
    m_px_ctrl = build_pbr_mat(PX_BASE, 'PX20', 'Controls', T_px, True)
    m_px_glas = build_glass_mat(PX_BASE, 'M_PX20_Glass', (0.045, 0.24, 0.28), 0.10, 3.6, 0.28, two_sided=True)
    m_px_ret  = build_px20_fallback_reticle(PX_BASE)
    import_family_meshes(
        PX_SRC, PX_BASE, 'PX20', 'PX20_manifest.json',
        [('Housing', m_px_hous), ('Controls', m_px_ctrl), ('Glass', m_px_glas), ('Reticle', m_px_ret)],
        expected_slots=['Scope2X_Glass', 'Scope2X_Reticle'],
    )

# ==============================================================================
# 2) IMPORT HX-10 (holographic)
# ==============================================================================
u.log('=== [2/3] IMPORTING HX-10 (/Game/Weapons/Holographic_20261223) ===')
T_hx = {}
for group, keys in (('Housing', ('BaseColor', 'NormalDX', 'ORM')), ('Controls', ('BaseColor', 'NormalDX', 'ORM', 'Emissive'))):
    for k in keys:
        T_hx[(group, k)] = import_tex(HX_SRC, HX_BASE, 'HX10', group, k)
m_hx_hous = build_pbr_mat(HX_BASE, 'HX10', 'Housing',  T_hx, False)
m_hx_ctrl = build_pbr_mat(HX_BASE, 'HX10', 'Controls', T_hx, True)
m_hx_lens = build_glass_mat(HX_BASE, 'M_HX10_Lens_AR', (0.032, 0.24, 0.21), 0.08, 3.8, 0.24, two_sided=True)
m_hx_ret  = build_hx10_sdf_reticle(HX_BASE)
import_family_meshes(
    HX_SRC, HX_BASE, 'HX10', 'HX10_manifest.json',
    [('Housing', m_hx_hous), ('Controls', m_hx_ctrl), ('Lens', m_hx_lens), ('Reticle', m_hx_ret)],
    expected_slots=[],
)

# ==============================================================================
# 3) BACKUP & REBUILD M_PhysicalScopeLens (PX-20 family==2 CQB-BDC PiP Reticle!)
# ==============================================================================
if not _hx_only:
    u.log('=== [3/3] REBUILDING M_PhysicalScopeLens (PX-20 family==2 CQB-BDC) ===')
    lens_uasset = Path(r'D:\FPS3D\FPSGAME\Content\Weapons\SharedPhysicalOptics20261030\M_PhysicalScopeLens.uasset')
    bak_dir = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PrismScope2X_20261223\Backup_BeforeReplace')
    bak_dir.mkdir(parents=True, exist_ok=True)
    bak_file = bak_dir / 'M_PhysicalScopeLens.uasset'
    if not bak_file.exists():
        shutil.copy2(lens_uasset, bak_file)
        sha = hashlib.sha256(bak_file.read_bytes()).hexdigest()
        (bak_dir / 'backup_sha256.json').write_text(json.dumps({
            'M_PhysicalScopeLens.uasset': sha,
            'source': str(lens_uasset),
        }, indent=2), encoding='utf-8')
        u.log(f'BACKED_UP M_PhysicalScopeLens.uasset sha256={sha}')

    spo_dir = Path(r'D:\FPS3D\FPSGAME\SourceAssets\SharedPhysicalOptics20261030')
    lens_mat = u.load_asset('/Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens')
    if not lens_mat:
        raise RuntimeError('Missing /Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens')
    glass_mod = runpy.run_path(str(spo_dir / 'late_glass.py'))
    glass_mod['set_picture_shader'](lens_mat, (spo_dir / 'lens.hlsl').read_text(encoding='utf-8'))
    glass_mod['configure_late_glass'](lens_mat)
    L.set_base_material_usage(lens_mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
    L.set_base_material_usage(lens_mat, u.MaterialUsage.MATUSAGE_MORPH_TARGETS, True)
    errs = L.recompile_material(lens_mat)
    if errs:
        raise RuntimeError(f'M_PhysicalScopeLens recompile failed: {errs}')
    stats = L.get_statistics(lens_mat)
    u.log(f'M_PhysicalScopeLens stats: ps={stats.num_pixel_shader_instructions} vs={stats.num_vertex_shader_instructions}')
    if stats.num_pixel_shader_instructions <= 0:
        raise RuntimeError('M_PhysicalScopeLens did not compile!')
    persist(lens_mat)

u.log(f'PX20_HX10_UE_IMPORT_DONE total_saved={len(saved_packages)}')
