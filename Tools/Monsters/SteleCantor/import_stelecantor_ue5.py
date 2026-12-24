"""Headless UE 5.8 Production Importer for 「千唇聆渊者 (ASteleCantorLord)」.
Strictly follows FPSGAME Dual-Drive Storage Rules (WORKFLOW.md 4.1) & Approved DrownedNun R12/R15 Standards:
  - Reads editable sources from F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SteleCantor/
  - Writes ONLY dedicated formal assets under /Game/Monsters/SteleCantor/
  - Legacy FBX (`Interchange.FeatureFlags.Import.FBX 0`) for exact 1:1 60fps skeleton/animation fidelity
  - 3-LOD Non-Nanite SkeletalMesh (`LOD_SteleCantor_Distance`: 100% / 53% / 24%, support_ray_tracing=False)
  - 4K PBR textures (`T_SC_BC`, `T_SC_ORM`, `T_SC_N`) + SM6 Opaque `M_SteleCantor`
  - Approved `DrownedNun/VisualR12/optics.py` material graph -> `M_SC_AbyssFluid` (`SteleCantor_AbyssFluid.ush` Beer-Lambert optics!)
  - Calls `ASteleCantorLord::PrepareSteleCantorPhysics` (18-body anatomical Powered Ragdoll V3 PhysicsAsset!)
  - Calls `ASteleCantorLord::PrepareSteleCantorWater` (`SC_AbyssFlow_DNW2.bin` -> `DA_SC_AbyssFlow` Slot 0 PinSpray + Slot 1 WideSpray!)
  - Saves ALL assets cleanly & writes F-drive import receipt!
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
import unreal as u

# Guard: never write live packages while an interactive UnrealEditor.exe is open
chk = subprocess.run(["tasklist.exe", "/FI", "IMAGENAME eq UnrealEditor.exe", "/NH"], capture_output=True)
if b"unrealeditor.exe" in chk.stdout.lower():
    raise RuntimeError("Interactive UnrealEditor.exe is running! Defer live package writes.")

SRC_ROOT   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223")
FLUID_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\FluidVFX_V1")
DEST_ROOT  = "/Game/Monsters/SteleCantor"

lib   = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mel   = u.MaterialEditingLibrary
mp    = u.MaterialProperty

# Disable Interchange FBX so legacy FBX matches Blender 5.1 exact bone axes & 60fps timing!
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

receipt = {
    "package_root": DEST_ROOT,
    "saved": [],
    "animations": {},
    "lods": [],
    "physics": {},
    "water": {},
    "runtime_tested": False,
}


def save_asset(obj):
    if not obj or not obj.get_path_name().startswith(DEST_ROOT + "/"):
        raise RuntimeError(f"Refusing to save outside {DEST_ROOT}: {obj}")
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving {obj.get_path_name()}")
    receipt["saved"].append(obj.get_path_name())
    print(f"[SC SAVED] {obj.get_path_name()}", flush=True)


def import_file(src_file: Path, sub_folder: str = "", options=None, dest_name: str | None = None):
    if not src_file.exists():
        raise FileNotFoundError(str(src_file))
    dest = f"{DEST_ROOT}/{sub_folder}" if sub_folder else DEST_ROOT
    name = dest_name or src_file.stem
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dest
    task.destination_name = name
    task.automated = True
    task.save = False
    task.replace_existing = True
    task.replace_existing_settings = True
    if options is not None:
        task.options = options
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"Empty import for {src_file}")
    obj = u.load_asset(f"{dest}/{name}")
    if not obj:
        raise RuntimeError(f"Could not load imported asset {dest}/{name}")
    print(f"[SC IMPORTED] {obj.get_path_name()}", flush=True)
    return obj


def fbx_options(is_mesh: bool, skeleton=None):
    o = u.FbxImportUI()
    o.automated_import_should_detect_type = False
    o.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH if is_mesh else u.FBXImportType.FBXIT_ANIMATION
    o.import_mesh = is_mesh
    o.import_as_skeletal = is_mesh
    o.import_animations = not is_mesh
    o.import_textures = False
    o.import_materials = False
    o.create_physics_asset = is_mesh
    if skeleton is not None:
        o.skeleton = skeleton
    cfg = o.skeletal_mesh_import_data if is_mesh else o.anim_sequence_import_data
    cfg.set_editor_property("convert_scene", True)
    cfg.set_editor_property("convert_scene_unit", True)
    cfg.set_editor_property("import_uniform_scale", 1.0)
    if is_mesh:
        cfg.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
        cfg.set_editor_property("use_t0_as_ref_pose", False)
    else:
        cfg.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        cfg.set_editor_property("use_default_sample_rate", False)
        cfg.set_editor_property("custom_sample_rate", 60)
        cfg.set_editor_property("remove_redundant_keys", False)
        cfg.set_editor_property("import_bone_tracks", True)
    return o


def mat_node(mat, typ: str, x: int, y: int, **props):
    n = mel.create_material_expression(mat, getattr(u, "MaterialExpression" + typ), x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def mat_link(src, dst_pin: str, dst, src_pin: str = ""):
    if not mel.connect_material_expressions(src, src_pin, dst, dst_pin):
        raise RuntimeError(f"Link failed: {src}.{src_pin} -> {dst}.{dst_pin}")


def mat_prop(src, prop_name: str, src_pin: str = ""):
    if not mel.connect_material_property(src, src_pin, getattr(mp, "MP_" + prop_name)):
        raise RuntimeError(f"Prop connect failed: {src}.{src_pin} -> MP_{prop_name}")


def get_or_create_material(name: str):
    pkg = f"{DEST_ROOT}/Materials/{name}"
    if lib.does_asset_exist(pkg):
        return u.load_asset(pkg)
    return tools.create_asset(name, f"{DEST_ROOT}/Materials", u.Material, u.MaterialFactoryNew())


def build_body_pbr_material():
    maps_dir = SRC_ROOT / "Maps"
    tex_bc  = import_file(maps_dir / "T_SC_BC.png",  "Textures")
    tex_orm = import_file(maps_dir / "T_SC_ORM.png", "Textures")
    tex_n   = import_file(maps_dir / "T_SC_N.png",   "Textures")

    tex_bc.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    tex_bc.set_editor_property("srgb", True)
    tex_bc.set_editor_property("virtual_texture_streaming", False)

    tex_orm.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    tex_orm.set_editor_property("srgb", False)
    tex_orm.set_editor_property("virtual_texture_streaming", False)

    tex_n.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
    tex_n.set_editor_property("srgb", False)
    tex_n.set_editor_property("virtual_texture_streaming", False)

    for tx in (tex_bc, tex_orm, tex_n):
        save_asset(tx)

    mat = get_or_create_material("M_SteleCantor")
    mat.modify()
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)
    mel.delete_all_material_expressions(mat)

    n_bc  = mat_node(mat, "TextureSample", -700, -280, texture=tex_bc,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    n_orm = mat_node(mat, "TextureSample", -700,   40, texture=tex_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    n_n   = mat_node(mat, "TextureSample", -700,  340, texture=tex_n,   sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    mat_prop(n_bc,  "BASE_COLOR",        "RGB")
    mat_prop(n_orm, "AMBIENT_OCCLUSION", "R")
    mat_prop(n_orm, "ROUGHNESS",         "G")
    mat_prop(n_orm, "METALLIC",          "B")
    mat_prop(n_n,   "NORMAL",            "RGB")

    mel.recompile_material(mat)
    save_asset(mat)
    return mat


def build_approved_abyss_fluid_material():
    """Exact approved DrownedNun/VisualR12/optics.py (`M_DN_Flow`) material graph wired to `SteleCantor_AbyssFluid.ush`!"""
    m = get_or_create_material("M_SC_AbyssFluid")
    m.modify()
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_nanite", False)
    m.set_editor_property("tangent_space_normal", False)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property("refraction_method", u.RefractionMode.RM_PIXEL_NORMAL_OFFSET)
    mel.delete_all_material_expressions(m)

    pos = mat_node(m, "WorldPosition", -1690, 20,
                   world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    lp = mat_node(m, "TransformPosition", -1320, -270,
                  transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                  transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    mat_link(pos, "", lp)

    args = {
        "Profile":   mat_node(m, "TextureCoordinate", -1480, -540),
        "LocalCm":   lp,
        "WorldCm":   pos,
        "CameraDir": mat_node(m, "CameraVectorWS",    -1220, 32),
        "Eye":       mat_node(m, "CameraPositionWS",  -1220, 212),
        "NormalWS":  mat_node(m, "VertexNormalWS",    -1220, 332),
        "Clock":     mat_node(m, "Time",              -1220, 489),
        "Velocity":  (mat_node(m, "VertexColor",      -1480, 658), "R"),
        "IsBolt":    mat_node(m, "Constant",          -1400, 912, r=0.0),
        "IsFoam":    mat_node(m, "Constant",          -1400, 1060, r=0.0),
    }
    hlsl = (FLUID_ROOT / "SteleCantor_AbyssFluid.ush").read_text(encoding="utf-8")
    shader = mat_node(m, "Custom", -760, 0,
                      code=hlsl,
                      output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
                      desc="SC V3 | Approved DNW2 Beer-Lambert Abyss Fluid")

    inputs = []
    for k in args:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", k)
        inputs.append(pin)
    shader.set_editor_property("inputs", inputs)

    outputs = []
    for k in ("OpacityOut", "RoughOut", "NormalOut", "RefractOut", "GlowOut"):
        pin = u.CustomOutput()
        pin.set_editor_property("output_name", k)
        pin.set_editor_property(
            "output_type",
            u.CustomMaterialOutputType.CMOT_FLOAT3 if k in ("NormalOut", "GlowOut") else u.CustomMaterialOutputType.CMOT_FLOAT1,
        )
        outputs.append(pin)
    shader.set_editor_property("additional_outputs", outputs)

    for k, inp in args.items():
        if isinstance(inp, tuple):
            mat_link(inp[0], k, shader, inp[1])
        else:
            mat_link(inp, k, shader)

    for pin_name, chan in (
        ("return",     "BASE_COLOR"),
        ("RoughOut",   "ROUGHNESS"),
        ("RefractOut", "REFRACTION"),
        ("GlowOut",    "EMISSIVE_COLOR"),
        ("NormalOut",  "NORMAL"),
    ):
        mat_prop(shader, chan, pin_name)

    fade = mat_node(m, "DepthFade", -375, 420, fade_distance_default=2.75)
    mat_link(shader, "Opacity", fade, "OpacityOut")
    mat_prop(fade, "OPACITY")
    mat_prop(mat_node(m, "Constant", -385, 134, r=0.28), "SPECULAR")

    mel.recompile_material(m)
    save_asset(m)
    return m


def generate_3_skeletal_lods(sk_mesh):
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    policy_path = f"{DEST_ROOT}/LOD_SteleCantor_Distance"
    if lib.does_asset_exist(policy_path):
        policy = u.load_asset(policy_path)
    else:
        fac = u.DataAssetFactory()
        fac.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = tools.create_asset("LOD_SteleCantor_Distance", DEST_ROOT, u.SkeletalMeshLODSettings, fac)

    groups = []
    for ratio, screen in ((1.0, 1.0), (0.53, 0.18), (0.24, 0.07)):
        g = u.SkeletalMeshLODGroupSettings()
        red = g.get_editor_property("reduction_settings")
        for k, v in dict(
            base_lod=0,
            num_of_triangles_percentage=ratio,
            num_of_vert_percentage=ratio,
            max_bones_per_vertex=8,
            enforce_bone_boundaries=True,
            merge_coincident_vert_bones=False,
            welding_threshold=0.0,
            recalc_normals=False,
            lock_edges=False,
        ).items():
            red.set_editor_property(k, v)
        g.set_editor_property("reduction_settings", red)
        g.set_editor_property("screen_size", u.PerPlatformFloat(default=screen))
        groups.append(g)

    policy.set_editor_property("lod_groups", groups)
    sk_mesh.modify()
    sk_mesh.set_editor_property("support_ray_tracing", False)
    sk_mesh.set_editor_property("lod_settings", policy)
    ok = sk_sub.regenerate_lod(sk_mesh, 3, False, False)
    if not ok:
        raise RuntimeError("SkeletalMesh 3-LOD generation failed for SK_SteleCantor!")
    save_asset(policy)
    lod_count = sk_sub.get_lod_count(sk_mesh)
    receipt["lods"] = [f"LOD{i}" for i in range(lod_count)]
    print(f"[SC LOD OK] count={lod_count}", flush=True)


def main():
    # 1) Build PBR Body Material + Approved DNW2 Beer-Lambert Abyss Fluid Material
    body_mat  = build_body_pbr_material()
    fluid_mat = build_approved_abyss_fluid_material()

    # 2) Import Skeletal Mesh (Non-Nanite, 64 bones, V4 True Midline Cranial Fissure)
    sk_mesh = import_file(SRC_ROOT / "Export" / "SK_SteleCantor.fbx", "", fbx_options(True))
    skeleton = sk_mesh.get_editor_property("skeleton")
    pa = sk_mesh.get_editor_property("physics_asset")
    if not skeleton or not pa:
        raise RuntimeError("Missing skeleton or physics asset after SK_SteleCantor import!")

    # Bind M_SteleCantor cleanly onto all slots
    slots = u.Array(u.SkeletalMaterial)
    for sl in sk_mesh.get_editor_property("materials"):
        sl.set_editor_property("material_interface", body_mat)
        slots.append(sl)
    sk_mesh.set_editor_property("materials", slots)

    # 3) Author 18-body anatomical Powered Ragdoll V3 PhysicsAsset via C++ helper!
    if not u.SteleCantorLord.prepare_stele_cantor_physics(sk_mesh):
        raise RuntimeError("ASteleCantorLord::PrepareSteleCantorPhysics returned false!")

    # 4) Build 3 Non-Nanite LODs for GPU efficiency
    generate_3_skeletal_lods(sk_mesh)

    save_asset(skeleton)
    save_asset(pa)
    save_asset(sk_mesh)

    # 5) Import ALL 16 60fps Animations!
    clip_names = [
        "A_SC_Idle_Closed",
        "A_SC_Walk",
        "A_SC_Chase",
        "A_SC_HitReact",
        "A_SC_Stun_Loop",
        "A_SC_Knockdown",
        "A_SC_GetUp",
        "A_SC_Death",
        "A_SC_Attack_WideSweep_Combo",
        "A_SC_Attack_WideSweep",
        "A_SC_Attack_WideSweep_L",
        "A_SC_Attack_AbyssSpraySweep",
        "A_SC_Pounce_Windup",
        "A_SC_Pounce_Flight",
        "A_SC_Pounce_PinSpray",
        "A_SC_Pounce_Backstep",
    ]
    anim_dir = SRC_ROOT / "Animations"
    for cname in clip_names:
        anim = import_file(anim_dir / f"{cname}.fbx", "Animations", fbx_options(False, skeleton=skeleton))
        dur = float(anim.get_play_length())
        receipt["animations"][cname] = {"duration_s": round(dur, 4), "path": anim.get_path_name()}
        save_asset(anim)

    # 6) Package Unified Merged DNW2 Fluid Cache (Slot 0 = PinSpray, Slot 1 = WideSpraySweep) -> DA_SC_AbyssFlow!
    dnw2_bin = FLUID_ROOT / "SC_AbyssFlow_DNW2.bin"
    water_da = u.SteleCantorLord.prepare_stele_cantor_water(str(dnw2_bin))
    if not water_da:
        raise RuntimeError(f"PrepareSteleCantorWater failed for {dnw2_bin}")
    save_asset(water_da)
    receipt["water"] = {
        "dnw2_source": str(dnw2_bin),
        "data_asset": water_da.get_path_name(),
        "material": fluid_mat.get_path_name(),
        "shader_source": str(FLUID_ROOT / "SteleCantor_AbyssFluid.ush"),
    }

    receipt_path = SRC_ROOT / "Receipts" / "ue5_import_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[STELECANTOR UE5 IMPORT COMPLETE] {len(receipt['saved'])} assets saved -> {receipt_path}", flush=True)


if __name__ == "__main__":
    main()
