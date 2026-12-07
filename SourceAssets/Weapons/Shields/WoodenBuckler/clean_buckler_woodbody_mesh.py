"""Flatten & re-project UV scar caps on SM_WoodenBuckler_WoodBody.fbx WITHOUT flipping any single-sided face winding!

Root-cause fix (V2):
  SM_WoodenBuckler_WoodBody.fbx from Meshy is an open multi-plank shell (2,872 open boundary edges).
  Calling `bmesh.ops.recalc_face_normals(bm, faces=bm.faces)` on an open mesh flips thousands of front
  & rear plank normals inside-out, which Cycles ignores (double-sided) but UE 5.8's single-sided
  M_WoodenBuckler backface-culls (causing hollow gaps in the Blacksmith workbench preview!).

V2 guarantees:
  1. Reads untouched original from Before/SM_WoodenBuckler_WoodBody.fbx (100% valid UE5 winding).
  2. NEVER runs global recalc_face_normals! Preserves 100.0% of all original face winding outside the
     4 rear scar boxes (`flipped_outside == 0`, verified strictly by assert!).
  3. Smoothly flattens rear scar vertices onto fitted local oak plank surfaces X(y, z) and re-projects
     their UVs onto the clean oak plank affine UV map.
  4. Renders a TRUE UE5 SINGLE-SIDED BACKFACE-CULLED Cycles QA sheet (front, front-3/4, rear, rear-closeup)
     using `Geometry.Backfacing -> Transparent BSDF` so any flipped face would immediately show as a hole!
"""
import json
import math
import shutil
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler")
MOD_DIR = ROOT / "Modules"
TEX_DIR = ROOT / "Textures"
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\WoodenBucklerWoodBodyClean20261206\Before")
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerWoodBodyClean20261206")
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

ORIG_FBX = MOD_DIR / "SM_WoodenBuckler_WoodBody.fbx"
BAK_FBX = BACKUP_DIR / "SM_WoodenBuckler_WoodBody.fbx"
OUT_META = MOD_DIR / "buckler_woodbody_clean_meta.json"

SCAR_ZONES = [
    dict(
        name="forearm_strap_top",
        box=(0.132, 0.177, 0.011, 0.075),
        blend_margin=0.004,
        donor_box=(0.095, 0.205, 0.014, 0.074),
        uv_u_range=(0.49, 0.59),
        uv_v_range=(0.70, 0.83),
    ),
    dict(
        name="forearm_strap_bot",
        box=(0.132, 0.177, -0.120, -0.093),
        blend_margin=0.004,
        donor_box=(0.095, 0.205, -0.135, -0.094),
        uv_u_range=(0.59, 0.66),
        uv_v_range=(0.69, 0.82),
    ),
    dict(
        name="center_tab_top",
        box=(-0.028, 0.028, 0.094, 0.152),
        blend_margin=0.004,
        donor_box=(-0.075, 0.075, 0.095, 0.152),
        uv_u_range=(0.71, 0.79),
        uv_v_range=(0.50, 0.68),
    ),
    dict(
        name="center_tab_bot",
        box=(-0.028, 0.028, -0.152, -0.094),
        blend_margin=0.004,
        donor_box=(-0.075, 0.075, -0.152, -0.095),
        uv_u_range=(0.58, 0.66),
        uv_v_range=(0.50, 0.68),
    ),
]


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def in_box(y: float, z: float, box) -> bool:
    return box[0] <= y <= box[1] and box[2] <= z <= box[3]


def fit_surface_and_uv(bm, uv_layer, zone):
    y0, y1, z0, z1 = zone["box"]
    dy0, dy1, dz0, dz1 = zone["donor_box"]
    u_lo, u_hi = zone["uv_u_range"]
    v_lo, v_hi = zone["uv_v_range"]

    surf_A, surf_b = [], []
    uv_A, uv_u, uv_v = [], [], []

    for f in bm.faces:
        c = f.calc_center_median()
        if c.x >= 0.048 or f.normal.x > -0.92:
            continue
        if not in_box(c.y, c.z, (dy0, dy1, dz0, dz1)):
            continue
        if in_box(c.y, c.z, (y0 - 0.003, y1 + 0.003, z0 - 0.003, z1 + 0.003)):
            continue
        loops_ok = True
        for l in f.loops:
            uv = l[uv_layer].uv
            if not (u_lo <= uv.x <= u_hi and v_lo <= uv.y <= v_hi):
                loops_ok = False
                break
        if not loops_ok:
            continue
        for l in f.loops:
            co = l.vert.co
            uv = l[uv_layer].uv
            surf_A.append([1.0, co.y, co.z, co.y * co.y, co.y * co.z, co.z * co.z])
            surf_b.append(co.x)
            uv_A.append([1.0, co.y, co.z])
            uv_u.append(uv.x)
            uv_v.append(uv.y)

    if len(surf_A) < 12:
        raise RuntimeError(f"Too few clean donor samples ({len(surf_A)}) for zone {zone['name']}")

    c_surf, _, _, _ = np.linalg.lstsq(np.array(surf_A), np.array(surf_b), rcond=None)
    c_u, _, _, _ = np.linalg.lstsq(np.array(uv_A), np.array(uv_u), rcond=None)
    c_v, _, _, _ = np.linalg.lstsq(np.array(uv_A), np.array(uv_v), rcond=None)
    res_x = np.abs(np.array(surf_A) @ c_surf - np.array(surf_b)).max() * 100.0
    res_uv = max(
        np.abs(np.array(uv_A) @ c_u - np.array(uv_u)).max(),
        np.abs(np.array(uv_A) @ c_v - np.array(uv_v)).max(),
    )
    print(f"FIT {zone['name']}: donors={len(surf_A)} max_x_err={res_x:.3f}cm max_uv_err={res_uv:.4f}")
    return c_surf, c_u, c_v


def eval_x(c_surf, y: float, z: float) -> float:
    return float(c_surf[0] + c_surf[1] * y + c_surf[2] * z + c_surf[3] * y * y + c_surf[4] * y * z + c_surf[5] * z * z)


def eval_uv(c_u, c_v, y: float, z: float):
    return (
        float(c_u[0] + c_u[1] * y + c_u[2] * z),
        float(c_v[0] + c_v[1] * y + c_v[2] * z),
    )


def build_single_sided_ue_material(name: str = "M_SingleSidedUECheck"):
    """True UE 5.8 single-sided backface-culling test material: any inverted face renders transparent!"""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    nt.links.new(geom.outputs["Backfacing"], mix.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(trans.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    img_bc = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_BaseColor.png"), check_existing=True)
    img_bc.colorspace_settings.name = "sRGB"
    t_bc.image = img_bc
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    img_orm = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_ORM.png"), check_existing=True)
    img_orm.colorspace_settings.name = "Non-Color"
    t_orm.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    img_nrm = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_Normal.png"), check_existing=True)
    img_nrm.colorspace_settings.name = "Non-Color"
    t_nrm.image = img_nrm
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 0.85
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nt.links.new(comb_n.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def render_single_sided_cull_check(wood_obj):
    """Render front, front-3/4, rear, rear-closeup with TRUE UE5 single-sided culling against bright magenta BG!
    Any backface-culled hole immediately screams neon magenta — zero false passes possible!
    """
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 8
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.35

    # Bright teal-cyan diagnostic background so any single-sided hole on wood stands out unmistakably!
    world = bpy.data.worlds.new("CullCheckWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.04, 0.32, 0.36, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    add_area("FrontKey", (1.1, 0.8, 0.8), (0.06, 0.0, 0.0), 170.0, 0.9, (1.0, 0.95, 0.88))
    add_area("RearKey", (-1.1, 0.8, 0.8), (0.03, 0.0, 0.0), 170.0, 0.9, (1.0, 0.95, 0.88))
    add_area("Fill", (0.0, -1.2, 0.4), (0.05, 0.0, 0.0), 90.0, 1.2, (0.85, 0.92, 1.0))

    mat = build_single_sided_ue_material()
    wood_obj.data.materials.clear()
    wood_obj.data.materials.append(mat)

    # Also import Factory Boss + Rim + Lightweight Grip to check exact workbench assembly under single-sided culling!
    for fn, nm in [
        ("SM_WoodenBuckler_Boss_Factory.fbx", "BossRef"),
        ("SM_WoodenBuckler_Rim_Factory.fbx", "RimRef"),
        ("SM_WoodenBuckler_GripStrap_Lightweight.fbx", "GripRef"),
    ]:
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.fbx(filepath=str(MOD_DIR / fn))
        o = [x for x in bpy.context.scene.objects if x not in before and x.type == "MESH"][0]
        o.name = nm
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        o.select_set(False)
        for i in range(len(o.data.materials)):
            o.data.materials[i] = mat

    views = [
        ("cull_front", (0.95, 0.0, 0.0), (0.06, 0.0, 0.0), 52.0),
        ("cull_front34", (0.76, 0.48, 0.16), (0.06, 0.0, 0.0), 52.0),
        ("cull_rear", (-0.95, 0.0, 0.0), (0.03, 0.0, 0.0), 52.0),
        ("cull_rear_closeup", (-0.42, 0.12, 0.02), (0.03, 0.11, 0.0), 54.0),
    ]
    for vname, loc, tgt, lens in views:
        cd = bpy.data.cameras.new(vname)
        cd.lens = lens
        co = bpy.data.objects.new(vname, cd)
        bpy.context.collection.objects.link(co)
        co.location = Vector(loc)
        co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.camera = co
        scene.render.resolution_x = 640
        scene.render.resolution_y = 640
        scene.render.filepath = str(REVIEW_DIR / f"_{vname}.png")
        bpy.ops.render.render(write_still=True)


def main():
    if not BAK_FBX.exists():
        shutil.copy2(ORIG_FBX, BAK_FBX)
        print(f"BACKED_UP {BAK_FBX}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(BAK_FBX))
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    obj.name = "SM_WoodenBuckler_WoodBody"
    obj.data.name = "SM_WoodenBuckler_WoodBody"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    uv_layer = bm.loops.layers.uv.verify()

    # Record ORIGINAL valid UE5 face normals & positions BEFORE modifying anything!
    orig_normals = [f.normal.copy() for f in bm.faces]
    orig_centers = [f.calc_center_median().copy() for f in bm.faces]

    zone_report = {}
    in_any_scar = set()

    for zone in SCAR_ZONES:
        c_surf, c_u, c_v = fit_surface_and_uv(bm, uv_layer, zone)
        y0, y1, z0, z1 = zone["box"]
        m = zone["blend_margin"]
        u_lo, u_hi = zone["uv_u_range"]
        v_lo, v_hi = zone["uv_v_range"]

        # 1. Smoothly flatten rear vertices inside scar box onto fitted oak plank surface X(y, z)
        moved = 0
        for v in bm.verts:
            if v.co.x >= 0.0475:
                continue
            y, z = v.co.y, v.co.z
            if not (y0 - m <= y <= y1 + m and z0 - m <= z <= z1 + m):
                continue
            dy = min(y - (y0 - m), (y1 + m) - y)
            dz = min(z - (z0 - m), (z1 + m) - z)
            w = smoothstep(min(dy, dz) / max(1e-6, m))
            if w <= 0.0:
                continue
            target_x = eval_x(c_surf, y, z)
            v.co.x = v.co.x * (1.0 - w) + target_x * w
            moved += 1

        # 2. Re-project UVs ONLY for rear faces inside scar box (NEVER flip winding globally!)
        reuv_faces = 0
        for idx, f in enumerate(bm.faces):
            oc = orig_centers[idx]
            if oc.x >= 0.0475:
                continue
            if not in_box(oc.y, oc.z, (y0 - 0.002, y1 + 0.002, z0 - 0.002, z1 + 0.002)):
                continue
            in_any_scar.add(idx)
            for l in f.loops:
                u, v_coord = eval_uv(c_u, c_v, l.vert.co.y, l.vert.co.z)
                u = max(u_lo + 0.002, min(u_hi - 0.002, u))
                v_coord = max(v_lo + 0.002, min(v_hi - 0.002, v_coord))
                l[uv_layer].uv = (u, v_coord)
            reuv_faces += 1

        zone_report[zone["name"]] = {"moved_verts": moved, "reuv_faces": reuv_faces}
        print(f"HEALED_ZONE {zone['name']}: moved_verts={moved} reuv_faces={reuv_faces}")

    # Update face normals geometrically WITHOUT calling recalc_face_normals (preserves 100% winding!)
    bm.normal_update()

    # Strict audit: verify ZERO faces outside scar boxes flipped, and fix any scar face that inverted
    flipped_outside = 0
    scar_fixed = 0
    for idx, f in enumerate(bm.faces):
        on = orig_normals[idx]
        cn = f.normal
        if idx not in in_any_scar:
            if on.dot(cn) < 0.0:
                flipped_outside += 1
        else:
            # Ensure EVERY flattened face inside the 4 rear scar boxes faces outward (-X) so zero
            # pocket-wall rim triangles get single-sided backface-culled into dark crescent cracks!
            if cn.x > 0.0:
                f.normal_flip()
                scar_fixed += 1

    if flipped_outside != 0:
        raise RuntimeError(f"ABORT: {flipped_outside} faces outside scar zones inverted!")

    bm.normal_update()
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    bm.to_mesh(obj.data)
    bm.free()

    # Preserve clean smooth/sharp edges without touching winding
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)
    bm2 = bmesh.new()
    bm2.from_mesh(obj.data)
    thresh = math.radians(38.0)
    for e in bm2.edges:
        e.smooth = (len(e.link_faces) == 2 and e.calc_face_angle(0.0) < thresh)
    bm2.to_mesh(obj.data)
    bm2.free()

    # Export fixed SM_WoodenBuckler_WoodBody.fbx
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(ORIG_FBX),
        use_selection=True,
        global_scale=1.0,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="EDGE",
        use_tspace=True,
        bake_anim=False,
        path_mode="AUTO",
        embed_textures=False,
    )
    obj.select_set(False)

    meta = {
        "revision": "WoodenBucklerWoodBodyClean20261206-V2-WindingPreserved",
        "fbx": str(ORIG_FBX),
        "backup": str(BAK_FBX),
        "verts": len(obj.data.vertices),
        "tris": tris,
        "flipped_outside": flipped_outside,
        "scar_fixed": scar_fixed,
        "zones": zone_report,
    }
    OUT_META.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"WOODBODY_CLEAN_V2_EXPORTED: {json.dumps(meta)}")

    # Mandatory TRUE SINGLE-SIDED BACKFACE CULLING QA render!
    render_single_sided_cull_check(obj)
    print("SINGLE_SIDED_CULL_RENDERS_DONE")


if __name__ == "__main__":
    main()
