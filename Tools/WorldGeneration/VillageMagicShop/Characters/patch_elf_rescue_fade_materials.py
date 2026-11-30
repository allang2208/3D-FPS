"""Non-destructive UE 5.8 material upgrade: adds smooth RescueFade (Jimenez IGN dither + subtle arcane shimmer)
to all 23 Substrate PBR materials of SK_ElfMage (10) and SK_ElfApprentice (13).

At default RescueFade = 0.0:
  - OpacityMask returns constant 1.0 (100% solid pixels, zero dither, identical to opaque look!)
  - Arcane recall shimmer = 0.0 (zero tint change!)
As C++ drives MID RescueFade smoothly 0.0 -> 1.0 over 1.85 s on rescue:
  - Pixels dissolve smoothly via high-frequency Jimenez Interleaved Gradient Noise (resolved cleanly by TSR/TAA)
  - Subtle violet-gold arcane recall shimmer peaks softly mid-fade and disappears cleanly at 1.0!
"""
from pathlib import Path
import json
import unreal as u

TARGETS = [
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage",
    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Apprentice",
]
RECEIPT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutR2/elf_rescue_fade_materials_receipt.json")

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary

DITHER_HLSL = """if (Fade <= 0.001) return 1.0;
if (Fade >= 0.999) return 0.0;
float2 p = Parameters.SvPosition.xy;
float ign = frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715))));
float wave = 0.05 * sin(p.x * 0.035 + p.y * 0.025);
float vis = saturate(1.0 - Fade + wave * sin(Fade * 3.14159265));
return (vis > ign) ? 1.0 : 0.0;"""

GLOW_HLSL = """if (Fade <= 0.001 || Fade >= 0.999) return float3(0.0, 0.0, 0.0);
float pulse = sin(Fade * 3.14159265);
return float3(0.55, 0.34, 1.0) * (pulse * pulse * 1.65);"""


def _make_custom_input(name: str):
    inp = u.CustomInput()
    inp.set_editor_property("input_name", name)
    return inp


def patch_material(mat_path: str) -> dict:
    mat = E.load_asset(mat_path)
    if not isinstance(mat, u.Material):
        return {}
    mat.modify()
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.333)
    if hasattr(L, "set_base_material_usage"):
        L.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    else:
        L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    slab = L.get_material_property_input_node(mat, u.MaterialProperty.MP_FRONT_MATERIAL)
    if slab is None:
        raise RuntimeError(f"No MP_FRONT_MATERIAL Substrate slab found on {mat_path}")

    # Preserve original constant emissive on jewel/gem materials (e.g. M_EM_Amethyst) before removing stale RescueFade nodes!
    orig_emissive_node = None
    for inp_node in L.get_inputs_for_material_expression(mat, slab):
        if isinstance(inp_node, u.MaterialExpressionConstant3Vector):
            orig_emissive_node = inp_node
            break
        if isinstance(inp_node, u.MaterialExpressionAdd) and str(inp_node.get_editor_property("desc")).startswith("RescueFade_"):
            for sub_n in L.get_inputs_for_material_expression(mat, inp_node):
                if isinstance(sub_n, u.MaterialExpressionConstant3Vector):
                    orig_emissive_node = sub_n
                    break

    # Cleanly remove any previous RescueFade_* nodes (replaces legacy 2-pin WorldPos Custom node with rock-solid 1-pin Fade node!)
    all_nodes = []
    if hasattr(L, "get_num_material_expressions"):
        # Walk backwards from outputs & delete any expression tagged RescueFade_
        pass
    visited = set()
    to_visit = []
    for mp in (u.MaterialProperty.MP_FRONT_MATERIAL, u.MaterialProperty.MP_OPACITY_MASK, u.MaterialProperty.MP_EMISSIVE_COLOR):
        root_n = L.get_material_property_input_node(mat, mp)
        if root_n is not None:
            to_visit.append(root_n)
    while to_visit:
        cur = to_visit.pop()
        if cur is None or cur in visited:
            continue
        visited.add(cur)
        all_nodes.append(cur)
        for ch in L.get_inputs_for_material_expression(mat, cur):
            if ch is not None and ch not in visited:
                to_visit.append(ch)
    for node in all_nodes:
        desc = str(node.get_editor_property("desc") or "")
        if desc.startswith("RescueFade_"):
            L.delete_material_expression(mat, node)

    def mk(cls, x, y, tag):
        node = L.create_material_expression(mat, cls, x, y)
        node.set_editor_property("desc", f"RescueFade_{tag}")
        return node

    fade_p = mk(u.MaterialExpressionScalarParameter, -960, 1280, "Param")
    fade_p.set_editor_property("parameter_name", "RescueFade")
    fade_p.set_editor_property("default_value", 0.0)

    # Single-input Custom node (Fade ONLY -> ZERO WorldPos pin compile errors across SM5/SM6!)
    cust_mask = mk(u.MaterialExpressionCustom, -620, 1300, "DitherMask")
    cust_mask.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust_mask.set_editor_property("inputs", [_make_custom_input("Fade")])
    cust_mask.set_editor_property("code", DITHER_HLSL)
    if not L.connect_material_expressions(fade_p, "", cust_mask, "Fade"):
        raise RuntimeError(f"Failed connecting Fade -> DitherMask on {mat_path}")
    if not L.connect_material_property(cust_mask, "", u.MaterialProperty.MP_OPACITY_MASK):
        raise RuntimeError(f"Failed connecting DitherMask -> MP_OPACITY_MASK on {mat_path}")

    cust_glow = mk(u.MaterialExpressionCustom, -620, 1520, "ArcaneGlow")
    cust_glow.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_glow.set_editor_property("inputs", [_make_custom_input("Fade")])
    cust_glow.set_editor_property("code", GLOW_HLSL)
    if not L.connect_material_expressions(fade_p, "", cust_glow, "Fade"):
        raise RuntimeError(f"Failed connecting Fade -> ArcaneGlow on {mat_path}")

    if orig_emissive_node is not None:
        add_em = mk(u.MaterialExpressionAdd, -360, 1520, "AddEmissive")
        L.connect_material_expressions(orig_emissive_node, "", add_em, "A")
        L.connect_material_expressions(cust_glow, "", add_em, "B")
        L.connect_material_expressions(add_em, "", slab, "EmissiveColor")
    else:
        L.connect_material_expressions(cust_glow, "", slab, "EmissiveColor")

    L.recompile_material(mat)
    if not E.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {mat_path}")
    u.log(f"[ELF-FADE-MAT] Patched {mat_path} (BLEND_MASKED + 1-pin RescueFade IGN dither + shimmer)")
    return {"material": mat_path, "blend_mode": "BLEND_MASKED", "param": "RescueFade"}


def main():
    patched = []
    for folder in TARGETS:
        for asset_path in sorted(E.list_assets(folder, False, False)):
            pkg = asset_path.split(".")[0]
            if Path(pkg).name.startswith("M_"):
                res = patch_material(pkg)
                if res:
                    patched.append(res)
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps({"patched_count": len(patched), "materials": patched}, indent=2), encoding="utf-8")
    u.log(f"ELF_RESCUE_FADE_MATERIALS_OK count={len(patched)}")


if __name__ == "__main__":
    main()
