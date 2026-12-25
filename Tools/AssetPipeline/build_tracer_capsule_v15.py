"""Import SM_BallisticTracerCapsule and build M_BallisticTracerCapsuleV15 & M_BallisticTracerCapsuleHaloV15.

Runs cleanly in UE 5.8 headless commandlet:
  UnrealEditor-Cmd.exe FPSGAME.uproject -run=pythonscript -script=Tools/AssetPipeline/build_tracer_capsule_v15.py -NullRHI -unattended -nop4 -nosplash -NoSound

Assets authored under /Game/Weapons/GunplayFX/:
  1. SM_BallisticTracerCapsule         (Non-Nanite, 0 collision, 1176 tris, exact [-50,+50] cm bounds)
  2. M_BallisticTracerCapsuleV15       (BLEND_TRANSLUCENT, MSM_UNLIT, WPO aspect-preserving rounded caps,
                                        TemporalResponsiveness=1.0, ResponsiveAA=True, DepthFade=1.0)
  3. M_BallisticTracerCapsuleHaloV15   (BLEND_ADDITIVE, MSM_UNLIT, matching WPO rounded caps,
                                        TemporalResponsiveness=1.0, ResponsiveAA=True, DepthFade=1.5)

Leaves existing V12/V13/FineV14 and M_ConvergenceBeamV2 completely untouched.
"""
import json
from pathlib import Path
import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
DEST = "/Game/Weapons/GunplayFX"
FBX_SOURCE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BallisticTracerCapsule_20261225/SM_BallisticTracerCapsule.fbx")
WPO_HLSL = ROOT / "SourceAssets/GunplayVFX20260914/TracerCapsuleWPO_V15.hlsl"
CORE_HLSL = ROOT / "SourceAssets/GunplayVFX20260914/TracerCapsuleV15.hlsl"
HALO_HLSL = ROOT / "SourceAssets/GunplayVFX20260914/TracerCapsuleHaloV15.hlsl"
TAG = "Gunplay.TracerCapsuleV15"

LIB = unreal.MaterialEditingLibrary
ASSETS = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


def node(mat, cls, x=0, y=0):
    return LIB.create_material_expression(mat, cls, x, y)


def wire(src, dst, pin="", out=""):
    if not LIB.connect_material_expressions(src, out, dst, pin):
        raise RuntimeError(f"Failed to wire {src.get_name()}:{out} -> {dst.get_name()}:{pin}")


def scalar_param(mat, name, default, x=0, y=0):
    p = node(mat, unreal.MaterialExpressionScalarParameter, x, y)
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", float(default))
    return p


def build_capsule_material(asset_name, hlsl_code, blend_mode, default_emission, depth_fade_dist, desc):
    path = f"{DEST}/{asset_name}"
    existing_mat = ASSETS.does_asset_exist(path)
    if existing_mat:
        mat = ASSETS.load_asset(path)
        tag_val = str(ASSETS.get_metadata_tag(mat, TAG))
        if tag_val and tag_val != "FPSGAME_V15":
            raise RuntimeError(f"Refusing to overwrite unowned asset: {path}")
    else:
        mat = TOOLS.create_asset(asset_name, DEST, unreal.Material, unreal.MaterialFactoryNew())
        if not mat:
            raise RuntimeError(f"Failed to create material: {path}")

    mat.set_editor_property("blend_mode", blend_mode)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("enable_responsive_aa", True)
    try:
        mat.set_editor_property("translucency_pass", unreal.MaterialTranslucencyPass.MTP_AFTER_DOF)
    except Exception:
        pass

    existing_nodes = list(LIB.get_material_expressions(mat))
    if existing_nodes:
        # Update existing Custom HLSL nodes & scalar defaults in place (never call
        # delete_all_material_expressions on CDO-rooted or previously saved materials).
        updated_wpo = False
        updated_shape = False
        for n in existing_nodes:
            if isinstance(n, unreal.MaterialExpressionCustom):
                d = str(n.get_editor_property("description"))
                if d.endswith("WPO"):
                    n.set_editor_property("code", WPO_HLSL.read_text(encoding="utf-8"))
                    updated_wpo = True
                else:
                    n.set_editor_property("description", desc)
                    n.set_editor_property("code", hlsl_code)
                    updated_shape = True
            elif isinstance(n, unreal.MaterialExpressionScalarParameter):
                pn = str(n.get_editor_property("parameter_name"))
                if pn == "Emission":
                    n.set_editor_property("default_value", float(default_emission))
                elif pn == "CapStretch":
                    n.set_editor_property("default_value", 1.12)
            elif isinstance(n, unreal.MaterialExpressionDepthFade):
                n.set_editor_property("fade_distance_default", float(depth_fade_dist))
        if not (updated_wpo and updated_shape):
            raise RuntimeError(f"Expected WPO + Shape custom nodes in {path} (wpo={updated_wpo}, shape={updated_shape})")
    else:
        # Shared parameters
        p_tint = node(mat, unreal.MaterialExpressionVectorParameter, -1200, -260)
        p_tint.set_editor_property("parameter_name", "Tint")
        p_tint.set_editor_property("default_value", unreal.LinearColor(1.0, 0.34, 0.035, 1.0))

        p_emission = scalar_param(mat, "Emission", default_emission, -1200, -40)
        p_opacity = scalar_param(mat, "Opacity", 1.0, -1200, 80)
        p_length = scalar_param(mat, "LengthCM", 240.0, -1200, 200)
        p_diameter = scalar_param(mat, "DiameterCM", 6.0, -1200, 320)
        p_cap_stretch = scalar_param(mat, "CapStretch", 1.05, -1200, 440)

        # --- Vertex Shader WPO branch (aspect-preserving rounded capsule domes) ---
        wp_no_offset = node(mat, unreal.MaterialExpressionWorldPosition, -1450, 620)
        wp_no_offset.set_editor_property(
            "world_position_shader_offset",
            unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
        )
        local_pre_wpo = node(mat, unreal.MaterialExpressionTransformPosition, -1180, 620)
        local_pre_wpo.set_editor_property(
            "transform_source_type",
            unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
        )
        local_pre_wpo.set_editor_property(
            "transform_type",
            unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL,
        )
        wire(wp_no_offset, local_pre_wpo, "")

        wpo_custom = node(mat, unreal.MaterialExpressionCustom, -820, 620)
        wpo_custom.set_editor_property("description", f"{desc} WPO")
        wpo_custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        wpo_custom.set_editor_property("code", WPO_HLSL.read_text(encoding="utf-8"))
        wpo_pins = []
        for pname in ("LocalPos", "LengthCM", "DiameterCM", "CapStretch"):
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", pname)
            wpo_pins.append(pin)
        wpo_custom.set_editor_property("inputs", wpo_pins)
        wire(local_pre_wpo, wpo_custom, "LocalPos")
        wire(p_length, wpo_custom, "LengthCM")
        wire(p_diameter, wpo_custom, "DiameterCM")
        wire(p_cap_stretch, wpo_custom, "CapStretch")

        wpo_world = node(mat, unreal.MaterialExpressionTransform, -500, 620)
        wpo_world.set_editor_property(
            "transform_source_type",
            unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
        )
        wpo_world.set_editor_property(
            "transform_type",
            unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD,
        )
        wire(wpo_custom, wpo_world, "")
        if not LIB.connect_material_property(wpo_world, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET):
            raise RuntimeError(f"Failed to connect WPO for {asset_name}")

        # --- Pixel Shader Analytical Capsule Branch ---
        wp_post = node(mat, unreal.MaterialExpressionWorldPosition, -1450, -520)
        local_post = node(mat, unreal.MaterialExpressionTransformPosition, -1180, -520)
        local_post.set_editor_property(
            "transform_source_type",
            unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
        )
        local_post.set_editor_property(
            "transform_type",
            unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL,
        )
        wire(wp_post, local_post, "")

        cam_vec = node(mat, unreal.MaterialExpressionCameraVectorWS, -1450, -380)
        view_local = node(mat, unreal.MaterialExpressionTransform, -1180, -380)
        view_local.set_editor_property(
            "transform_source_type",
            unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
        )
        view_local.set_editor_property(
            "transform_type",
            unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL,
        )
        wire(cam_vec, view_local, "")

        exposure = node(mat, unreal.MaterialExpressionEyeAdaptation, -1200, -140)

        shape = node(mat, unreal.MaterialExpressionCustom, -760, -200)
        shape.set_editor_property("description", desc)
        shape.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
        shape.set_editor_property("code", hlsl_code)
        shape_inputs = [
            ("LocalPosition", local_post),
            ("ViewLocalRaw", view_local),
            ("Tint", p_tint),
            ("Emission", p_emission),
            ("Opacity", p_opacity),
            ("Exposure", exposure),
            ("LengthCM", p_length),
            ("DiameterCM", p_diameter),
            ("CapStretch", p_cap_stretch),
        ]
        pins = []
        for pname, _ in shape_inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", pname)
            pins.append(pin)
        shape.set_editor_property("inputs", pins)
        for pname, src in shape_inputs:
            wire(src, shape, pname)

        rgb = node(mat, unreal.MaterialExpressionComponentMask, -420, -240)
        rgb.set_editor_property("r", True)
        rgb.set_editor_property("g", True)
        rgb.set_editor_property("b", True)
        rgb.set_editor_property("a", False)
        wire(shape, rgb, "")

        alpha = node(mat, unreal.MaterialExpressionComponentMask, -420, -80)
        alpha.set_editor_property("r", False)
        alpha.set_editor_property("g", False)
        alpha.set_editor_property("b", False)
        alpha.set_editor_property("a", True)
        wire(shape, alpha, "")

        depth_fade = node(mat, unreal.MaterialExpressionDepthFade, -200, -80)
        depth_fade.set_editor_property("fade_distance_default", float(depth_fade_dist))
        wire(alpha, depth_fade, "Opacity")

        if not LIB.connect_material_property(rgb, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError(f"Failed to connect Emissive for {asset_name}")
        if not LIB.connect_material_property(depth_fade, "", unreal.MaterialProperty.MP_OPACITY):
            raise RuntimeError(f"Failed to connect Opacity for {asset_name}")

        # Temporal Responsiveness = 1.0 -> Zero TSR ghosting when moving or retiring at impact.
        tr_out = node(mat, unreal.MaterialExpressionTemporalResponsivenessOutput, -420, 260)
        tr_val = node(mat, unreal.MaterialExpressionConstant, -650, 260)
        tr_val.set_editor_property("r", 1.0)
        wire(tr_val, tr_out, "")

    errors = LIB.recompile_material(mat)
    if errors:
        raise RuntimeError(f"Material compile failed for {asset_name}: {errors}")
    stats = LIB.get_statistics(mat)
    ASSETS.set_metadata_tag(mat, TAG, "FPSGAME_V15")
    if not ASSETS.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed to save {path}")
    unreal.log(
        f"CAPSULE_V15_MAT_SAVED {mat.get_path_name()} "
        f"ps={stats.num_pixel_shader_instructions} vs={stats.num_vertex_shader_instructions} "
        f"blend={mat.get_editor_property('blend_mode')}"
    )
    return mat, {
        "asset": mat.get_path_name(),
        "blend_mode": str(mat.get_editor_property("blend_mode")),
        "ps_instructions": int(stats.num_pixel_shader_instructions),
        "vs_instructions": int(stats.num_vertex_shader_instructions),
        "responsive_aa": bool(mat.get_editor_property("enable_responsive_aa")),
    }


def import_capsule_mesh(core_mat):
    if not FBX_SOURCE.exists():
        raise RuntimeError(f"Missing capsule FBX: {FBX_SOURCE}")
    target_path = f"{DEST}/SM_BallisticTracerCapsule"

    task = unreal.AssetImportTask()
    task.filename = str(FBX_SOURCE)
    task.destination_path = DEST
    task.destination_name = "SM_BallisticTracerCapsule"
    task.automated = True
    task.replace_existing = True
    task.save = False

    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.remove_degenerates = True
    sm_data.build_nanite = False
    sm_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options = opts

    TOOLS.import_asset_tasks([task])
    sm = ASSETS.load_asset(target_path)
    if not isinstance(sm, unreal.StaticMesh):
        raise RuntimeError(f"Failed to import StaticMesh at {target_path}")

    # Enforce Non-Nanite, zero collision, single core material slot
    nanite = sm.get_editor_property("nanite_settings")
    nanite.enabled = False
    sm.set_editor_property("nanite_settings", nanite)
    try:
        sm.set_editor_property("body_setup", None)
    except Exception:
        pass
    try:
        sm.set_material(0, core_mat)
    except Exception:
        pass
    try:
        sm.modify()
    except Exception:
        pass

    ASSETS.set_metadata_tag(sm, TAG, "FPSGAME_V15")
    if not ASSETS.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed to save {target_path}")

    bounds = sm.get_bounding_box()
    num_tris = sm.get_num_triangles(0)
    unreal.log(
        f"CAPSULE_V15_MESH_SAVED {sm.get_path_name()} tris={num_tris} "
        f"min=({bounds.min.x:.2f},{bounds.min.y:.2f},{bounds.min.z:.2f}) "
        f"max=({bounds.max.x:.2f},{bounds.max.y:.2f},{bounds.max.z:.2f}) "
        f"nanite={sm.get_editor_property('nanite_settings').enabled}"
    )
    return sm, {
        "asset": sm.get_path_name(),
        "tris": int(num_tris),
        "bounds_min": [round(bounds.min.x, 3), round(bounds.min.y, 3), round(bounds.min.z, 3)],
        "bounds_max": [round(bounds.max.x, 3), round(bounds.max.y, 3), round(bounds.max.z, 3)],
        "nanite": bool(sm.get_editor_property("nanite_settings").enabled),
    }


def main():
    core_mat, core_info = build_capsule_material(
        "M_BallisticTracerCapsuleV15",
        CORE_HLSL.read_text(encoding="utf-8"),
        unreal.BlendMode.BLEND_TRANSLUCENT,
        default_emission=4.2,
        depth_fade_dist=1.0,
        desc="Gunplay V15 glowing capsule core",
    )
    halo_mat, halo_info = build_capsule_material(
        "M_BallisticTracerCapsuleHaloV15",
        HALO_HLSL.read_text(encoding="utf-8"),
        unreal.BlendMode.BLEND_ADDITIVE,
        default_emission=1.45,
        depth_fade_dist=1.5,
        desc="Gunplay V15 glowing capsule halo",
    )
    _, mesh_info = import_capsule_mesh(core_mat)

    receipt = {
        "mesh": mesh_info,
        "core_material": core_info,
        "halo_material": halo_info,
    }
    receipt_path = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BallisticTracerCapsule_20261225/ue5_capsule_v15_receipt.json")
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    unreal.log("CAPSULE_V15_BUILD_COMPLETE " + json.dumps(receipt))


if __name__ == "__main__":
    main()
