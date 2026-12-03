"""Headless UE5 asset saver for Sovereign Arcane-Templar Heavy Plate-Robe (ArcaneTemplarSet20261202).
Run via shoulder_stage.ps1 with env AT_UE_STAGE in:
  - 'surfaces'   : Import 30 PBR textures (10 materials x 3 maps) & build 10 master PBR materials + DA_AT_Armor_LOD
  - 'core'       : Save 2 Wear Helmets (StaticMesh), 4 Cuirass+Robe bases (SkeletalMesh), 2 Boots (SkeletalMesh),
                   10 Leg Armor boot-cut variants (SkeletalMesh), 10 Display/Pickup StaticMeshes, 5 UI Icon Textures
  - 'sleeves'    : Save all 24 1P Weapon-Bound Arcane-Templar Armored Sleeve SkeletalMeshes (3 LODs each)
  - 'gauntlets'  : Save all 26 1P/3P Articulated Fingered Plate Gauntlet SkeletalMeshes (3 LODs each)

After 'core', run Tools/ArcaneTemplarSet/at_bind_robe_cloth.py on FPSGAME.uproject (-nullrhi)
so BuildMageRobeDrapeForBody binds real UE5 Chaos Cloth to all 4 SK_AT_Cuirass_{Jason,Kaitlin}_{world,owner}!
"""
import gc
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys

import unreal as u

P = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(P / "Tools/ModernTacticalSet"))

SET = P / "SourceAssets/ArcaneTemplarSet20261202"
DONOR_SET = P / "SourceAssets/ModernTacticalSet20261113"
BASE_GAME = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202"
DONOR_GAME = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

POLICY_PATH = f"{BASE_GAME}/DA_AT_Armor_LOD"
REV_TAG = "ArcaneTemplarSet20261202_v25"


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(path):
    return sha_bytes(Path(path).read_bytes())


def ensure_corner_format(data):
    """Convert per-vertex normals/uv to per-triangle-corner format and normalize single-pair skin weights."""
    tris = data["triangles"]
    nrms = data["normals"]
    uvs = data["uv"]
    if nrms and isinstance(nrms[0][0], (int, float)):
        data["normals"] = [[nrms[vi] for vi in f] for f in tris]
    if uvs and isinstance(uvs[0][0], (int, float)):
        data["uv"] = [[uvs[vi] for vi in f] for f in tris]
    if "weights" in data:
        fixed_w = []
        for r in data["weights"]:
            if isinstance(r, list) and len(r) == 2 and isinstance(r[0], (int, float)) and isinstance(r[1], (int, float)):
                fixed_w.append([[int(r[0]), float(r[1])]])
            else:
                fixed_w.append(r)
        data["weights"] = fixed_w
    return data


def read_mesh(path):
    path = Path(path)
    raw = path.read_bytes()
    digest = sha_bytes(raw)
    data = json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)
    ensure_corner_format(data)
    return data, digest


def ensure_lod_policy():
    if E.does_asset_exist(POLICY_PATH):
        return u.load_asset(POLICY_PATH)
    factory = u.DataAssetFactory()
    factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
    pol = A.create_asset("DA_AT_Armor_LOD", BASE_GAME, u.SkeletalMeshLODSettings, factory)
    groups = []
    for frac, screen in ((1.0, 1.0), (0.48, 0.30), (0.20, 0.11)):
        g = u.SkeletalMeshLODGroupSettings()
        red = g.get_editor_property("reduction_settings")
        for k, v in dict(
            base_lod=0,
            num_of_triangles_percentage=frac,
            num_of_vert_percentage=frac,
            max_bones_per_vertex=8,
            enforce_bone_boundaries=True,
            merge_coincident_vert_bones=False,
            welding_threshold=0.0,
            recalc_normals=False,
            lock_edges=True,
        ).items():
            red.set_editor_property(k, v)
        g.set_editor_property("screen_size", u.PerPlatformFloat(default=screen))
        g.set_editor_property("reduction_settings", red)
        groups.append(g)
    pol.set_editor_property("lod_groups", groups)
    E.set_metadata_tag(pol, "ATRevision", REV_TAG)
    if not E.save_loaded_asset(pol, False):
        raise RuntimeError(f"Failed saving LOD policy {POLICY_PATH}")
    print("SAVED_LOD_POLICY", POLICY_PATH, flush=True)
    return pol


def import_tex(file_path, dest_folder, dest_name, channel, clamp=False):
    file_path = Path(file_path)
    digest = sha_file(file_path) + ("_clamp" if clamp else "_wrap")
    asset_path = f"{dest_folder}/{dest_name}"
    tex = E.load_asset(asset_path) if E.does_asset_exist(asset_path) else None
    if tex is not None and E.get_metadata_tag(tex, "ATSourceSHA") == digest:
        return tex
    task = u.AssetImportTask()
    task.filename = str(file_path)
    task.destination_path = dest_folder
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = E.load_asset(asset_path)
    if not tex:
        raise RuntimeError(f"Texture import failed: {file_path}")
    addr = u.TextureAddress.TA_CLAMP if clamp else u.TextureAddress.TA_WRAP
    for k, v in {
        "srgb": channel == "BaseColor",
        "flip_green_channel": channel == "NormalGL",
        "compression_no_alpha": True,
        "address_x": addr,
        "address_y": addr,
        "compression_settings": {
            "BaseColor": u.TextureCompressionSettings.TC_DEFAULT,
            "NormalGL": u.TextureCompressionSettings.TC_NORMALMAP,
            "ORM": u.TextureCompressionSettings.TC_MASKS,
        }[channel],
    }.items():
        tex.set_editor_property(k, v)
    E.set_metadata_tag(tex, "ATSourceSHA", digest)
    if not E.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving texture {asset_path}")
    print(f"SAVED_TEX {asset_path} (clamp={clamp})", flush=True)
    return tex


def save_surfaces():
    """Import 30 PBR textures & build 10 aristocratic Sovereign Arcane-Templar master materials.
    CRITICAL RULES:
      - AT_RobeSkirt: clamp=True (2K double-sided atlas U<0.5 outer velvet+gold brocade / U>0.5 inner claret silk),
        used_with_clothing=True, NO shifted macro-UV breakup, direct ORM Roughness/Metallic so metallic gold brocade & silk glint!
      - AT_GoldBrocade & AT_QuiltedSleeve: NO shifted macro-UV breakup, direct ORM Roughness/Metallic!
      - AT_PlatinumSteel / AT_BluedSteel / AT_AntiqueGold: bright aristocratic metals with subtle non-repeating macro variation
        & clean grazing edge burnish!
    """
    specs = [
        # (name, is_cloth, is_metal, clamp_uv, use_macro, use_clothing, direct_orm, spec_val, sheen_val, sheen_rgb)
        ("AT_PlatinumSteel",   False, True,  False, False, False, False, 0.62, 0.00, (0.0, 0.0, 0.0)),
        ("AT_BluedSteel",      False, True,  False, False, False, False, 0.58, 0.00, (0.0, 0.0, 0.0)),
        ("AT_AntiqueGold",     False, True,  False, False, False, False, 0.60, 0.00, (0.0, 0.0, 0.0)),
        ("AT_HelmetSteel",     False, True,  False, False, False, True,  0.65, 0.00, (0.0, 0.0, 0.0)),
        ("AT_HelmetCrownGold", False, True,  False, False, False, True,  0.64, 0.00, (0.0, 0.0, 0.0)),
        ("AT_RobeVelvet",      True,  False, False, True,  False, False, 0.22, 0.36, (0.045, 0.068, 0.088)),
        ("AT_ClaretSilk",      True,  False, False, True,  False, True,  0.40, 0.30, (0.28,  0.035, 0.065)),
        ("AT_GoldBrocade",     True,  False, False, False, False, True,  0.48, 0.20, (0.14,  0.11,  0.055)),
        ("AT_RobeSkirt",       True,  False, True,  False, True,  True,  0.34, 0.32, (0.055, 0.070, 0.090)),
        ("AT_QuiltedSleeve",   True,  False, False, False, False, True,  0.30, 0.22, (0.075, 0.078, 0.095)),
        ("AT_EbonyLeather",    False, False, False, True,  False, False, 0.48, 0.00, (0.0, 0.0, 0.0)),
        ("AT_DarkMaille",      False, True,  False, True,  False, False, 0.52, 0.00, (0.0, 0.0, 0.0)),
    ]
    tex_dest = f"{BASE_GAME}/Textures"
    mat_dest = f"{BASE_GAME}/Materials"
    saved = {"materials": {}, "textures": {}}

    def const1(mat, val, x, y):
        n = L.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
        n.set_editor_property("r", float(val))
        return n

    def const3(mat, rgb, x, y):
        n = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, x, y)
        n.set_editor_property("constant", u.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
        return n

    def op(mat, cls, a, ap, b, bp, x, y):
        n = L.create_material_expression(mat, cls, x, y)
        L.connect_material_expressions(a, ap, n, "A")
        L.connect_material_expressions(b, bp, n, "B")
        return n

    def lerp(mat, a, ap, b, bp, alpha, alp, x, y):
        n = L.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, x, y)
        L.connect_material_expressions(a, ap, n, "A")
        L.connect_material_expressions(b, bp, n, "B")
        L.connect_material_expressions(alpha, alp, n, "Alpha")
        return n

    def sat(mat, a, ap, x, y):
        n = L.create_material_expression(mat, u.MaterialExpressionSaturate, x, y)
        L.connect_material_expressions(a, ap, n, "")
        return n

    def clamp_node(mat, a, ap, lo, hi, x, y):
        n = L.create_material_expression(mat, u.MaterialExpressionClamp, x, y)
        n.set_editor_property("min_default", float(lo))
        n.set_editor_property("max_default", float(hi))
        L.connect_material_expressions(a, ap, n, "")
        return n

    for name, is_cloth, is_metal, clamp_uv, use_macro, use_clothing, direct_orm, spec_val, sheen_val, sheen_rgb in specs:
        maps = {}
        for ch in ("BaseColor", "NormalGL", "ORM"):
            fp = SET / "Textures" / f"{name}_{ch}.png"
            t = import_tex(fp, tex_dest, f"{name}_{ch}", ch, clamp=clamp_uv)
            maps[ch] = t
            saved["textures"][f"{name}_{ch}"] = t.get_path_name()

        mat_name = f"M_{name}"
        mat_path = f"{mat_dest}/{mat_name}"
        mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else None
        mat = mat or A.create_asset(mat_name, mat_dest, u.Material, u.MaterialFactoryNew())
        mat.set_editor_property("used_with_skeletal_mesh", True)
        if use_clothing:
            for prop_try in ("used_with_clothing", "b_used_with_clothing"):
                try:
                    mat.set_editor_property(prop_try, True)
                    break
                except Exception:
                    pass
        mat.set_editor_property("two_sided", False)
        mat.set_editor_property("use_material_attributes", True)
        mat.set_editor_property(
            "shading_model",
            u.MaterialShadingModel.MSM_CLOTH if is_cloth else u.MaterialShadingModel.MSM_DEFAULT_LIT,
        )
        L.delete_all_material_expressions(mat)
        attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 920, 0)
        L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)

        nodes_ch = {}
        for i, ch in enumerate(("BaseColor", "NormalGL", "ORM")):
            node = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -680, 240 * i)
            node.set_editor_property("parameter_name", ch)
            node.set_editor_property("texture", maps[ch])
            node.set_editor_property(
                "sampler_type",
                {
                    "BaseColor": u.MaterialSamplerType.SAMPLERTYPE_COLOR,
                    "NormalGL": u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
                    "ORM": u.MaterialSamplerType.SAMPLERTYPE_MASKS,
                }[ch],
            )
            nodes_ch[ch] = node

        bc_node = nodes_ch["BaseColor"]
        nm_node = nodes_ch["NormalGL"]
        orm_node = nodes_ch["ORM"]

        # World-space subtle underside gravitational shading (keeps creases anchored without dirtying bright silver!)
        vn_ws = L.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -680, -340)
        vn_z = L.create_material_expression(mat, u.MaterialExpressionComponentMask, -500, -340)
        vn_z.set_editor_property("r", False)
        vn_z.set_editor_property("g", False)
        vn_z.set_editor_property("b", True)
        L.connect_material_expressions(vn_ws, "", vn_z, "")
        neg_z = op(mat, u.MaterialExpressionMultiply, vn_z, "", const1(mat, -0.75, -480, -250), "", -340, -340)
        down_mask = sat(mat, op(mat, u.MaterialExpressionAdd, neg_z, "", const1(mat, 0.10, -340, -250), "", -200, -340), "", -80, -340)

        if use_macro:
            uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1180, 680)
            uv_scl = op(mat, u.MaterialExpressionMultiply, uv0, "", const1(mat, 0.29 if is_metal else 0.35, -1180, 760), "", -1000, 680)
            uv_off = L.create_material_expression(mat, u.MaterialExpressionConstant2Vector, -1000, 770)
            uv_off.set_editor_property("r", 0.37)
            uv_off.set_editor_property("g", 0.61)
            uv_mac = op(mat, u.MaterialExpressionAdd, uv_scl, "", uv_off, "", -840, 680)
            orm_mac = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, 700)
            orm_mac.set_editor_property("texture", maps["ORM"])
            orm_mac.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
            L.connect_material_expressions(uv_mac, "", orm_mac, "UVs")

            mac_center = 0.32 if name == "AT_PlatinumSteel" else (0.34 if is_metal else (0.43 if name == "AT_EbonyLeather" else 0.84))
            mac_delta = op(mat, u.MaterialExpressionSubtract, orm_mac, "G", const1(mat, mac_center, -460, 790), "", -340, 720)
            mac_bc_w = 0.16 if is_metal else 0.22
            mac_bc_scale = clamp_node(
                mat,
                op(mat, u.MaterialExpressionSubtract, const1(mat, 1.0, -220, 650), "",
                   op(mat, u.MaterialExpressionMultiply, mac_delta, "", const1(mat, mac_bc_w, -340, 820), "", -200, 740),
                   "", -80, 690),
                "", 0.92 if is_metal else 0.88, 1.06, 40, 690,
            )
            bc_mac = op(mat, u.MaterialExpressionMultiply, bc_node, "RGB", mac_bc_scale, "", 160, 20)
            mac_r_w = 0.10 if is_metal else 0.14
            rough_base = op(
                mat, u.MaterialExpressionAdd, orm_node, "G",
                op(mat, u.MaterialExpressionMultiply, mac_delta, "", const1(mat, mac_r_w, -180, 560), "", -20, 520),
                "", 160, 480,
            )
        else:
            # Atlas / patterned embroidery materials: 100% crisp faithful UV sampling (ZERO macro shift!)
            bc_mac = bc_node
            rough_base = orm_node

        bc_mac_pin = "" if use_macro else "RGB"
        rough_base_pin = "" if use_macro else "G"

        # Subtle aristocratic underside occlusion tint (restrained so platinum silver stays bright & regal!)
        grime_rgb = (0.76, 0.77, 0.80) if name == "AT_PlatinumSteel" else ((0.70, 0.70, 0.74) if is_metal else (0.78, 0.76, 0.78))
        bc_grime = op(mat, u.MaterialExpressionMultiply, bc_mac, bc_mac_pin, const3(mat, grime_rgb, 80, -240), "", 240, -140)
        down_w = op(mat, u.MaterialExpressionMultiply, down_mask, "", const1(mat, 0.28 if is_metal else 0.22, 40, -290), "", 160, -310)
        bc_aged = lerp(mat, bc_mac, bc_mac_pin, bc_grime, "", down_w, "", 380, -40)

        if direct_orm:
            # Preserve exact authored per-pixel Roughness & Metallic across mixed-material atlases (velvet + gold brocade + silk!)
            bc_final = bc_aged
            rough_final = orm_node
            rough_final_pin = "G"
            metal_final = orm_node
            metal_final_pin = "B"
        elif is_metal and name in ("AT_PlatinumSteel", "AT_BluedSteel", "AT_AntiqueGold"):
            rough_down = op(
                mat, u.MaterialExpressionAdd, rough_base, rough_base_pin,
                op(mat, u.MaterialExpressionMultiply, down_mask, "", const1(mat, 0.08, 160, 590), "", 300, 540),
                "", 440, 500,
            )
            # Subtle burnished metallic grazing Fresnel along fluted Gothic edges!
            fres = L.create_material_expression(mat, u.MaterialExpressionFresnel, 140, -440)
            fres.set_editor_property("exponent", 3.8)
            fres.set_editor_property("base_reflect_fraction", 0.02)
            clean_mask = sat(mat, op(mat, u.MaterialExpressionSubtract, const1(mat, 1.0, 20, 350), "", orm_node, "G", 160, 350), "", 300, 350)
            edge_w = op(mat, u.MaterialExpressionMultiply,
                        op(mat, u.MaterialExpressionMultiply, fres, "", clean_mask, "", 380, -380), "",
                        const1(mat, 0.16, 380, -290), "", 520, -350)
            hi_rgb = (1.16, 1.18, 1.22) if name == "AT_PlatinumSteel" else ((1.22, 1.24, 1.32) if name == "AT_BluedSteel" else (1.20, 1.16, 1.06))
            bc_edge_hi = op(mat, u.MaterialExpressionMultiply, bc_aged, "", const3(mat, hi_rgb, 420, -180), "", 540, -140)
            bc_final = lerp(mat, bc_aged, "", bc_edge_hi, "", edge_w, "", 680, -60)
            rough_final = clamp_node(
                mat,
                op(mat, u.MaterialExpressionSubtract, rough_down, "",
                   op(mat, u.MaterialExpressionMultiply, edge_w, "", const1(mat, 0.10, 520, 620), "", 600, 560),
                   "", 700, 500),
                "", 0.24, 0.62, 800, 500,
            )
            rough_final_pin = ""
            metal_final = clamp_node(
                mat,
                op(mat, u.MaterialExpressionSubtract, orm_node, "B",
                   op(mat, u.MaterialExpressionMultiply, down_mask, "", const1(mat, 0.06, 420, 700), "", 560, 680),
                   "", 680, 650),
                "", 0.65, 0.98, 800, 650,
            )
            metal_final_pin = ""
        elif name == "AT_EbonyLeather":
            rough_down = op(
                mat, u.MaterialExpressionAdd, rough_base, rough_base_pin,
                op(mat, u.MaterialExpressionMultiply, down_mask, "", const1(mat, 0.06, 160, 590), "", 300, 540),
                "", 440, 500,
            )
            fres = L.create_material_expression(mat, u.MaterialExpressionFresnel, 180, -420)
            fres.set_editor_property("exponent", 3.4)
            fres.set_editor_property("base_reflect_fraction", 0.02)
            edge_w = op(mat, u.MaterialExpressionMultiply, fres, "", const1(mat, 0.14, 280, -340), "", 420, -360)
            bc_worn = op(mat, u.MaterialExpressionMultiply, bc_aged, "", const3(mat, (1.28, 1.28, 1.32), 420, -180), "", 540, -140)
            bc_final = lerp(mat, bc_aged, "", bc_worn, "", edge_w, "", 680, -60)
            rough_final = clamp_node(mat, rough_down, "", 0.34, 0.72, 800, 500)
            rough_final_pin = ""
            metal_final = orm_node
            metal_final_pin = "B"
        else:
            rough_down = op(
                mat, u.MaterialExpressionAdd, rough_base, rough_base_pin,
                op(mat, u.MaterialExpressionMultiply, down_mask, "", const1(mat, 0.06, 160, 590), "", 300, 540),
                "", 440, 500,
            )
            bc_final = bc_aged
            rough_final = clamp_node(mat, rough_down, "", 0.24 if is_metal else 0.74, 0.96, 760, 500)
            rough_final_pin = ""
            metal_final = orm_node
            metal_final_pin = "B"

        L.connect_material_expressions(bc_final, "", attrs, "BaseColor")
        L.connect_material_expressions(nm_node, "RGB", attrs, "Normal")
        L.connect_material_expressions(orm_node, "R", attrs, "AmbientOcclusion")
        L.connect_material_expressions(rough_final, rough_final_pin, attrs, "Roughness")
        L.connect_material_expressions(metal_final, metal_final_pin, attrs, "Metallic")
        L.connect_material_expressions(const1(mat, spec_val, 720, -200), "", attrs, "Specular")

        if is_cloth and sheen_val > 0:
            L.connect_material_expressions(const1(mat, sheen_val, 720, -290), "", attrs, "ClearCoat")
            L.connect_material_expressions(const3(mat, sheen_rgb, 720, -390), "", attrs, "SubsurfaceColor")

        if L.recompile_material(mat):
            raise RuntimeError(f"Material recompile failed: {mat_name}")
        E.set_metadata_tag(mat, "ATRevision", REV_TAG)
        if not E.save_loaded_asset(mat, False):
            raise RuntimeError(f"Failed saving {mat_path}")
        saved["materials"][name] = mat.get_path_name()
        print(f"SAVED_MAT {mat_path}", flush=True)

    (SET / "saved-surfaces.json").write_text(json.dumps(saved, indent=2), encoding="utf-8")
    ensure_lod_policy()


def save_skeletal_mesh(source_path, donor_asset_path, dest_folder, dest_name, policy):
    """Create or update a native UE5 SkeletalMesh from authored JSON/JSON.GZ using donor's exact skeleton & ABP."""
    import field_pants_wear_save as native
    from coyote_glove_wear_bind import bones, extract
    from coyote_glove_wear_save import io, remap_weights

    data, fp = read_mesh(source_path)
    dest_path = f"{dest_folder}/{dest_name}"
    existing = u.load_asset(dest_path) if E.does_asset_exist(dest_path) else None
    if existing is not None and E.get_metadata_tag(existing, "ATSourceSHA") == fp:
        print(f"SKIP_UPTODATE_SK {dest_path}", flush=True)
        return dict(asset=existing.get_path_name(), source_sha256=fp, triangles=len(data["triangles"]), lods=S.get_lod_count(existing))

    donor = u.load_asset(donor_asset_path)
    if not donor:
        raise RuntimeError(f"Missing donor SkeletalMesh: {donor_asset_path}")
    mesh = extract(donor)
    remap_weights(data, dict(bones=bones(mesh), skeleton=donor.skeleton.get_path_name()))
    materials = [u.load_asset(ref) for ref in data["materials"]]
    if not all(materials):
        missing = [r for r, m in zip(data["materials"], materials) if not m]
        raise RuntimeError(f"Missing materials for {dest_path}: {missing}")
    native.separate_sewn_sheets(data)
    dyn = io.dynamic(data, mesh)
    if dyn.get_triangle_count() != len(data["triangles"]):
        raise RuntimeError(f"Triangle transfer mismatch on {dest_path}: {dyn.get_triangle_count()} != {len(data['triangles'])}")

    if existing is not None and list(existing.get_editor_property("mesh_clothing_assets")):
        # Cloth-bound SkeletalMesh: recreate cleanly from donor so old cloth sections never clash with new topology
        E.delete_asset(dest_path)
        existing = None
    asset = existing if existing is not None else A.duplicate_asset(dest_name, dest_folder, donor)
    if not asset:
        raise RuntimeError(f"Could not create SkeletalMesh {dest_path}")

    asset.set_editor_property("physics_asset", None)
    asset.set_editor_property("lod_settings", None)
    count = S.get_lod_count(asset)
    if count > 1 and not S.remove_lods(asset, list(range(count - 1, 0, -1))):
        raise RuntimeError(f"Could not drop old LODs on {dest_path}")
    build = S.get_lod_build_settings(asset, 0)
    build.set_editor_property("use_full_precision_u_vs", True)
    build.set_editor_property("recompute_normals", False)
    S.set_lod_build_settings(asset, 0, build)

    opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=materials,
        new_material_slot_names=data["material_slots"],
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    _, status = u.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(
        dyn, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=0)
    )
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_to_skeletal_mesh failed for {dest_path}")
    asset.set_editor_property("lod_settings", policy)
    if not S.regenerate_lod(asset, 3, True, False):
        raise RuntimeError(f"regenerate_lod failed for {dest_path}")

    prov = u.new_object(u.AssetImportData, outer=asset)
    prov.scripted_add_filename(str(source_path), 0, "Sovereign Arcane-Templar Heavy Plate-Robe (ArcaneTemplarSet20261202)")
    asset.set_editor_property("asset_import_data", prov)
    E.set_metadata_tag(asset, "ATRevision", REV_TAG)
    E.set_metadata_tag(asset, "ATSourceSHA", fp)
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {dest_path}")

    res = dict(
        asset=asset.get_path_name(),
        source_sha256=fp,
        triangles=len(data["triangles"]),
        lods=S.get_lod_count(asset),
        slots=data["material_slots"],
    )
    print(f"SAVED_SK {dest_path}: tris={res['triangles']} lods={res['lods']}", flush=True)
    del asset, donor, mesh, data, dyn
    gc.collect()
    u.SystemLibrary.collect_garbage()
    return res


def separate_static_sheets(data):
    """Split coincident sewn seam triangles on StaticMeshes so UE DynamicMesh accepts 100% of triangles."""
    from collections import Counter
    wedges = {}
    incidence = Counter()
    seen = set()
    splits = 0
    for index, face in enumerate(data["triangles"]):
        keys = [
            (v, *[round(x, 7) for x in (*data["normals"][index][c], *data["uv"][index][c])])
            for c, v in enumerate(face)
        ]
        corners = [wedges.setdefault(key, len(wedges)) for key in keys]
        edges = [tuple(sorted((v, corners[i - 1]))) for i, v in enumerate(corners)]
        triangle = tuple(sorted(corners))
        if triangle in seen or any(incidence[edge] >= 2 for edge in edges):
            new = []
            for source in face:
                new.append(len(data["positions"]))
                data["positions"].append(data["positions"][source])
            data["triangles"][index] = new
            splits += 1
        else:
            seen.add(triangle)
            incidence.update(edges)
    return splits


def save_static_mesh(source_path, dest_folder, dest_name, item_tag):
    """Create or update a 3-LOD StaticMesh (Wear Helmet, Display, or Pickup)."""
    from ridge_boots_art_save import dynamic, supply_tangent_frames

    geom, fp = read_mesh(source_path)
    dest_path = f"{dest_folder}/{dest_name}"
    existing = E.load_asset(dest_path) if E.does_asset_exist(dest_path) else None
    if existing is not None and E.get_metadata_tag(existing, "ATSourceSHA") == fp:
        print(f"SKIP_UPTODATE_SM {dest_path}", flush=True)
        return dict(asset=existing.get_path_name(), source_sha256=fp, triangles=len(geom["triangles"]), lods=SM.get_lod_count(existing))

    slots = geom["material_slots"]
    mat_objs = [u.load_asset(ref) for ref in geom["materials"]]
    if not all(mat_objs):
        missing = [r for r, m in zip(geom["materials"], mat_objs) if not m]
        raise RuntimeError(f"Missing static mesh materials for {dest_path}: {missing}")

    separate_static_sheets(geom)
    dm = dynamic(geom)
    if dm.get_triangle_count() != len(geom["triangles"]):
        raise RuntimeError(f"StaticMesh triangle count mismatch on {dest_path}: {dm.get_triangle_count()} != {len(geom['triangles'])}")
    supply_tangent_frames(dm)
    if existing:
        asset = existing
        opts = u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=mat_objs,
            new_material_slot_names=slots,
            enable_recompute_normals=False,
            enable_recompute_tangents=False,
        )
        _, outcome = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, asset, opts, u.GeometryScriptMeshWriteLOD())
    else:
        opts = u.GeometryScriptCreateNewStaticMeshAssetOptions(
            enable_recompute_normals=False, enable_recompute_tangents=False, enable_collision=False
        )
        asset, outcome = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, dest_path, opts)
    if outcome != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"Failed creating/updating StaticMesh {dest_path}")

    asset.set_editor_property(
        "static_materials", [u.StaticMaterial(material_interface=m, material_slot_name=s) for s, m in zip(slots, mat_objs)]
    )
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
        for frac, sz in ((1.0, 1.0), (0.35, 0.25), (0.12, 0.08))
    ]
    if SM.set_lods(asset, red) != 3:
        raise RuntimeError(f"Could not generate 3 LODs for {dest_path}")
    for lod in range(3):
        b = SM.get_lod_build_settings(asset, lod)
        b.set_editor_property("use_full_precision_u_vs", True)
        b.set_editor_property("use_high_precision_tangent_basis", True)
        b.set_editor_property("recompute_tangents", False)
        SM.set_lod_build_settings(asset, lod, b)
    E.set_metadata_tag(asset, "EquipmentDefinition", item_tag)
    E.set_metadata_tag(asset, "ATRevision", REV_TAG)
    E.set_metadata_tag(asset, "ATSourceSHA", fp)
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {dest_path}")
    res = dict(asset=asset.get_path_name(), source_sha256=fp, triangles=len(geom["triangles"]), lods=SM.get_lod_count(asset))
    print(f"SAVED_SM {dest_path}: tris={res['triangles']} lods={res['lods']}", flush=True)
    del dm, geom, asset
    gc.collect()
    return res


def save_ui_icon(png_path, dest_folder, dest_name):
    png_path = Path(png_path)
    fp = sha_file(png_path)
    dest_path = f"{dest_folder}/{dest_name}"
    existing = E.load_asset(dest_path) if E.does_asset_exist(dest_path) else None
    if existing is not None and E.get_metadata_tag(existing, "ATSourceSHA") == fp:
        return existing.get_path_name()
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = dest_folder
    task.destination_name = dest_name
    task.automated = task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = E.load_asset(dest_path)
    for k, v in dict(
        srgb=True,
        compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON,
        lod_group=u.TextureGroup.TEXTUREGROUP_UI,
        mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,
    ).items():
        tex.set_editor_property(k, v)
    E.set_metadata_tag(tex, "ATSourceSHA", fp)
    E.save_loaded_asset(tex, False)
    print(f"SAVED_ICON_TEX {dest_path}", flush=True)
    return tex.get_path_name()


def save_core():
    """Save Helmets (2), Cuirass World/Owner (4), Boots (2), Leg Armor (10), Display/Pickup (10), UI Icons (5)."""
    pol = ensure_lod_policy()
    out = {"helmets": {}, "cuirass": {}, "boots": {}, "legs": {}, "display": {}, "pickup": {}, "icons": {}}

    # 1. Wear Helmets (StaticMeshes in head-bone local space)
    for body in ("Jason", "Kaitlin"):
        out["helmets"][body] = save_static_mesh(
            SET / f"Helmet/Authored/helmet_{body}_wear.json",
            f"{BASE_GAME}/Helmet/Wear",
            f"SM_AT_Helmet_{body}",
            "ue_arcane_templar_helmet",
        )

    # 2. Cuirass + Open-Front Robe World & Owner bases
    cuirass_donors = {
        ("Jason", "world"):   f"{DONOR_GAME}/PatrolShirtR2/Wear/Jason/SK_TS01_Patrol_Jason_dbf2c4b95dbdf45a",
        ("Jason", "owner"):   f"{DONOR_GAME}/PatrolShirtR2/Wear/Jason/SK_TS01_Patrol_Jason_9a416a8e7c17d254",
        ("Kaitlin", "world"): f"{DONOR_GAME}/PatrolShirtR2/Wear/Kaitlin/SK_TS01_Patrol_Kaitlin_9fa3de789d8c88f0",
        ("Kaitlin", "owner"): f"{DONOR_GAME}/PatrolShirtR2/Wear/Kaitlin/SK_TS01_Patrol_Kaitlin_46996f994f938bdb",
    }
    for (body, mode), donor_p in cuirass_donors.items():
        out["cuirass"][f"{body}_{mode}"] = save_skeletal_mesh(
            SET / f"Cuirass/Authored/cuirass_{body}_{mode}.json.gz",
            donor_p,
            f"{BASE_GAME}/Cuirass/Wear/{body}",
            f"SK_AT_Cuirass_{body}_{mode}",
            pol,
        )

    # 3. Boots (Below-knee fluted Greaves & pointed Gothic Sabatons)
    for body in ("Jason", "Kaitlin"):
        out["boots"][body] = save_skeletal_mesh(
            SET / f"Boots/Authored/boots_{body}.json.gz",
            f"{DONOR_GAME}/RidgeBootsR2/Wear/{body}/SK_TS01_RidgeBoots_{body}",
            f"{BASE_GAME}/Boots/Wear/{body}",
            f"SK_AT_Boots_{body}",
            pol,
        )

    # 4. Leg Armor (Jason & Kaitlin x 5 boot cuts = 10 SkeletalMeshes)
    for body in ("Jason", "Kaitlin"):
        for suffix in ("", "_boot", "_short", "_high", "_tactical"):
            tag = f"{suffix}_{body}"
            out["legs"][f"legs{tag}"] = save_skeletal_mesh(
                SET / f"LegArmor/Authored/legs{tag}.json.gz",
                f"{DONOR_GAME}/FieldTrousersR2/Wear/{body}/SK_TS01_FieldTrousers{tag}",
                f"{BASE_GAME}/LegArmor/Wear/{body}",
                f"SK_AT_Legs{tag}",
                pol,
            )

    # 5. Display & Pickup StaticMeshes + UI Icon Textures for all 5 items
    item_parts = [
        ("ue_arcane_templar_helmet",    "Helmet"),
        ("ue_arcane_templar_cuirass",   "Cuirass"),
        ("ue_arcane_templar_gauntlets", "Gauntlets"),
        ("ue_arcane_templar_legs",      "Legs"),
        ("ue_arcane_templar_boots",     "Boots"),
    ]
    for iid, pname in item_parts:
        out["display"][iid] = save_static_mesh(
            SET / f"Display/{iid}_display.json", f"{BASE_GAME}/Display", f"SM_AT_{pname}_Display", iid
        )
        out["pickup"][iid] = save_static_mesh(
            SET / f"Display/{iid}_pickup.json", f"{BASE_GAME}/Display", f"SM_AT_{pname}_Pickup", iid
        )
        out["icons"][iid] = save_ui_icon(
            SET / f"Icons/{iid}.png", f"{BASE_GAME}/Display", f"T_AT_{pname}_Icon"
        )

    (SET / "saved-core.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("AT_SAVE_CORE_DONE", flush=True)


def save_sleeves():
    """Save all 24 1P Weapon-Bound Arcane-Templar Armored Sleeve SkeletalMeshes."""
    pol = ensure_lod_policy()
    out = {}
    for src in sorted((SET / "Cuirass/Sleeves/Authored").glob("*.json.gz")):
        rig = src.stem.removesuffix(".json")
        donor_p = f"{DONOR_GAME}/PatrolShirtR2/Sleeves/{rig}/SK_TS01_PatrolSleeves_{rig}"
        out[rig] = save_skeletal_mesh(src, donor_p, f"{BASE_GAME}/Cuirass/Sleeves/{rig}", f"SK_AT_Sleeves_{rig}", pol)
    (SET / "saved-sleeves.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"AT_SAVE_SLEEVES_DONE count={len(out)}", flush=True)


def save_gauntlets():
    """Save all 26 1P/3P Arcane-Templar Plate Gauntlet SkeletalMeshes (24 1P + Jason + Kaitlin)."""
    pol = ensure_lod_policy()
    out = {}
    for src in sorted((SET / "Gauntlets/Authored").glob("gauntlets_*.json.gz")):
        rig = src.stem.removesuffix(".json").removeprefix("gauntlets_")
        donor_p = f"{DONOR_GAME}/CoyoteGlovesR2/Wear/{rig}/SK_TS01_CoyoteGloves_{rig}"
        out[rig] = save_skeletal_mesh(src, donor_p, f"{BASE_GAME}/Gauntlets/Wear/{rig}", f"SK_AT_Gauntlets_{rig}", pol)
    (SET / "saved-gauntlets.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"AT_SAVE_GAUNTLETS_DONE count={len(out)}", flush=True)


def save_gauntlets_display():
    """Save ONLY Gauntlets Display/Pickup StaticMeshes + UI Icon (leaves Cuirass Chaos Cloth untouched!)."""
    iid, pname = "ue_arcane_templar_gauntlets", "Gauntlets"
    out = {
        "display": save_static_mesh(
            SET / f"Display/{iid}_display.json", f"{BASE_GAME}/Display", f"SM_AT_{pname}_Display", iid
        ),
        "pickup": save_static_mesh(
            SET / f"Display/{iid}_pickup.json", f"{BASE_GAME}/Display", f"SM_AT_{pname}_Pickup", iid
        ),
        "icon": save_ui_icon(
            SET / f"Icons/{iid}.png", f"{BASE_GAME}/Display", f"T_AT_{pname}_Icon"
        ),
    }
    print("AT_SAVE_GAUNTLETS_DISPLAY_DONE", out, flush=True)


def main():
    stages = [s.strip() for s in os.environ.get("AT_UE_STAGE", "surfaces").split(",") if s.strip()]
    for stage in stages:
        print(f"AT_UE_STAGE={stage}", flush=True)
        if stage == "surfaces":
            save_surfaces()
        elif stage == "core":
            save_core()
        elif stage == "sleeves":
            save_sleeves()
        elif stage == "gauntlets":
            save_gauntlets()
        elif stage == "gauntlets_display":
            save_gauntlets_display()
        else:
            raise RuntimeError(f"Unknown AT_UE_STAGE: {stage}")


if __name__ == "__main__":
    main()
