"""UE 5.8 Headless Upgrade for Pavel's Left-Punch Converging Arcane Filaments VFX (Photorealistic V2):
  - Upgrades `M_Pavel_LeftPunchLine` to a photographic optical plasma-filament shader:
      * View-angle radial core Fresnel (`pow(abs(dot(N, V)), 1.75)`) -> razor-bright pale ice-white center spine
        fading smoothly into translucent abyssal sapphire atmospheric halo (zero hard polygon stick edges!).
      * Asymmetric rushing comet profile (crisp bright head at u≈0.82 pointing into left fist + long silky
        fading wispy tail with subtle traveling shimmer along the filament).
      * Clamped `EyeAdaptationInverse` `[0.35, 2.10]` -> realistic intensity in both dark dungeons & daylight.
  - Upgrades `SM_Pavel_EnergyLine` to a sleek 8-sided ultra-tapered aerodynamic needle filament (48 tris).
"""
from __future__ import annotations

import math
import unreal as ue

lib = ue.EditorAssetLibrary
asset_tools = ue.AssetToolsHelpers.get_asset_tools()
MEL = ue.MaterialEditingLibrary

MAT_DEST = "/Game/Monsters/ScorchedFireMage/Materials"
MESH_DEST = "/Game/Monsters/ScorchedFireMage/Meshes"


def main():
    mat_pkg = f"{MAT_DEST}/M_Pavel_LeftPunchLine"
    mat = ue.load_asset(mat_pkg) if lib.does_asset_exist(mat_pkg) else asset_tools.create_asset("M_Pavel_LeftPunchLine", MAT_DEST, ue.Material, ue.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("two_sided", False)  # Single-sided so Fresnel dot(N,V) reads smooth optical tube profile!
    for usage in (ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, ue.MaterialUsage.MATUSAGE_STATIC_LIGHTING):
        try:
            MEL.set_material_usage(mat, usage)
        except Exception:
            pass

    n_uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -820, -240)
    n_time = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -820, -120)
    n_wpos = MEL.create_material_expression(mat, ue.MaterialExpressionWorldPosition, -820, 0)
    n_cpos = MEL.create_material_expression(mat, ue.MaterialExpressionCameraPositionWS, -820, 120)
    n_wnrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -820, 240)
    n_inten = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -820, 360)
    n_inten.set_editor_property("parameter_name", "LineIntensity")
    n_inten.set_editor_property("default_value", 1.0)

    n_eai = MEL.create_material_expression(mat, ue.MaterialExpressionEyeAdaptationInverse, -820, 480)
    n_one = MEL.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -1040, 480)
    n_one.set_editor_property("constant", ue.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.connect_material_expressions(n_one, "", n_eai, "LightValueInput")

    custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -320, 40)
    pins = []
    for pname in ("UV", "T", "WorldPos", "CamPos", "WorldNrm", "Intensity", "RawInv"):
        p = ue.CustomInput(); p.set_editor_property("input_name", pname); pins.append(p)
    custom.set_editor_property("inputs", pins)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", """// Photorealistic ultra-fine converging sapphire arcane air-filament (optical core + translucent halo)
float u = saturate(UV.x);
float3 V = normalize(CamPos - WorldPos);
float3 N = normalize(WorldNrm);

// Smooth radial optical beam profile (bright hair-thin spine, soft feathering edges -> zero hard polygon tube!)
float ndv = saturate(abs(dot(N, V)));
float softHalo = pow(ndv, 1.45);
float razorCore = pow(ndv, 3.80);

// Asymmetric rushing comet streak: long silky wispy fading tail (0..0.72) -> hot pinpoint leading head (0.76..0.92) -> clean tip fade
float tailFade = pow(smoothstep(0.0, 0.78, u), 1.45);
float tipFade = smoothstep(1.0, 0.84, u);
float headSpark = exp(-pow((u - 0.82) / 0.14, 2.0));

// Subtle living ionized air shimmer travelling along the filament toward the fist
float wave = 0.78 + 0.22 * sin(u * 21.0 - T * 28.0 + dot(WorldPos, float3(0.09, 0.11, 0.07)));

// Realistic optical palette: deep abyssal sapphire halo -> glacier-cyan mid -> razor ice-white inner filament spine
float3 haloCol = float3(0.035, 0.19, 1.15);
float3 midCol  = float3(0.16,  0.58, 1.95);
float3 coreCol = float3(0.68,  0.92, 2.45);

float3 col = haloCol * (softHalo * 0.70) + lerp(midCol, coreCol, saturate(headSpark * 0.75 + razorCore * 0.55)) * razorCore;
float longitudinal = tailFade * tipFade * (0.62 + 0.85 * headSpark) * wave;
float safeInv = clamp(RawInv.x, 0.35, 2.10);

return col * (longitudinal * Intensity * 2.15 * safeInv);
""")
    MEL.connect_material_expressions(n_uv, "", custom, "UV")
    MEL.connect_material_expressions(n_time, "", custom, "T")
    MEL.connect_material_expressions(n_wpos, "", custom, "WorldPos")
    MEL.connect_material_expressions(n_cpos, "", custom, "CamPos")
    MEL.connect_material_expressions(n_wnrm, "", custom, "WorldNrm")
    MEL.connect_material_expressions(n_inten, "", custom, "Intensity")
    MEL.connect_material_expressions(n_eai, "", custom, "RawInv")
    MEL.connect_material_property(custom, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    errs = MEL.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_Pavel_LeftPunchLine V2 compile errors: {errs}")
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print(f"[PAVEL-VFX-V2-MAT-OK] {mat_pkg} (SM6 0 errors, optical Fresnel filament!)", flush=True)

    # Upgrade SM_Pavel_EnergyLine: sleek 8-sided ultra-tapered aerodynamic comet filament (48 tris)
    mesh_pkg = f"{MESH_DEST}/SM_Pavel_EnergyLine"
    dm = ue.DynamicMesh()
    n_sides = 8
    rings = [
        (-0.50, 0.02, 0.00),
        (-0.12, 0.22, 0.38),
        ( 0.26, 0.44, 0.76),
        ( 0.42, 0.32, 0.92),
        ( 0.50, 0.02, 1.00),
    ]
    verts, uvs, tris = [], [], []
    for x, r, uc in rings:
        for s in range(n_sides):
            a = math.tau * s / n_sides
            verts.append(ue.Vector(x, r * math.cos(a), r * math.sin(a)))
            uvs.append(ue.Vector2D(uc, s / float(n_sides)))
    for ri in range(len(rings) - 1):
        b0, b1 = ri * n_sides, (ri + 1) * n_sides
        for s in range(n_sides):
            ns = (s + 1) % n_sides
            tris.append(ue.IntVector(b0 + s, b1 + s, b1 + ns))
            tris.append(ue.IntVector(b0 + s, b1 + ns, b0 + ns))
    ue.GeometryScript_MeshEdits.append_buffers_to_mesh(
        dm, ue.GeometryScriptSimpleMeshBuffers(vertices=verts, uv0=uvs, triangles=tris), 0, True
    )
    sm = ue.load_asset(mesh_pkg)
    ue.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
        dm, sm, ue.GeometryScriptCopyMeshToAssetOptions(replace_materials=True, new_materials=[mat]),
        ue.GeometryScriptMeshWriteLOD(),
    )
    sm.set_material(0, mat)
    static_editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)
    static_editor.remove_collisions(sm)
    sm.modify()
    lib.save_loaded_asset(sm, False)
    print(f"[PAVEL-VFX-V2-MESH-OK] {mesh_pkg} ({len(tris)} tris, sleek 8-sided tapered comet)", flush=True)


if __name__ == "__main__":
    main()
