"""Step 4: UE 5.8 import of the M1911 legendary body "DEADEYE BOUNTY" (read/write only under PKG_ROOT).

/Game/Weapons/M1911/DeadeyeBounty_20261227/
  Textures/  T_N9DE_{Crown,Chassis}_{BC,ORM,N} (4K, streaming)  T_N9DE_Ivory_{BC,ORM,N} (2K)
  Materials/ M_N9DE_Master (+WeaponWetness beads), MI_N9DE_{Crown,Chassis,Ivory},
             M_N9DE_TallyPips (UV.x pip index; DeadeyeLit 0..7, DeadeyeArmed 0..1, AdsDim, WeaponWetness)
  SK_N9_DeadeyeBounty_Manny / _Left, SK_Dual_N9_DeadeyeBounty_{r,l}  (live skeletons, all MorphTargets, live arm /
  magazine materials copied from the live reference, LODSettings / physics / post-process ABP / bounds copied)

Run in the full editor (SkeletalMesh render data needed):
  UnrealEditor.exe FPSGAME.uproject -ExecutePythonScript=<this> -RenderOffscreen -unattended -nosound -nosplash
"""
import json
import os
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227")
TEX_SRC = PROD / "Textures_4K_R3"
FBX_SRC = PROD / "Model_R3" / "FBX"
ICON_SRC = PROD / "Model_R3" / "IconsOut"
PKG_ROOT = "/Game/Weapons/M1911/DeadeyeBounty_20261227"
PKG_TEX = f"{PKG_ROOT}/Textures"
PKG_MAT = f"{PKG_ROOT}/Materials"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
receipt = {"rev": "M1911DeadeyeBounty_20261227", "skeletal": {}, "materials": [], "textures": [], "errors": []}

WEAPON_BEADS_HLSL = """
float w = saturate(Wet);
if (w <= 0.0001) return float4(0.0, 0.0, 0.0, 0.0);
float2 slope = 0.0;
float beads = 0.0;
float beadGate = smoothstep(0.0, 0.08, w);
[unroll] for (int layer = 0; layer < 2; layer++)
{
    float2 q = UV * (layer == 0 ? float2(78.0, 78.0) : float2(31.0, 31.0));
    float2 id = floor(q);
    float3 h = frac(sin(float3(
        dot(id, float2(127.1, 311.7)),
        dot(id, float2(269.5, 183.3)),
        dot(id, float2(419.2, 371.9))) + layer * 11.0) * 43758.5453);
    float2 p = frac(q) - lerp(0.24, 0.76, h.xy);
    float radius = lerp(0.085, 0.19, h.z);
    float2 shape = p / float2(radius, radius * lerp(1.0, 1.3, h.x));
    float r2 = dot(shape, shape);
    float birth = smoothstep(h.z - 0.08, h.z + 0.08, w * 0.92) * beadGate;
    float bead = (1.0 - smoothstep(0.7, 1.0, r2)) * birth;
    slope += shape * sqrt(saturate(1.0 - r2)) * bead * 0.50;
    beads = max(beads, bead);
}
return float4(slope, beads, w);
""".strip()
BC_HLSL = "return Base * (1.0 - Data.a * 0.14);"
RGH_HLSL = "return lerp(lerp(Base, max(0.085, Base * 0.58), Data.a), 0.055, Data.b * 0.82);"
NRM_HLSL = "if (Data.a <= 0.0001) return Base; return normalize(float3(Base.xy * (1.0 - Data.b * 0.35) + Data.xy, max(0.25, Base.z)));"


def custom(mat, desc, code, inputs, dim, x, y):
    ex = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    ex.set_editor_property("description", desc)
    ex.set_editor_property("code", code)
    ex.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{dim}"))
    ins = []
    for k in inputs:
        ci = u.CustomInput(); ci.set_editor_property("input_name", k); ins.append(ci)
    ex.set_editor_property("inputs", ins)
    for k, (src, pin) in inputs.items():
        assert L.connect_material_expressions(src, pin, ex, k), f"wire {desc}.{k}"
    return ex


def import_tex(name, kind):
    src = TEX_SRC / f"{name}.png"
    assert src.is_file(), src
    t = u.AssetImportTask()
    t.set_editor_property("filename", str(src)); t.set_editor_property("destination_path", PKG_TEX)
    t.set_editor_property("destination_name", name); t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True); t.set_editor_property("save", False)
    AT.import_asset_tasks([t])
    tex = u.load_asset(f"{PKG_TEX}/{name}")
    assert isinstance(tex, u.Texture2D), name
    if kind == "BC":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "ORM":
        # TC_BC7 (linear, sRGB=False) eliminates 4x4 BC1 roughness blocks on smooth 18K gold at 4x macro!
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "UI":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("never_stream", True)
    else:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tex.set_editor_property("never_stream", False)
    if kind in ("BC", "ORM"):
        tex.set_editor_property("never_stream", False)
    assert E.save_loaded_asset(tex, False)
    receipt["textures"].append(tex.get_path_name())
    return tex


def import_icon_tex(src: Path, dest_dir: str, name: str):
    assert src.is_file(), src
    t = u.AssetImportTask()
    t.set_editor_property("filename", str(src)); t.set_editor_property("destination_path", dest_dir)
    t.set_editor_property("destination_name", name); t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True); t.set_editor_property("save", False)
    AT.import_asset_tasks([t])
    tex = u.load_asset(f"{dest_dir}/{name}")
    assert isinstance(tex, u.Texture2D), f"{dest_dir}/{name}"
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("never_stream", True)
    assert E.save_loaded_asset(tex, False)
    return tex


_skip_mats = os.environ.get("N9DE_SKIP_MATS", "") == "1"
if _skip_mats:
    mi_crown = u.load_asset(f"{PKG_MAT}/MI_N9DE_Crown")
    mi_chassis = u.load_asset(f"{PKG_MAT}/MI_N9DE_Chassis")
    mi_ivory = u.load_asset(f"{PKG_MAT}/MI_N9DE_Ivory")
    mp = u.load_asset(f"{PKG_MAT}/M_N9DE_TallyPips")
    assert all(isinstance(x, u.MaterialInterface) for x in (mi_crown, mi_chassis, mi_ivory, mp)), "Missing existing N9DE materials"
    u.log("N9DE_MATERIALS_REUSED")
else:
    T = {}
    for set_name in ("Crown", "Chassis", "Ivory"):
        for k in ("BC", "ORM", "N"):
            T[(set_name, k)] = import_tex(f"T_N9DE_{set_name}_{k}", k)

    ICON_STEM = "ue_m1911_receiver_m1911_deadeye_bounty"
    receipt["icons"] = []
    if (ICON_SRC / f"{ICON_STEM}.png").is_file():
        ti_raw = import_icon_tex(ICON_SRC / f"{ICON_STEM}.png", "/Game/ColdSteelData/AttachmentIcons20260913", ICON_STEM)
        ti_frm = import_icon_tex(ICON_SRC / "FramedFirearms" / f"{ICON_STEM}.png",
                                 "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", ICON_STEM)
        receipt["icons"] = [ti_raw.get_path_name(), ti_frm.get_path_name()]
    u.log("N9DE_TEXTURES_OK")

    def new_material(name):
        full = f"{PKG_MAT}/{name}"
        if E.does_asset_exist(full):
            m = u.load_asset(full); L.delete_all_material_expressions(m)
        else:
            m = AT.create_asset(name, PKG_MAT, u.Material, u.MaterialFactoryNew())
        m.set_editor_property("used_with_skeletal_mesh", True)
        m.set_editor_property("used_with_static_lighting", True)
        m.set_editor_property("used_with_morph_targets", True)
        return m

    # ---- master PBR + wetness ----
    mm = new_material("M_N9DE_Master")
    def tparam(mat, pname, tex, stype, x, y):
        p = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, x, y)
        p.set_editor_property("parameter_name", pname); p.set_editor_property("texture", tex)
        p.set_editor_property("sampler_type", stype)
        return p
    p_bc = tparam(mm, "BaseColorTex", T[("Crown", "BC")], u.MaterialSamplerType.SAMPLERTYPE_COLOR, -520, -240)
    p_orm = tparam(mm, "ORMTex", T[("Crown", "ORM")], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, -520, 40)
    p_n = tparam(mm, "NormalTex", T[("Crown", "N")], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -520, 320)
    uv0 = L.create_material_expression(mm, u.MaterialExpressionTextureCoordinate, -520, 620)
    p_wet = L.create_material_expression(mm, u.MaterialExpressionScalarParameter, -520, 720)
    p_wet.set_editor_property("parameter_name", "WeaponWetness"); p_wet.set_editor_property("default_value", 0.0)
    beads = custom(mm, "WeaponWetnessBeads", WEAPON_BEADS_HLSL, {"UV": (uv0, ""), "Wet": (p_wet, "")}, 4, -220, 640)
    n_bc = custom(mm, "WetBaseColor", BC_HLSL, {"Base": (p_bc, "RGB"), "Data": (beads, "")}, 3, 120, -200)
    n_rg = custom(mm, "WetRoughness", RGH_HLSL, {"Base": (p_orm, "G"), "Data": (beads, "")}, 1, 120, 60)
    n_nm = custom(mm, "WetNormal", NRM_HLSL, {"Base": (p_n, "RGB"), "Data": (beads, "")}, 3, 120, 300)
    assert L.connect_material_property(n_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    assert L.connect_material_property(p_orm, "B", u.MaterialProperty.MP_METALLIC)
    assert L.connect_material_property(n_rg, "", u.MaterialProperty.MP_ROUGHNESS)
    assert L.connect_material_property(n_nm, "", u.MaterialProperty.MP_NORMAL)
    assert L.connect_material_property(p_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.recompile_material(mm)
    assert E.save_loaded_asset(mm, False)

    def make_mi(name, set_name):
        full = f"{PKG_MAT}/{name}"
        mi = u.load_asset(full) if E.does_asset_exist(full) else AT.create_asset(name, PKG_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        L.set_material_instance_parent(mi, mm)
        L.set_material_instance_texture_parameter_value(mi, "BaseColorTex", T[(set_name, "BC")])
        L.set_material_instance_texture_parameter_value(mi, "ORMTex", T[(set_name, "ORM")])
        L.set_material_instance_texture_parameter_value(mi, "NormalTex", T[(set_name, "N")])
        L.update_material_instance(mi)
        assert E.save_loaded_asset(mi, False)
        receipt["materials"].append(mi.get_path_name())
        return mi

    mi_crown = make_mi("MI_N9DE_Crown", "Crown")
    mi_chassis = make_mi("MI_N9DE_Chassis", "Chassis")
    mi_ivory = make_mi("MI_N9DE_Ivory", "Ivory")

    # ---- tally pips: UV.x encodes pip index 0..6 (front -> rear) ----
    mp = new_material("M_N9DE_TallyPips")
    c_uv = L.create_material_expression(mp, u.MaterialExpressionTextureCoordinate, -600, 0)
    c_t = L.create_material_expression(mp, u.MaterialExpressionTime, -600, 120)
    def sp(mat, n, d, x, y):
        s = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
        s.set_editor_property("parameter_name", n); s.set_editor_property("default_value", float(d)); return s
    p_lit = sp(mp, "DeadeyeLit", 7.0, -600, 220)
    p_arm = sp(mp, "DeadeyeArmed", 0.0, -600, 320)
    p_ads = sp(mp, "AdsDim", 0.0, -600, 420)
    p_pw = sp(mp, "WeaponWetness", 0.0, -600, 520)
    PIP_BC = "return float3(0.95, 0.52, 0.12) * (1.0 - saturate(Wet) * 0.1);"
    PIP_EMIT = """
float idx = floor(saturate(UV.x) * 7.0 - 0.001);
float lit = step(idx + 0.5, Lit);
float armed = saturate(Armed);
float dim = lerp(1.0, 0.45, saturate(Ads));
float pulse = 0.85 + 0.15 * sin(T * (5.0 + armed * 7.0) + idx * 0.9);
float3 ember = float3(1.0, 0.36, 0.05) * 0.05;
float3 amber = float3(1.0, 0.55, 0.12) * (3.2 + armed * 6.0) * pulse;
return lerp(ember, amber, lit) * dim;
""".strip()
    n_pbc = custom(mp, "PipBase", PIP_BC, {"Wet": (p_pw, "")}, 3, -200, -160)
    n_pem = custom(mp, "PipEmissive", PIP_EMIT, {"UV": (c_uv, ""), "Lit": (p_lit, ""), "Armed": (p_arm, ""), "Ads": (p_ads, ""), "T": (c_t, "")}, 3, -200, 80)
    assert L.connect_material_property(n_pbc, "", u.MaterialProperty.MP_BASE_COLOR)
    assert L.connect_material_property(n_pem, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    r_c = L.create_material_expression(mp, u.MaterialExpressionConstant, -200, 300); r_c.set_editor_property("r", 0.25)
    assert L.connect_material_property(r_c, "", u.MaterialProperty.MP_ROUGHNESS)
    L.recompile_material(mp)
    assert E.save_loaded_asset(mp, False)
    receipt["materials"] += [mm.get_path_name(), mp.get_path_name()]
    u.log("N9DE_MATERIALS_OK")

# ---- skeletal meshes (all 6 live M1911 rigs: Single, Left, Dual r/l, MW19 Dual Akimbo r/l) ----
SPECS = [
    ("SK_N9_DeadeyeBounty_Manny", "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_N9_DeadeyeBounty_Left", "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("SK_Dual_N9_DeadeyeBounty_r", "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_DeadeyeBounty_l", "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_r", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_l", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]
_only_sk = {s.strip() for s in os.environ.get("N9DE_ONLY_SK", "").split(",") if s.strip()}
if _only_sk:
    SPECS = [sp for sp in SPECS if sp[0] in _only_sk]
OVERRIDE = {"M_N9_Crown": mi_crown, "M_N9_Chassis": mi_chassis, "M_N9_Walnut": mi_ivory, "M_N9_DeadeyePips": mp}


def bone_names(mesh):
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    names = [str(c.get_bone_name(i)) for i in range(int(c.get_num_bones()))]
    ACT_SUB.destroy_actor(act)
    return names


for dest, ref_path in SPECS:
    try:
        fbx = FBX_SRC / f"{dest}.fbx"
        assert fbx.is_file(), fbx
        ref = u.load_asset(ref_path)
        skel = ref.get_editor_property("skeleton")
        dest_pkg = f"{PKG_ROOT}/{dest}"
        if E.does_asset_exist(dest_pkg):
            E.delete_asset(dest_pkg)
        opts = u.FbxImportUI()
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_as_skeletal", True)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_textures", False)
        opts.set_editor_property("import_animations", False)
        opts.set_editor_property("create_physics_asset", False)
        opts.set_editor_property("skeleton", skel)
        so = opts.skeletal_mesh_import_data
        so.set_editor_property("import_morph_targets", True)
        so.set_editor_property("update_skeleton_reference_pose", False)
        so.set_editor_property("preserve_smoothing_groups", True)
        so.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
        task = u.AssetImportTask()
        task.set_editor_property("filename", str(fbx)); task.set_editor_property("destination_path", PKG_ROOT)
        task.set_editor_property("destination_name", dest); task.set_editor_property("replace_existing", True)
        task.set_editor_property("replace_existing_settings", True); task.set_editor_property("automated", True)
        task.set_editor_property("save", False); task.set_editor_property("options", opts)
        AT.import_asset_tasks([task])
        sk = u.load_asset(dest_pkg)
        assert isinstance(sk, u.SkeletalMesh), dest_pkg

        sk.set_editor_property("lod_settings", ref.get_editor_property("lod_settings") or DEFAULT_WEAPON_LOD)
        for prop in ("physics_asset", "post_process_anim_blueprint"):
            if ref.get_editor_property(prop) is not None:
                sk.set_editor_property(prop, ref.get_editor_property(prop))
        sk.set_editor_property("positive_bounds_extension", ref.get_editor_property("positive_bounds_extension"))
        sk.set_editor_property("negative_bounds_extension", ref.get_editor_property("negative_bounds_extension"))

        ref_mats = {str(m.material_slot_name): m.material_interface for m in ref.materials}
        live_order = [str(m.material_slot_name) for m in ref.materials]
        mats = list(sk.materials)
        expect = live_order + ["M_N9_DeadeyePips"]
        assert len(mats) == len(expect), f"{dest} slots {len(mats)} != {len(expect)} ({[str(m.material_slot_name) for m in mats]})"
        # Match by imported slot name first so even if UE reorders FBX slots, every polygon gets its exact material!
        got_names = [str(m.material_slot_name) for m in mats]
        if set(got_names) == set(expect):
            for i, sn in enumerate(got_names):
                mats[i].material_slot_name = u.Name(sn)
                mats[i].material_interface = OVERRIDE.get(sn, ref_mats.get(sn))
        else:
            for i, sn in enumerate(expect):
                mats[i].material_slot_name = u.Name(sn)
                mats[i].material_interface = OVERRIDE.get(sn, ref_mats.get(sn))
        sk.materials = mats
        if int(SK_SUB.get_lod_count(sk)) < 4:
            SK_SUB.regenerate_lod(sk, 4, True)
        assert E.save_loaded_asset(sk, False)

        rb, gb = bone_names(ref), bone_names(sk)
        morphs = (len(ref.get_all_morph_target_names()), len(sk.get_all_morph_target_names()))
        rec = {"pkg": dest_pkg, "ref": ref_path, "skeleton": skel.get_path_name(), "bones": [len(rb), len(gb)],
               "bone_parity": rb == gb, "bad_001": [b for b in gb if b.endswith("_001")], "morphs": morphs,
               "lods": int(SK_SUB.get_lod_count(sk)), "slots": [str(m.material_slot_name) for m in sk.materials],
               "slot_materials": [m.material_interface.get_path_name() if m.material_interface else "" for m in sk.materials]}
        assert rec["bone_parity"] and not rec["bad_001"], rec
        assert morphs[0] == morphs[1], rec
        receipt["skeletal"][dest] = rec
        u.log(f"N9DE_SK_OK {dest} bones={len(gb)} morphs={morphs} lods={rec['lods']}")
    except Exception as ex:  # keep going; report
        receipt["errors"].append(f"{dest}: {ex}")
        u.log_error(f"N9DE_SK_FAIL {dest}: {ex}")

# Optional: probe exact UE5 WPN_root / WPN_Slide local coordinates for coaxial R3b iron sights!
if os.environ.get("N9DE_PROBE_ADS", "") == "1":
    probe = {}
    for tag, pkg in [
        ("Single", f"{PKG_ROOT}/SK_N9_DeadeyeBounty_Manny"),
        ("Left", f"{PKG_ROOT}/SK_N9_DeadeyeBounty_Left"),
    ]:
        skp = u.load_asset(pkg)
        act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
        cp = act.skeletal_mesh_component
        cp.set_skeletal_mesh_asset(skp)
        t_root = cp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
        t_slide = cp.get_socket_transform("WPN_Slide", u.RelativeTransformSpace.RTS_COMPONENT)
        bones = {}
        for bn in ("WPN_root", "WPN_Slide", "WPN_Barrel", "WPN_RearSight", "WPN_FrontSight", "WPN_SOCKET_Muzzle"):
            tb = cp.get_socket_transform(bn, u.RelativeTransformSpace.RTS_COMPONENT)
            pc = tb.translation
            pr = t_root.inverse_transform_location(pc)
            ps = t_slide.inverse_transform_location(pc)
            bones[bn] = {
                "comp_cm": [round(pc.x, 4), round(pc.y, 4), round(pc.z, 4)],
                "root_local": [round(pr.x, 5), round(pr.y, 5), round(pr.z, 5)],
                "slide_local": [round(ps.x, 5), round(ps.y, 5), round(ps.z, 5)],
                "scale": [round(tb.scale3d.x, 4), round(tb.scale3d.y, 4), round(tb.scale3d.z, 4)],
            }
        p_rear_f = cp.get_socket_location("WPN_RearSight")
        p_front_f = cp.get_socket_location("WPN_FrontSight")
        fwd = (p_front_f - p_rear_f).normal()
        up = t_root.rotation.get_up_vector().normal()
        # Deadeye R3b sights vs factory WPN_RearSight (Y=+35.0, Z=43.40 mm) and WPN_FrontSight (Y=-140.0, Z=43.40 mm):
        #   Rear ghost ring center:  Y=+41.20 mm (-0.62 cm back), Z=45.20 mm (+0.18 cm up)
        #   Front ivory target bead: Y=-203.78 mm (+6.378 cm fwd), Z=45.20 mm (+0.18 cm up)
        de_rear_comp = p_rear_f - fwd * 0.62 + up * 0.18
        de_front_comp = p_front_f + fwd * 6.378 + up * 0.18
        de_rear_root = t_root.inverse_transform_location(de_rear_comp)
        de_front_root = t_root.inverse_transform_location(de_front_comp)
        de_rear_slide = t_slide.inverse_transform_location(de_rear_comp)
        de_front_slide = t_slide.inverse_transform_location(de_front_comp)
        up_root = t_root.inverse_transform_vector(up)
        up_slide = t_slide.inverse_transform_vector(up)
        probe[tag] = {
            "bones": bones,
            "fwd_comp": [round(fwd.x, 5), round(fwd.y, 5), round(fwd.z, 5)],
            "up_comp": [round(up.x, 5), round(up.y, 5), round(up.z, 5)],
            "de_rear_root": [round(de_rear_root.x, 6), round(de_rear_root.y, 6), round(de_rear_root.z, 6)],
            "de_front_root": [round(de_front_root.x, 6), round(de_front_root.y, 6), round(de_front_root.z, 6)],
            "up_root": [round(up_root.x, 6), round(up_root.y, 6), round(up_root.z, 6)],
            "de_rear_slide": [round(de_rear_slide.x, 6), round(de_rear_slide.y, 6), round(de_rear_slide.z, 6)],
            "de_front_slide": [round(de_front_slide.x, 6), round(de_front_slide.y, 6), round(de_front_slide.z, 6)],
            "up_slide": [round(up_slide.x, 6), round(up_slide.y, 6), round(up_slide.z, 6)],
        }
        ACT_SUB.destroy_actor(act)
    (PROD / "RefExport" / "mw19_and_ads_probe.json").write_text(json.dumps(probe, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("N9DE_ADS_PROBE_OK " + json.dumps({k: {"de_rear_root": v["de_rear_root"], "de_front_root": v["de_front_root"], "up_root": v["up_root"]} for k, v in probe.items()}))

out_receipt = PROD / "Model_R3" / ("ue5_import_mw19_receipt.json" if _only_sk else "ue5_import_receipt.json")
out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP4_N9DE_IMPORT_DONE errors=%d" % len(receipt["errors"]))
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
