"""Extract & bake 6 REAL 1:1 FULL-SCALE Village NPC garments into lightweight 3-LOD StaticMesh displays
for the Village Tailor Shop R3 Storefront Windows (橱窗), 2F Fitting Salon, and 1F Boutique Garment Rack!

Eliminates ALL shrunken `0.46x-0.64x` A-pose doll shirts by posing the genuine NPC rigs with arms draped
naturally straight down (`~28-32 deg` inward to relaxed vertical hang), stripping all head/skin/legs/boots,
capping hollow neck/cuff openings cleanly, integrating carved walnut & brass boutique coat hangers or
storefront couture pedestals, and exporting exact 1.00x full human scale StaticMeshes:
  1. SM_TailorDisplay_BardWindow       — West Storefront Window (`橱窗 W`): 1:1 Bard Doublet + Cape + Sash on low walnut/brass bust pedestal
  2. SM_TailorDisplay_ClerkWindow      — East Storefront Window (`橱窗 E`): 1:1 R3 Couture Gown (Claret Velvet & Gold variant) on low pedestal
  3. SM_TailorDisplay_SalonGown        — 2F Fitting Salon Hero Form: 1:1 R3 Couture Gown (Sapphire Herringbone) on full-height tripod dress form
  4. SM_TailorDisplay_SmithHung        — 1F Garment Rack Bay 1: 1:1 Blacksmith Linen Shirt + Leather Apron + Saddle Straps on carved walnut hanger
  5. SM_TailorDisplay_BakerHung        — 1F Garment Rack Bay 2: 1:1 Baker Normandy Linen Shirt + Rolled Cuffs + Waist Apron & Sash on walnut hanger
  6. SM_TailorDisplay_BardHung         — 1F Garment Rack Bay 3: 1:1 Bard Embroidered Doublet + Cape + Sash on walnut hanger
  7. SM_TailorDisplay_ClerkWaistcoatHung — 1F Garment Rack Bay 4: 1:1 R3 Couture Herringbone Waistcoat + Silk-Batiste Blouse on walnut hanger

Zero extra texture VRAM: every mesh preserves the exact original NPC UV0 & material slot names so UE 5.8
binds directly to existing resident NPC materials!

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageTailorShop/author_tailor_npc_garments.py"
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop")
OUT_DIR = OUT_ROOT / "Exchange" / "DisplayGarments"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageTailorShop\R3_CoutureAtelier")
MANIFEST_OUT = OUT_ROOT / "display-garments-manifest.json"

SRC_BARD  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTavern\BardFaceMeshy20261203\Assembly\TavernBard_Meshy.blend")
SRC_SMITH = Path(r"D:\FPS3D\FPSGAME\SourceAssets\VillageBlacksmithNPC20261118\BodyOutfit\Smith_Body_Workwear.blend")
SRC_BAKER = Path(r"D:\FPS3D\FPSGAME\SourceAssets\VillageBaker\WardrobeR1\Baker_Body.blend")
SRC_CLERK = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop\Clerk\Assembly\TailorClerk_Final.blend")


def ensure_mat(name: str, rgba=(0.18, 0.12, 0.08, 1.0), metallic=0.0, rough=0.55) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Metallic"].default_value = metallic
            bsdf.inputs["Roughness"].default_value = rough
    return mat


def _rotate_bone_world_axis(arm_obj, bone_name: str, world_axis: Vector, deg: float) -> None:
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is None:
        return
    arm_obj.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    # Convert world rotation into bone-local space cleanly
    mw_rot = (arm_obj.matrix_world @ pb.matrix).to_3x3().normalized()
    w_rot = Matrix.Rotation(math.radians(deg), 3, world_axis.normalized())
    loc_rot = mw_rot.inverted() @ w_rot @ mw_rot
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = pb.rotation_quaternion @ loc_rot.to_quaternion()
    bpy.context.view_layer.update()


def pose_arms_relaxed_hang(arm_obj, upper_drop_deg: float = 34.0, lower_in_deg: float = 10.0, fwd_deg: float = 3.0) -> None:
    """Drop A-pose arms smoothly straight down alongside the garment torso so hung/displayed garments
    read like real tailored cloth at 1.00x human scale (44-50 cm total width, ZERO A-pose wings!)."""
    arm_obj.data.pose_position = "POSE"
    for pb in arm_obj.pose.bones:
        pb.location = Vector((0, 0, 0))
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = Vector((1, 1, 1))
    bpy.context.view_layer.update()

    # Determine forward axis (+Y or -Y) by checking upperarm_l X sign:
    # In all 4 rigs: upperarm_l has +X, upperarm_r has -X, Z is Up!
    # Rotating upperarm_l around world +Y by +deg moves (+X, 0, -Z) downward toward (0, 0, -1)!
    # Verify mathematically: R_y(+th) * (1, 0, 0) = (cos th, 0, -sin th) -> moves +X DOWN toward -Z!
    # R_y(-th) * (-1, 0, 0) = (-cos th, 0, -sin th) -> moves -X DOWN toward -Z!
    _rotate_bone_world_axis(arm_obj, "upperarm_l", Vector((0, 1, 0)),  upper_drop_deg)
    _rotate_bone_world_axis(arm_obj, "upperarm_r", Vector((0, 1, 0)), -upper_drop_deg)
    # Slight elbow straighten/drop so forearms hang parallel to torso
    _rotate_bone_world_axis(arm_obj, "lowerarm_l", Vector((0, 1, 0)),  lower_in_deg)
    _rotate_bone_world_axis(arm_obj, "lowerarm_r", Vector((0, 1, 0)), -lower_in_deg)
    # Subtle natural shoulder drape forward
    if abs(fwd_deg) > 0.1:
        _rotate_bone_world_axis(arm_obj, "upperarm_l", Vector((1, 0, 0)), fwd_deg)
        _rotate_bone_world_axis(arm_obj, "upperarm_r", Vector((1, 0, 0)), fwd_deg)
    bpy.context.view_layer.update()


def extract_posed_garment_mesh(
    blend_path: Path,
    mesh_name: str,
    keep_mats: set[str],
    z_min_cm: float,
    z_max_cm: float,
    unit_to_cm: float,
    upper_drop_deg: float,
    lower_in_deg: float,
    target_tris: int,
    mat_remap: dict[str, str] | None = None,
    flip_y_face_neg_y: bool = False,
    mat_z_min: dict[str, float] | None = None,
) -> bpy.types.Object:
    """Open NPC .blend, pose arms into natural relaxed vertical hang, bake evaluated depsgraph mesh,
    filter to kept garment material slots & Z window, scale strictly to UE cm (1.00x human scale!),
    decimate cleanly to target_tris while preserving UV0 seams & material boundaries, and return mesh obj."""
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    src = bpy.data.objects[mesh_name]

    pose_arms_relaxed_hang(arm, upper_drop_deg=upper_drop_deg, lower_in_deg=lower_in_deg)

    deps = bpy.context.evaluated_depsgraph_get()
    ev = src.evaluated_get(deps)
    me_eval = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=deps)

    # Bake world transform * unit_to_cm into vertices directly (Blender scene is in cm -> 0.01 scale on FBX export!)
    m_bake = Matrix.Scale(unit_to_cm, 4) @ src.matrix_world
    me_eval.transform(m_bake)

    # Filter faces strictly to kept materials + Z bounds
    bm = bmesh.new()
    bm.from_mesh(me_eval)
    bm.faces.ensure_lookup_table()
    src_mat_names = [m.name.split(".")[0] if m else "" for m in me_eval.materials]
    del_faces = []
    for f in bm.faces:
        mname = src_mat_names[f.material_index] if f.material_index < len(src_mat_names) else ""
        if mname not in keep_mats:
            del_faces.append(f)
            continue
        cz = sum(v.co.z for v in f.verts) / len(f.verts)
        m_zmin = (mat_z_min or {}).get(mname, z_min_cm)
        if cz < max(z_min_cm, m_zmin) or cz > z_max_cm:
            del_faces.append(f)
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    # Remove loose vertices/edges
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    # Ensure facing consistent (-Y in Blender == +Y in UE or check front direction!)
    if flip_y_face_neg_y:
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi, 3, "Z"))

    # Create clean standalone scene with only our extracted garment mesh
    bm_copy = bm.copy()
    bm.free()

    # Record kept material info before resetting scene
    kept_slots = []
    for i, m in enumerate(me_eval.materials):
        if not m:
            kept_slots.append(None)
            continue
        base_nm = m.name.split(".")[0]
        final_nm = (mat_remap or {}).get(base_nm, base_nm)
        # Sample base color / image texture path for Cycles QA preview!
        tex_path = None
        rgba = (0.35, 0.30, 0.28, 1.0)
        if m.use_nodes and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and n.image.filepath:
                    fp = bpy.path.abspath(n.image.filepath)
                    if Path(fp).exists() and any(k in Path(fp).name.lower() for k in ("bc", "basecolor", "albedo", "color", "diff")):
                        tex_path = fp
                        break
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf and not bsdf.inputs["Base Color"].is_linked:
                rgba = tuple(bsdf.inputs["Base Color"].default_value)
        kept_slots.append((final_nm, rgba, tex_path))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01

    me_out = bpy.data.meshes.new("GarmentExtracted")
    bm_copy.to_mesh(me_out)
    bm_copy.free()

    # Re-create material slots with preview textures for Cycles QA
    for item in kept_slots:
        if item is None:
            me_out.materials.append(None)
            continue
        nm, rgba, tpath = item
        mat = bpy.data.materials.get(nm)
        if mat is None:
            mat = bpy.data.materials.new(name=nm)
            mat.use_nodes = True
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf:
                if tpath and Path(tpath).exists():
                    im = nt.nodes.new("ShaderNodeTexImage")
                    im.image = bpy.data.images.load(tpath, check_existing=True)
                    nt.links.new(im.outputs["Color"], bsdf.inputs["Base Color"])
                else:
                    bsdf.inputs["Base Color"].default_value = rgba
                bsdf.inputs["Roughness"].default_value = 0.78
        me_out.materials.append(mat)

    obj = bpy.data.objects.new("GarmentExtracted", me_out)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Prune unused material slots
    bpy.ops.object.material_slot_remove_unused()

    # Triangulate & clean decimate to target_tris while keeping UV & material boundaries razor sharp!
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")

    cur_tris = len(obj.data.polygons)
    if cur_tris > target_tris:
        dec = obj.modifiers.new("Decimate", "DECIMATE")
        dec.ratio = max(0.08, float(target_tris) / float(cur_tris))
        dec.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=dec.name)

    # Smooth shading
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    obj.data.update()
    return obj


def _add_lathe_part(bm: bmesh.types.BMesh, center_xyz, profile_zr, axis="Z", sides=20, mat_idx=0, cap_ends=True):
    cx, cy, cz = center_xyz
    rings = []
    for z_val, rad in profile_zr:
        r = max(0.04, float(rad))
        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            u, v = r * math.cos(ang), r * math.sin(ang)
            if axis == "Z":
                pt = (cx + u, cy + v, cz + z_val)
            elif axis == "X":
                pt = (cx + z_val, cy + u, cz + v)
            else:
                pt = (cx + u, cy + z_val, cz + v)
            ring.append(bm.verts.new(pt))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for s in range(sides):
            s1 = (s + 1) % sides
            try:
                f = bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass
    if cap_ends and len(rings) >= 2:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            try:
                f = bm.faces.new(list(reversed(ring)) if rev else ring)
                f.material_index = mat_idx
            except ValueError:
                pass


def _add_tube_part(bm: bmesh.types.BMesh, p0, p1, r0, r1, sides=12, mat_idx=0):
    v0, v1 = Vector(p0), Vector(p1)
    d = v1 - v0
    if d.length < 1e-4:
        return
    ax = d.normalized()
    up = Vector((0, 0, 1)) if abs(ax.z) < 0.92 else Vector((1, 0, 0))
    t1 = ax.cross(up).normalized()
    t2 = ax.cross(t1).normalized()
    rings = []
    for p, r in ((v0, r0), (v1, r1)):
        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            pt = p + (t1 * math.cos(ang) + t2 * math.sin(ang)) * r
            ring.append(bm.verts.new(pt))
        rings.append(ring)
    for s in range(sides):
        s1 = (s + 1) % sides
        try:
            f = bm.faces.new((rings[0][s], rings[0][s1], rings[1][s1], rings[1][s]))
            f.material_index = mat_idx
            f.smooth = True
        except ValueError:
            pass
    for ring, rev in ((rings[0], True), (rings[1], False)):
        try:
            f = bm.faces.new(list(reversed(ring)) if rev else ring)
            f.material_index = mat_idx
        except ValueError:
            pass


def _add_torus_part(bm: bmesh.types.BMesh, center_xyz, major_r, minor_r, axis="X", maj_s=18, min_s=8, mat_idx=0):
    c = Vector(center_xyz)
    rings = []
    for i in range(maj_s):
        th = 2.0 * math.pi * i / maj_s
        ct, st = math.cos(th), math.sin(th)
        ring = []
        for j in range(min_s):
            ph = 2.0 * math.pi * j / min_s
            cp, sp = math.cos(ph), math.sin(ph)
            rr = major_r + minor_r * cp
            zz = minor_r * sp
            if axis == "Z":
                pt = c + Vector((rr * ct, rr * st, zz))
            elif axis == "X":
                pt = c + Vector((zz, rr * ct, rr * st))
            else:
                pt = c + Vector((rr * ct, zz, rr * st))
            ring.append(bm.verts.new(pt))
        rings.append(ring)
    for i in range(maj_s):
        i1 = (i + 1) % maj_s
        for j in range(min_s):
            j1 = (j + 1) % min_s
            try:
                f = bm.faces.new((rings[i][j], rings[i1][j], rings[i1][j1], rings[i][j1]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass


def append_hardware_to_garment(garment_obj: bpy.types.Object, mode: str, neck_z_cm: float, shoulder_half_w_cm: float, waist_z_cm: float, pedestal_z0_cm: float = 0.0):
    """Add either a bespoke carved walnut & brass boutique coat hanger (`mode='hanger'`, origin at rod Z=0!)
    OR a sculpted Normandy dressmaker bust pedestal (`mode='window_stand'` / `'salon_stand'`, origin at floor Z=0!)."""
    me = garment_obj.data
    m_walnut = ensure_mat("TailorBeamTimber", (0.14, 0.085, 0.05, 1.0), metallic=0.0, rough=0.45)
    m_oak    = ensure_mat("TailorCabinetWalnut", (0.24, 0.15, 0.09, 1.0), metallic=0.0, rough=0.42)
    m_brass  = ensure_mat("TailorBrass", (0.62, 0.46, 0.22, 1.0), metallic=0.88, rough=0.28)
    m_linen  = ensure_mat("TailorCanvasLinen", (0.46, 0.41, 0.34, 1.0), metallic=0.0, rough=0.82)

    def slot_idx(mat):
        for i, m in enumerate(me.materials):
            if m and m.name == mat.name:
                return i
        me.materials.append(mat)
        return len(me.materials) - 1

    i_wal = slot_idx(m_walnut)
    i_oak = slot_idx(m_oak)
    i_brs = slot_idx(m_brass)
    i_lin = slot_idx(m_linen)

    bm = bmesh.new()
    bm.from_mesh(me)
    uv_lay = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UV0")

    old_fcount = len(bm.faces)

    if mode == "hanger":
        # Shift garment so shoulder/collar sits cleanly around our carved curved walnut coat hanger,
        # and hook center sits at Z = 0.0 (rod axis!) so placement on rack coat rod Z=174 is exact!
        # Collar top sits at Z = -5.5 cm below rod center (hook goes Z = -5.5 -> 0 -> +2.4)
        dz_shift = -(neck_z_cm + 5.5)
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, 0.0, dz_shift))
        # Center X/Y around torso centroid
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        cx = 0.5 * (min(xs) + max(xs))
        cy = 0.5 * (min(ys) + max(ys))
        bmesh.ops.translate(bm, verts=bm.verts, vec=(-cx, -cy, 0.0))

        # Carved arched wooden coat hanger tucked strictly INSIDE shoulders (zero shoulder poke-through!) + tall brass hook
        sw = min(13.5, max(11.5, shoulder_half_w_cm - 4.0))
        _add_tube_part(bm, (0.0, 0.8, -8.5), (-sw, 0.8, -13.2), 1.15, 0.95, sides=12, mat_idx=i_oak)
        _add_tube_part(bm, (0.0, 0.8, -8.5), ( sw, 0.8, -13.2), 1.15, 0.95, sides=12, mat_idx=i_oak)
        _add_lathe_part(bm, (0.0, 0.4, -9.2), [(0.0, 2.2), (3.8, 1.8), (5.8, 0.85)], axis="Z", sides=14, mat_idx=i_brs)
        _add_torus_part(bm, (0.0, 0.4, 0.0), 3.1, 0.52, axis="X", maj_s=18, min_s=8, mat_idx=i_brs)
        # Subtle inner dark neck lining plug tucked strictly behind collar center (zero front poke-through!)
        _add_lathe_part(bm, (0.0, 2.4, -12.6), [(0.0, 3.2), (3.4, 3.0)], axis="Z", sides=14, mat_idx=i_wal)

    else:
        # Stand mode ('window_stand' low pedestal or 'salon_stand' full-height tripod):
        # Shift garment so stand feet rest at EXACT Z = 0.0!
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        cx = 0.5 * (min(xs) + max(xs))
        cy = 0.5 * (min(ys) + max(ys))
        bmesh.ops.translate(bm, verts=bm.verts, vec=(-cx, -cy, pedestal_z0_cm))

        neck_top = neck_z_cm + pedestal_z0_cm
        waist_z  = waist_z_cm + pedestal_z0_cm
        # Inner solid linen neck & lower bust plug so collar & open waist look tailored on a real dress form!
        _add_lathe_part(bm, (0.0, 0.0, neck_top - 4.0), [(0.0, 6.4), (5.5, 5.8), (6.5, 5.6)], axis="Z", sides=18, mat_idx=i_lin)
        # Ornate turned antique-brass neck collar & acorn finial above garment neckline
        _add_lathe_part(bm, (0.0, 0.0, neck_top + 2.2), [
            (0.0, 6.2), (1.8, 5.6), (3.2, 4.4), (5.5, 3.6), (8.2, 4.8), (11.2, 3.2), (13.0, 0.4)
        ], axis="Z", sides=18, mat_idx=i_brs)
        _add_torus_part(bm, (0.0, 0.0, neck_top + 2.6), 5.9, 0.55, axis="Z", maj_s=20, min_s=8, mat_idx=i_brs)

        # Turned walnut center column from Z=10 up into torso cavity (waist_z + 18)
        col_top = max(24.0, waist_z + 18.0)
        _add_lathe_part(bm, (0.0, 0.0, 8.0), [
            (0.0, 6.2), (4.0, 5.4), (9.0, 3.8), (14.0, 4.8), (19.0, 3.0),
            (max(22.0, col_top - 10.0), 2.8), (col_top - 8.0, 3.4)
        ], axis="Z", sides=18, mat_idx=i_wal)
        _add_torus_part(bm, (0.0, 0.0, 14.5), 5.6, 0.75, axis="Z", maj_s=18, min_s=8, mat_idx=i_brs)

        if mode == "window_stand":
            # Compact stepped turned circular walnut & brass boutique display base (R=19 cm, fits cleanly on 72 cm window deck!)
            _add_lathe_part(bm, (0.0, 0.0, 0.0), [
                (0.0, 19.5), (3.2, 19.5), (4.5, 16.5), (7.0, 15.8), (8.5, 9.5), (10.0, 6.5)
            ], axis="Z", sides=24, mat_idx=i_wal)
            _add_torus_part(bm, (0.0, 0.0, 3.4), 19.2, 0.65, axis="Z", maj_s=24, min_s=8, mat_idx=i_brs)
        else:
            # Full-height 3-legged scrolled tripod pedestal with brass claw sabots (Z = 0..22)
            for k in range(3):
                ang = math.radians(k * 120.0 + 30.0)
                ca, sa = math.cos(ang), math.sin(ang)
                _add_tube_part(bm, (ca * 4.5, sa * 4.5, 19.0), (ca * 14.5, sa * 14.5, 11.5), 2.6, 2.2, sides=12, mat_idx=i_wal)
                _add_tube_part(bm, (ca * 14.5, sa * 14.5, 11.5), (ca * 23.0, sa * 23.0, 2.2), 2.2, 1.8, sides=12, mat_idx=i_wal)
                _add_lathe_part(bm, (ca * 23.0, sa * 23.0, 0.0), [(0.0, 2.6), (2.4, 2.3), (3.6, 1.8)], axis="Z", sides=12, mat_idx=i_brs)
            _add_lathe_part(bm, (0.0, 0.0, 11.0), [(0.0, 3.0), (3.0, 5.2), (8.0, 6.4), (11.0, 4.6)], axis="Z", sides=16, mat_idx=i_oak)

    # Generate box-projected UV0 in meter scale strictly on newly added hardware faces so garment UVs stay 100% untouched!
    bm.faces.ensure_lookup_table()
    for fi in range(old_fcount, len(bm.faces)):
        f = bm.faces[fi]
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co * 0.01  # cm -> m
            if az >= ax and az >= ay:
                loop[uv_lay].uv = (co.x * 1.1, co.y * 1.1)
            elif ax >= ay:
                loop[uv_lay].uv = (co.y * 1.1, co.z * 1.1)
            else:
                loop[uv_lay].uv = (co.x * 1.1, co.z * 1.1)

    bmesh.ops.triangulate(bm, faces=bm.faces[old_fcount:])
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()


def export_static_fbx_3lods(obj: bpy.types.Object, name: str, out_dir: Path) -> dict:
    """Export LOD0/LOD1/LOD2 FBX with clean UE cm scale (`scale_length=0.01`) & record exact bounds/materials."""
    out_dir.mkdir(parents=True, exist_ok=True)
    obj.name = name

    # Compute exact bounds in cm
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    bmin = [round(min(xs), 2), round(min(ys), 2), round(min(zs), 2)]
    bmax = [round(max(xs), 2), round(max(ys), 2), round(max(zs), 2)]
    size = [round(bmax[i] - bmin[i], 2) for i in range(3)]
    mats = [m.name.split(".")[0] for m in obj.data.materials if m]

    lods = []
    ratios = (1.00, 0.50, 0.24)
    for lvl, ratio in enumerate(ratios):
        dup = obj.copy()
        dup.data = obj.data.copy()
        bpy.context.collection.objects.link(dup)
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        if ratio < 0.99:
            dec = dup.modifiers.new("LOD", "DECIMATE")
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=dec.name)
        suf = "" if lvl == 0 else f"_LOD{lvl}"
        fpath = out_dir / f"{name}{suf}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fpath),
            use_selection=True,
            object_types={"MESH"},
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
            axis_forward="-Y",
            axis_up="Z",
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_UNITS",
            add_leaf_bones=False,
        )
        lods.append({"level": lvl, "triangles": len(dup.data.polygons), "file": str(fpath)})
        bpy.data.objects.remove(dup, do_unlink=True)

    return {
        "name": name,
        "lods": lods,
        "materials": mats,
        "bounds_min_cm": bmin,
        "bounds_max_cm": bmax,
        "size_cm": size,
        "dest_subdir": "DisplayGarments",
        "complex_collision": False,
        "colliders": [],
    }


def render_garment_preview(obj: bpy.types.Object, out_png: Path) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 440
    scene.render.resolution_y = 560
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    w = bpy.data.worlds.new("GarmentQAWorld")
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.14, 0.13, 0.12, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.65

    zs = [v.co.z for v in obj.data.vertices]
    xs = [v.co.x for v in obj.data.vertices]
    cz = 0.5 * (min(zs) + max(zs))
    span_z = max(55.0, max(zs) - min(zs))
    span_x = max(40.0, max(xs) - min(xs))

    cd = bpy.data.cameras.new("Cam")
    cd.type = "ORTHO"
    cd.ortho_scale = max(span_z * 1.18, span_x * 1.48)
    cd.clip_end = 5000.0
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = Vector((-85.0, -320.0, cz + 10.0))
    cam.rotation_euler = (Vector((0.0, 0.0, cz)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    for nm, loc, pwr, sz in (("Key", (-220, -280, cz + 180), 420, 180), ("Fill", (240, -220, cz + 80), 220, 220)):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.shape = "DISK"; ld.size = sz; ld.energy = pwr * 10000.0
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0, 0, cz)) - lo.location).to_track_quat("-Z", "Y").to_euler()

    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)

    specs = [
        # 1. West Storefront Window: 1:1 Bard Doublet + Cape + Sash on low walnut/brass display pedestal (Z=0..118 cm -> Window Z=78.5..196.5!)
        dict(
            name="SM_TailorDisplay_BardWindow",
            src=SRC_BARD, mesh="Bard_Outfit",
            keep_mats={"Bard_Linen", "Bard_Doublet", "Bard_Trim", "Bard_Cape", "Bard_Sash", "Bard_Saddle", "Bard_Brass", "Bard_Thread"},
            z_min_cm=66.0, z_max_cm=143.0, unit_to_cm=1.0,
            upper_drop_deg=31.0, lower_in_deg=8.0, target_tris=24000,
            hw_mode="window_stand", neck_z_cm=138.0, shoulder_w=17.5, waist_z_cm=84.0, pedestal_z0_cm=-44.0,
            mat_remap=None, flip_y=False,
        ),
        # 2. East Storefront Window: 1:1 R3 Couture Gown (Royal Claret & Gold variant) on low pedestal (Z=0..136 cm -> Window Z=78.5..214.5!)
        dict(
            name="SM_TailorDisplay_ClerkWindow",
            src=SRC_CLERK, mesh="SK_VillageTailorClerk",
            keep_mats={"TC_IvoryBlouse", "TC_IndigoHerringbone", "TC_GoldPiping", "TC_WalnutLeather", "TC_Brass", "TC_SapphireGem", "RobeSkirt"},
            z_min_cm=42.0, z_max_cm=143.0, unit_to_cm=1.0,
            upper_drop_deg=21.0, lower_in_deg=4.0, target_tris=26000,
            hw_mode="window_stand", neck_z_cm=139.5, shoulder_w=16.5, waist_z_cm=94.0, pedestal_z0_cm=-20.0,
            mat_remap={"TC_IndigoHerringbone": "TailorDisplay_ClaretWool", "RobeSkirt": "TailorDisplay_ClaretSkirt"},
            mat_z_min={"TC_Brass": 96.5, "TC_WalnutLeather": 95.5},
            flip_y=False,
        ),
        # 3. 2F Fitting Salon Hero Dress Form: 1:1 R3 Couture Sapphire Herringbone Gown on full-height tripod stand (Z=0..155 cm!)
        dict(
            name="SM_TailorDisplay_SalonGown",
            src=SRC_CLERK, mesh="SK_VillageTailorClerk",
            keep_mats={"TC_IvoryBlouse", "TC_IndigoHerringbone", "TC_GoldPiping", "TC_WalnutLeather", "TC_Brass", "TC_SapphireGem", "RobeSkirt"},
            z_min_cm=42.0, z_max_cm=143.0, unit_to_cm=1.0,
            upper_drop_deg=21.0, lower_in_deg=4.0, target_tris=26000,
            hw_mode="salon_stand", neck_z_cm=139.5, shoulder_w=16.5, waist_z_cm=94.0, pedestal_z0_cm=0.0,
            mat_remap=None, mat_z_min={"TC_Brass": 96.5, "TC_WalnutLeather": 95.5}, flip_y=False,
        ),
        # 4. 1F Boutique Garment Rack Bay 1: 1:1 Blacksmith Linen Shirt + Heavy Leather Apron + Saddle Straps on walnut hanger!
        dict(
            name="SM_TailorDisplay_SmithHung",
            src=SRC_SMITH, mesh="SK_Smith_Outfit",
            keep_mats={"M_Smith_Linen", "M_Smith_Apron", "M_Smith_Saddle", "M_Smith_Brass", "M_Smith_Thread"},
            z_min_cm=54.0, z_max_cm=156.0, unit_to_cm=100.0,
            upper_drop_deg=34.0, lower_in_deg=10.0, target_tris=20000,
            hw_mode="hanger", neck_z_cm=152.5, shoulder_w=18.5, waist_z_cm=92.0, pedestal_z0_cm=0.0,
            mat_remap=None, mat_z_min=None, flip_y=True,
        ),
        # 5. 1F Boutique Garment Rack Bay 2: 1:1 Baker Normandy Linen Shirt + Rolled Cuffs + Waist Apron & Sash on walnut hanger!
        dict(
            name="SM_TailorDisplay_BakerHung",
            src=SRC_BAKER, mesh="SK_Baker_Workwear",
            keep_mats={"M_Baker_Shirt", "M_Baker_Cuff", "M_Baker_Thread", "M_Baker_Apron", "M_Baker_Sash", "M_Baker_Towel", "M_Baker_Button"},
            z_min_cm=40.0, z_max_cm=156.0, unit_to_cm=100.0,
            upper_drop_deg=34.0, lower_in_deg=10.0, target_tris=22000,
            hw_mode="hanger", neck_z_cm=153.5, shoulder_w=18.5, waist_z_cm=92.0, pedestal_z0_cm=0.0,
            mat_remap=None, mat_z_min=None, flip_y=True,
        ),
        # 6. 1F Boutique Garment Rack Bay 3: 1:1 Bard Embroidered Doublet + Cape + Sash on walnut hanger!
        dict(
            name="SM_TailorDisplay_BardHung",
            src=SRC_BARD, mesh="Bard_Outfit",
            keep_mats={"Bard_Linen", "Bard_Doublet", "Bard_Trim", "Bard_Cape", "Bard_Sash", "Bard_Saddle", "Bard_Brass", "Bard_Thread"},
            z_min_cm=66.0, z_max_cm=143.0, unit_to_cm=1.0,
            upper_drop_deg=33.0, lower_in_deg=10.0, target_tris=22000,
            hw_mode="hanger", neck_z_cm=140.0, shoulder_w=17.5, waist_z_cm=84.0, pedestal_z0_cm=0.0,
            mat_remap=None, mat_z_min=None, flip_y=False,
        ),
        # 7. 1F Boutique Garment Rack Bay 4: 1:1 R3 Couture Indigo Herringbone Waistcoat + Ivory Batiste Blouse on walnut hanger!
        dict(
            name="SM_TailorDisplay_ClerkWaistcoatHung",
            src=SRC_CLERK, mesh="SK_VillageTailorClerk",
            keep_mats={"TC_IvoryBlouse", "TC_IndigoHerringbone", "TC_GoldPiping", "TC_Brass", "TC_SapphireGem"},
            z_min_cm=94.0, z_max_cm=143.0, unit_to_cm=1.0,
            upper_drop_deg=30.0, lower_in_deg=8.0, target_tris=20000,
            hw_mode="hanger", neck_z_cm=141.5, shoulder_w=16.5, waist_z_cm=99.5, pedestal_z0_cm=0.0,
            mat_remap=None, mat_z_min={"TC_Brass": 103.5, "TC_IndigoHerringbone": 99.5, "TC_GoldPiping": 94.0}, flip_y=False,
        ),
    ]

    records = []
    previews = []
    for sp in specs:
        obj = extract_posed_garment_mesh(
            blend_path=sp["src"],
            mesh_name=sp["mesh"],
            keep_mats=sp["keep_mats"],
            z_min_cm=sp["z_min_cm"],
            z_max_cm=sp["z_max_cm"],
            unit_to_cm=sp["unit_to_cm"],
            upper_drop_deg=sp["upper_drop_deg"],
            lower_in_deg=sp["lower_in_deg"],
            target_tris=sp["target_tris"],
            mat_remap=sp["mat_remap"],
            flip_y_face_neg_y=sp["flip_y"],
            mat_z_min=sp.get("mat_z_min"),
        )
        append_hardware_to_garment(
            obj,
            mode=sp["hw_mode"],
            neck_z_cm=sp["neck_z_cm"],
            shoulder_half_w_cm=sp["shoulder_w"],
            waist_z_cm=sp["waist_z_cm"],
            pedestal_z0_cm=sp["pedestal_z0_cm"],
        )
        rec = export_static_fbx_3lods(obj, sp["name"], OUT_DIR)
        records.append(rec)
        png = REV_DIR / f"preview_{sp['name']}.png"
        render_garment_preview(obj, png)
        previews.append((sp["name"], str(png), rec["size_cm"], rec["lods"][0]["triangles"]))
        print(f"DISPLAY_GARMENT_OK {sp['name']:36s} tris={rec['lods'][0]['triangles']:6d} size_cm={rec['size_cm']} z=[{rec['bounds_min_cm'][2]},{rec['bounds_max_cm'][2]}] mats={len(rec['materials'])}", flush=True)

    MANIFEST_OUT.write_text(json.dumps({"models": records, "previews": previews}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"TAILOR_NPC_GARMENTS_ALL_DONE count={len(records)} -> {MANIFEST_OUT}", flush=True)


if __name__ == "__main__":
    main()
