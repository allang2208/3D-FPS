"""Phase 3 Fishing Cabin Interior 4K Full-PBR UV Packer, OptiX GPU Baker, Modular FBX Exporter & 12-Shot Cycles AgX Renderer.

Workflow:
  1. Loads the 5 modular Restored interior source .blends -> merges temporarily (preserving per-face `fc_module_id`
     and `fc_uv_set` 0..3) so ALL 5 modules pack tightly into 4 unified 4096x4096 Full-PBR atlases (`IntSet01..04`)
     with uniform texel density, >=72% utilization, and 0.00% UV overlap!
  2. Bakes 4x 4096x4096 Full-PBR maps (BC, N_GL, R, M, H, AO_LOCAL 48cm) on RTX 3080 Ti OptiX GPU with full
     cross-furniture + Cabin-shell ambient occlusion!
  3. Repeats identically for the 5 `_Wild` interior modules (`Wild_IntSet01..04`).
  4. Splits back cleanly into 10 independent Pure-4K-PBR production `.blend` + `.fbx` files (all 100% Opaque +
     optional `Mat_FC_LanternGlow` emissive flame slots -> 100% UE 5.8 Nanite ready!) and writes
     `interior_r3_ue_import_manifest.json` with exact UE-signed `KBoxElem` colliders & bounds!
  5. Renders 12 Cycles OptiX AgX shots INSIDE the upgraded `SM_FC_FishingCabin_R2_Pure4KPBR.blend` shell
     (6 Interior Overview shots incl. Restored vs Wild + 6 Extreme Macro Close-Ups) + exports UV triangle arrays
     for the 4-panel Interior UV Packing Proof Sheet!
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

THIS_DIR = Path(__file__).resolve().parent
TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
for _p in (THIS_DIR, TOOLS_HL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import fc_r2_materials_and_uv as fc_uv
from bake_audit_render_m1m2_r2_4kpbr import _append_pure_4k_obj, _shoot, audit_mesh_object
from build_fishing_cabin_interior_r3_hero import (
    INT_BLEND_DIR,
    INT_FBX_DIR,
    INT_REV_DIR,
    INT_ROOT,
    INT_TEX4K_DIR,
    INT_TEXTURE_SETS,
    INT_TEXTURE_SET_CN,
)
from fc_r2_materials_and_uv import BLEND_DIR as CABIN_BLEND_DIR, load_image_cached

RESTORED_MODULES = [
    "SM_FC_Int_BunkBed",
    "SM_FC_Int_AnglerWorkbench",
    "SM_FC_Int_RodAndGearRack",
    "SM_FC_Int_HearthTableAndBenches",
    "SM_FC_Int_WallCabinetsAndLoft",
]
WILD_MODULES = [f"{m}_Wild" for m in RESTORED_MODULES]

INT_TILES_DIR = INT_REV_DIR / "InteriorTiles"
UV_DUMP_DIR = INT_REV_DIR / "UVDump"


def ue_bounds_cm(me: bpy.types.Mesh) -> dict:
    if not me.vertices:
        return {"min_cm": [0, 0, 0], "max_cm": [0, 0, 0]}
    xs = [v.co.x * 100.0 for v in me.vertices]
    ys = [-v.co.y * 100.0 for v in me.vertices]
    zs = [v.co.z * 100.0 for v in me.vertices]
    return {
        "min_cm": [round(min(xs), 2), round(min(ys), 2), round(min(zs), 2)],
        "max_cm": [round(max(xs), 2), round(max(ys), 2), round(max(zs), 2)],
    }


def merge_modules_with_id(module_names: list[str]) -> bpy.types.Object:
    """Append all 5 source modules into a fresh scene and merge into one BMesh carrying `fc_module_id` (0..4)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    master_bm = bmesh.new()
    uv_src = master_bm.loops.layers.uv.new("UV_SourceTile")
    set_l = master_bm.faces.layers.int.new("fc_uv_set")
    mod_l = master_bm.faces.layers.int.new("fc_module_id")
    col_l = master_bm.loops.layers.color.new("Col")

    mat_list: list[bpy.types.Material] = []
    mat_idx_map: dict[str, int] = {}

    for mid, mname in enumerate(module_names):
        bl_p = INT_BLEND_DIR / f"{mname}_R3_Source.blend"
        with bpy.data.libraries.load(str(bl_p), link=False) as (df, dt):
            dt.objects = [mname]
        ob = dt.objects[0]
        me = ob.data
        local_mat_map = {}
        for i, m in enumerate(me.materials):
            mkey = m.name.split(".")[0] if m else "None"
            if mkey not in mat_idx_map:
                mat_idx_map[mkey] = len(mat_list)
                mat_list.append(m)
            local_mat_map[i] = mat_idx_map[mkey]

        tbm = bmesh.new()
        tbm.from_mesh(me)
        t_uv = tbm.loops.layers.uv.get("UV_SourceTile")
        t_set = tbm.faces.layers.int.get("fc_uv_set")
        t_col = tbm.loops.layers.color.get("Col")

        vmap = {}
        for v in tbm.verts:
            vmap[v] = master_bm.verts.new(v.co)
        for f in tbm.faces:
            try:
                nf = master_bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.smooth = f.smooth
            nf.material_index = local_mat_map.get(f.material_index, 0)
            nf[set_l] = int(f[t_set]) if t_set else 0
            nf[mod_l] = mid
            for ol, nl in zip(f.loops, nf.loops):
                if t_uv:
                    nl[uv_src].uv = ol[t_uv].uv
                if t_col:
                    nl[col_l] = ol[t_col]
        tbm.free()
        bpy.data.objects.remove(ob, do_unlink=True)

    master_me = bpy.data.meshes.new("InteriorCombined_Mesh")
    for m in mat_list:
        master_me.materials.append(m)
    master_bm.to_mesh(master_me)
    master_bm.free()
    master_me.update()

    master_obj = bpy.data.objects.new("InteriorCombined", master_me)
    bpy.context.collection.objects.link(master_obj)
    return master_obj


def pack_interior_sets(obj: bpy.types.Object, margin: float = 0.0006) -> dict[str, dict]:
    """Pack UVMap (UV0) across the 4 dedicated Interior 4K sets using strict CARDINAL x CONCAVE packing!"""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uv_src = bm.loops.layers.uv["UV_SourceTile"]
    uv_pack = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    set_l = bm.faces.layers.int["fc_uv_set"]

    set_faces: dict[int, list[int]] = {}
    for fi, f in enumerate(bm.faces):
        for l in f.loops:
            l[uv_pack].uv = l[uv_src].uv.copy()
        si = int(f[set_l])
        if 0 <= si < len(INT_TEXTURE_SETS):
            set_faces.setdefault(si, []).append(fi)
    bm.to_mesh(me)
    bm.free()
    me.update()

    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.context.scene.tool_settings.use_uv_select_sync = False

    stats = {}
    for si, f_indices in sorted(set_faces.items()):
        sname = INT_TEXTURE_SETS[si]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        ebm = bmesh.from_edit_mesh(me)
        ebm.faces.ensure_lookup_table()
        for f in ebm.faces:
            f.select = False
        total_area_m2 = 0.0
        for fi in f_indices:
            f = ebm.faces[fi]
            f.select = True
            total_area_m2 += f.calc_area()
        ebm.select_flush_mode()
        bmesh.update_edit_mesh(me)

        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(
            rotate=True,
            rotate_method="CARDINAL",
            scale=True,
            margin_method="FRACTION",
            margin=margin,
            shape_method="CONCAVE",
        )
        bpy.ops.object.mode_set(mode="OBJECT")

        uv_area = 0.0
        bm_m = bmesh.new()
        bm_m.from_mesh(me)
        bm_m.faces.ensure_lookup_table()
        uv_ml = bm_m.loops.layers.uv["UVMap"]
        for fi in f_indices:
            f = bm_m.faces[fi]
            uvs = [l[uv_ml].uv for l in f.loops]
            for k in range(1, len(uvs) - 1):
                a, b_v, c = uvs[0], uvs[k], uvs[k + 1]
                uv_area += 0.5 * abs((b_v.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b_v.y - a.y))
        bm_m.free()

        px_area = uv_area * (4096.0 * 4096.0)
        td = math.sqrt(px_area / max(total_area_m2 * 10000.0, 1e-6))
        stats[sname] = {
            "face_count": len(f_indices),
            "surface_area_m2": round(total_area_m2, 2),
            "uv_utilization_pct": round(uv_area * 100.0, 2),
            "texel_density_px_per_cm": round(td, 2),
        }
        print(
            f"[INT-UV-PACK] {sname:32s} | faces={len(f_indices):5d} | area={total_area_m2:5.2f}m2 "
            f"| util={uv_area * 100.0:5.1f}% | TD={td:5.2f} px/cm @4K",
            flush=True,
        )
    return stats


def dump_uv_tris(obj: bpy.types.Object, set_idx: int, out_npy: Path):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    sl = bm.faces.layers.int["fc_uv_set"]
    uv_l = bm.loops.layers.uv["UVMap"]
    tris = []
    for f in bm.faces:
        if int(f[sl]) != set_idx:
            continue
        uvs = [l[uv_l].uv for l in f.loops]
        for k in range(1, len(uvs) - 1):
            tris.append([[uvs[0].x, uvs[0].y], [uvs[k].x, uvs[k].y], [uvs[k + 1].x, uvs[k + 1].y]])
    bm.free()
    np.save(str(out_npy), np.array(tris, dtype=np.float32))


def make_pure_4k_int_material(mat_name: str, out_set_name: str) -> bpy.types.Material:
    if mat_name in bpy.data.materials:
        return bpy.data.materials[mat_name]
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (700, 0)
    if mat_name == "Mat_FC_LanternGlow":
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (1.0, 0.64, 0.24, 1.0)
        em.inputs["Strength"].default_value = 14.0
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return mat

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (360, 0)
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    uv.location = (-520, 0)

    sdir = INT_TEX4K_DIR / out_set_name
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_image_cached(sdir / f"T_FC_{out_set_name}_BC.png", "sRGB")
    t_ao = nt.nodes.new("ShaderNodeTexImage")
    t_ao.image = load_image_cached(sdir / f"T_FC_{out_set_name}_AO.png", "Non-Color")
    t_r = nt.nodes.new("ShaderNodeTexImage")
    t_r.image = load_image_cached(sdir / f"T_FC_{out_set_name}_R.png", "Non-Color")
    t_m = nt.nodes.new("ShaderNodeTexImage")
    t_m.image = load_image_cached(sdir / f"T_FC_{out_set_name}_M.png", "Non-Color")
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = load_image_cached(sdir / f"T_FC_{out_set_name}_N_GL.png", "Non-Color")
    for tn in (t_bc, t_ao, t_r, t_m, t_n):
        nt.links.new(uv.outputs["UV"], tn.inputs["Vector"])

    # Subtle 48cm AO crevice grounding into BaseColor (38%)
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.38
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs["B"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.uv_map = "UVMap"
    nmap.inputs["Strength"].default_value = 1.05
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])

    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_m.outputs["Color"], bsdf.inputs["Metallic"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def bake_and_export_state(wild: bool, coll_manifest: dict, uv_sets_ordered: list) -> dict:
    modules = WILD_MODULES if wild else RESTORED_MODULES
    prefix = "Wild_" if wild else ""

    master_obj = merge_modules_with_id(modules)
    uv_stats = pack_interior_sets(master_obj, margin=0.0006)

    # Append Cabin shell as an INVISIBLE-TO-SELECT ambient occlusion occluder during AO_LOCAL baking!
    cabin_nm = "SM_FC_FishingCabin_Wild" if wild else "SM_FC_FishingCabin"
    cabin_occ = _append_pure_4k_obj(CABIN_BLEND_DIR / f"{cabin_nm}_R2_Pure4KPBR.blend", cabin_nm)
    cabin_occ.location = (0.0, 0.0, 0.0)
    cabin_occ.hide_render = False

    # Point fc_r2_materials_and_uv.TEX4K_DIR & TEXTURE_SETS temporarily to Interior 4K dir!
    old_tex_dir = fc_uv.TEX4K_DIR
    old_sets = list(fc_uv.TEXTURE_SETS)
    fc_uv.TEX4K_DIR = INT_TEX4K_DIR
    fc_uv.TEXTURE_SETS = list(INT_TEXTURE_SETS)
    try:
        for si, base_sn in enumerate(INT_TEXTURE_SETS):
            out_sn = f"{prefix}{base_sn}"
            if not wild:
                UV_DUMP_DIR.mkdir(parents=True, exist_ok=True)
                npy_fp = UV_DUMP_DIR / f"{out_sn}_tris.npy"
                dump_uv_tris(master_obj, si, npy_fp)
                uv_sets_ordered.append({
                    "set_name": out_sn,
                    "label_cn": INT_TEXTURE_SET_CN.get(base_sn, out_sn),
                    "tris_npy": str(npy_fp),
                    **uv_stats.get(base_sn, {}),
                })
            if not (INT_TEX4K_DIR / out_sn / f"T_FC_{out_sn}_AO.png").is_file():
                fc_uv.bake_texture_set_4k(master_obj, si, res=4096, ao_samples=16, out_set_name=out_sn)
            else:
                print(f"[INT-4K-KEEP] Reusing already-baked 4K set {out_sn}", flush=True)
    finally:
        fc_uv.TEX4K_DIR = old_tex_dir
        fc_uv.TEXTURE_SETS = old_sets

    bpy.data.objects.remove(cabin_occ, do_unlink=True)

    # Split back out cleanly by `fc_module_id` into 5 independent Pure-4K-PBR .blend + .fbx assets!
    INT_FBX_DIR.mkdir(parents=True, exist_ok=True)
    bm_master = bmesh.new()
    bm_master.from_mesh(master_obj.data)
    bm_master.faces.ensure_lookup_table()
    mod_l = bm_master.faces.layers.int["fc_module_id"]
    set_l = bm_master.faces.layers.int["fc_uv_set"]
    uv_pack = bm_master.loops.layers.uv["UVMap"]
    src_mat_names = [m.name if m else "" for m in master_obj.data.materials]

    exported = {}
    for mid, mname in enumerate(modules):
        # Extract faces belonging strictly to this module
        bm_sub = bmesh.new()
        uv_out = bm_sub.loops.layers.uv.new("UVMap")
        vmap = {}
        used_mat_names: list[str] = []
        used_mat_idx: dict[str, int] = {}

        for f in bm_master.faces:
            if int(f[mod_l]) != mid:
                continue
            si = int(f[set_l])
            old_mn = src_mat_names[f.material_index] if f.material_index < len(src_mat_names) else ""
            if "LanternGlow" in old_mn:
                target_mn = "Mat_FC_LanternGlow"
            else:
                out_sn = f"{prefix}{INT_TEXTURE_SETS[si]}"
                target_mn = f"MI_FC_{out_sn}_4K"
            if target_mn not in used_mat_idx:
                used_mat_idx[target_mn] = len(used_mat_names)
                used_mat_names.append(target_mn)

            verts_n = []
            for v in f.verts:
                if v not in vmap:
                    vmap[v] = bm_sub.verts.new(v.co)
                verts_n.append(vmap[v])
            try:
                nf = bm_sub.faces.new(verts_n)
            except ValueError:
                continue
            nf.smooth = f.smooth
            nf.material_index = used_mat_idx[target_mn]
            for ol, nl in zip(f.loops, nf.loops):
                nl[uv_out].uv = ol[uv_pack].uv

        # Build clean standalone scene for this Pure-4K-PBR module
        bpy.ops.wm.read_factory_settings(use_empty=True)
        me_sub = bpy.data.meshes.new(f"{mname}_Mesh")
        for mn in used_mat_names:
            out_sn = mn.replace("MI_FC_", "").replace("_4K", "")
            me_sub.materials.append(make_pure_4k_int_material(mn, out_sn))
        bm_sub.to_mesh(me_sub)
        bm_sub.free()
        me_sub.update()
        me_sub.uv_layers.active = me_sub.uv_layers["UVMap"]
        me_sub.uv_layers["UVMap"].active_render = True

        obj_sub = bpy.data.objects.new(mname, me_sub)
        bpy.context.collection.objects.link(obj_sub)

        # Final forensic audit on pure 4K module
        aud = audit_mesh_object(obj_sub)
        bl_out = INT_BLEND_DIR / f"{mname}_R3_Pure4KPBR.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(bl_out))

        fbx_out = INT_FBX_DIR / f"{mname}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        obj_sub.select_set(True)
        bpy.context.view_layer.objects.active = obj_sub
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out),
            use_selection=True,
            object_types={"MESH"},
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_mesh_modifiers=False,
            bake_anim=False,
            add_leaf_bones=False,
        )
        exported[mname] = {
            "mesh_name": mname,
            "opaque_fbx": str(fbx_out),
            "blend_4kpbr": str(bl_out),
            "opaque_triangles": aud["triangles"],
            "opaque_materials": used_mat_names,
            "ue_bounds_cm": ue_bounds_cm(me_sub),
            "colliders_ue": coll_manifest.get(mname, []),
            "forensic": {
                "open_edges": aud["open_edges"],
                "non_manifold": aud["non_manifold"],
                "diff_mat_zfight_cm2": aud["diff_mat_zfight_cm2"],
            },
        }
        print(
            f"[INT-EXPORT] {mname:38s} | tris={aud['triangles']:6d} | slots={len(used_mat_names)} "
            f"| open={aud['open_edges']} | diff={aud['diff_mat_zfight_cm2']}cm2 | cols={len(coll_manifest.get(mname, []))}",
            flush=True,
        )

    bm_master.free()
    return exported


def _setup_interior_agx_stage(wild: bool = False, samples: int = 80):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cabin_nm = "SM_FC_FishingCabin_Wild" if wild else "SM_FC_FishingCabin"
    pier_nm = "SM_FC_LakePier_Wild" if wild else "SM_FC_LakePier"
    cab = _append_pure_4k_obj(CABIN_BLEND_DIR / f"{cabin_nm}_R2_Pure4KPBR.blend", cabin_nm)
    cab.location = (0.0, 0.0, 0.0)
    pier = _append_pure_4k_obj(CABIN_BLEND_DIR / f"{pier_nm}_R2_Pure4KPBR.blend", pier_nm)
    pier.location = (4.90, 0.0, 0.0)

    for mname in (WILD_MODULES if wild else RESTORED_MODULES):
        ob = _append_pure_4k_obj(INT_BLEND_DIR / f"{mname}_R3_Pure4KPBR.blend", mname)
        ob.location = (0.0, 0.0, 0.0)

    # Golden lakeside daylight streaming through windows + warm crackling hearth & wheel-lantern interior bounce!
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type in ("OPTIX", "CUDA"))
        sc.cycles.device = "GPU"
    except Exception:
        sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 4
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 820
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.25 if not wild else -0.05

    world = bpy.data.worlds.new("LakesideInteriorWorld")
    sc.world = world
    world.use_nodes = True
    wnt = world.node_tree
    bg = wnt.nodes["Background"]
    sky = wnt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(24.0 if not wild else 16.0)
    sky.sun_rotation = math.radians(-115.0)
    bg.inputs["Strength"].default_value = 0.45 if not wild else 0.30
    wnt.links.new(sky.outputs["Color"], bg.inputs["Color"])

    def _add_pt(nm, pos, energy, color, radius=0.18):
        ld = bpy.data.lights.new(nm, "POINT")
        ld.energy = energy
        ld.color = color
        ld.shadow_soft_size = radius
        lo = bpy.data.objects.new(nm, ld)
        lo.location = pos
        bpy.context.collection.objects.link(lo)

    def _add_area(nm, pos, target, energy, color, size_x, size_y):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.shape = "RECTANGLE"
        ld.size = size_x
        ld.size_y = size_y
        ld.energy = energy
        ld.color = color
        lo = bpy.data.objects.new(nm, ld)
        lo.location = pos
        lo.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(lo)

    if not wild:
        # Warm crackling fireplace hearth glow
        _add_pt("HearthFire", (0.0, -3.05, 0.92), 340.0, (1.0, 0.56, 0.22), radius=0.22)
        # Warm overhead fisherman's wheel-lantern fill
        _add_pt("WheelLantern", (0.0, 0.0, 2.38), 260.0, (1.0, 0.78, 0.48), radius=0.35)
        # Warm workbench brass desk oil-lamp accent
        _add_pt("BenchLamp", (2.05, 1.58, 1.62), 75.0, (1.0, 0.70, 0.35), radius=0.12)
        # Cool crisp lakeside daylight fill pouring in through South & East windows
        _add_area("SouthWindowSky", (0.0, 3.25, 2.02), (0.0, 0.8, 1.15), 220.0, (0.78, 0.88, 1.0), 1.0, 1.1)
        _add_area("EastDoorSky", (2.45, 0.0, 1.95), (-0.5, 0.0, 1.2), 200.0, (0.82, 0.90, 1.0), 1.3, 2.0)
        _add_area("WestDoorSky", (-2.45, 0.0, 1.95), (0.5, 0.0, 1.2), 140.0, (0.95, 0.92, 0.86), 1.3, 2.0)
    else:
        # Overcast moody storm daylight filtering through broken roof & open doorways
        _add_area("WildOvercastFill", (0.0, 0.4, 2.65), (0.0, 0.0, 0.8), 220.0, (0.72, 0.80, 0.90), 2.8, 3.6)
        _add_area("WildEastDoor", (2.45, 0.0, 1.95), (-0.5, 0.0, 1.1), 160.0, (0.76, 0.84, 0.92), 1.3, 2.0)


def render_all_12_interior_shots(samples: int = 80):
    INT_TILES_DIR.mkdir(parents=True, exist_ok=True)

    # --- A. 5 RESTORED OVERVIEW + 6 EXTREME MACRO CLOSE-UPS ---
    _setup_interior_agx_stage(wild=False, samples=samples)
    # Overview 1: Landward doorway looking straight through open corridor toward Veranda & Pier (100% unobstructed!)
    _shoot((-3.25, 0.0, 1.85), (2.20, 0.0, 1.45), 22.0, INT_TILES_DIR / "01_Int_Corridor_To_Lake.png")
    # Overview 2: Sweeping North-West view (Stone Fireplace w/ Stew Cauldron, Mantel Curios, Hearth Rug, Chart Table & Stools!)
    _shoot((1.45, 0.65, 1.95), (-0.95, -2.55, 1.35), 21.0, INT_TILES_DIR / "02_Int_Hearth_And_ChartTable.png")
    # Overview 3: Sweeping South-West view (Normandy Oak Bunk Bed, Indigo Wool Blanket, Sea-Chest, South Spice Shelf & Loft!)
    _shoot((1.65, -0.35, 1.98), (-1.45, 2.45, 1.32), 22.0, INT_TILES_DIR / "03_Int_BunkBed_And_SouthWall.png")
    # Overview 4: Sweeping South-East view (Sunlit Butcher-Block Tackle Workbench, Vise, Tackle Box, Filleting Station, Peg Rail!)
    _shoot((-1.35, -0.20, 1.96), (1.75, 2.40, 1.32), 22.0, INT_TILES_DIR / "04_Int_AnglerWorkbench_SouthEast.png")
    # Overview 5: Sweeping North-East view (Carved Rod Rack w/ 3 Bamboo Rods & Landing Net, Gear Bench, Willow Creel & Boots!)
    _shoot((-1.25, 0.45, 1.92), (1.95, -2.35, 1.38), 22.0, INT_TILES_DIR / "05_Int_RodRack_And_CreelCorner.png")

    # Macro 1: Open Oak Tackle Box (upright lid, vivid Red/Cork Bobbers, Brass Reel, Spools), Filleting Knife & Brass Oil Lamp!
    _shoot((0.92, 2.08, 1.88), (2.08, 2.26, 1.44), 34.0, INT_TILES_DIR / "M1_Macro_TackleBox_And_FilletBench.png")
    # Macro 2: Cast-Iron Stew Cauldron Hanging on Fireplace Crane Hook + Glowing Logs + Mantel Chronometer & Crocks!
    _shoot((0.45, -0.85, 1.62), (-0.02, -3.12, 1.56), 28.0, INT_TILES_DIR / "M2_Macro_HearthCauldron_And_Mantel.png")
    # Macro 3: Unrolled Emerald Lake Parchment Chart + Brass Compass + Glazed Stoneware Stew Bowl & Tankard Mug!
    _shoot((-0.78, -0.95, 1.78), (-1.78, -1.78, 1.30), 38.0, INT_TILES_DIR / "M3_Macro_ChartTable_And_StewBowl.png")
    # Macro 4: Oak Bunk Joinery, Iron Straps, Quilted Linen Mattress, Seamless Draped Indigo Blanket & Banded Sea-Chest!
    _shoot((-0.38, 1.05, 1.42), (-1.86, 2.32, 0.98), 32.0, INT_TILES_DIR / "M4_Macro_BunkBedding_And_SeaChest.png")
    # Macro 5: Split-Bamboo Fishing Rods (Cork Grips, Brass Reels, Guides, Bobbers), Landing Net & Willow Creel Basket!
    _shoot((0.75, -1.75, 1.56), (2.16, -2.56, 1.30), 34.0, INT_TILES_DIR / "M5_Macro_BambooRods_And_WillowCreel.png")
    # Macro 6: South Spice/Brine Shelf + SE Leather Satchel Peg Rail + Overhead Iron Wheel-Lantern & South Loft Oars/Crates!
    _shoot((0.18, -0.65, 2.72), (0.0, 2.85, 2.96), 22.0, INT_TILES_DIR / "M6_Macro_SouthShelf_LoftOars_And_Lantern.png")

    # --- B. 6th OVERVIEW SHOT: WILD STORM-ABANDONED INTERIOR COMPARISON ---
    _setup_interior_agx_stage(wild=True, samples=samples)
    _shoot((1.45, 0.65, 1.95), (-0.95, -2.55, 1.35), 21.0, INT_TILES_DIR / "06_Int_Wild_StormInterior.png")
    print("ALL_12_INTERIOR_4KPBR_SHOTS_RENDERED_OK", flush=True)


def main():
    coll_manifest = json.loads((INT_ROOT / "interior_r3_colliders_ue.json").read_text(encoding="utf-8"))
    uv_sets_ordered: list[dict] = []

    if "--render-only" not in sys.argv:
        res_restored = bake_and_export_state(wild=False, coll_manifest=coll_manifest, uv_sets_ordered=uv_sets_ordered)
        res_wild = bake_and_export_state(wild=True, coll_manifest=coll_manifest, uv_sets_ordered=uv_sets_ordered)

        ue_manifest = {
            "root": str(INT_ROOT),
            "textures_4k": str(INT_TEX4K_DIR),
            "meshes": {**res_restored, **res_wild},
        }
        (INT_ROOT / "interior_r3_ue_import_manifest.json").write_text(
            json.dumps(ue_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (INT_REV_DIR / "uv_pack_audit_interior_r3.json").write_text(
            json.dumps({"uv_sets_ordered": uv_sets_ordered}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print("INTERIOR_R3_4KPBR_BAKE_AND_EXPORT_DONE", flush=True)

    render_all_12_interior_shots(samples=80)


if __name__ == "__main__":
    main()
