"""Blender 5.1 Anatomical & Crystal Model-Split Death Shatter Kit Authoring Script
for QuarryCavern Secret Boss 「共生心脏 (SK_SymbioticHeart)」.

Splits the exact live centimeter master mesh (`SK_SymbioticHeart_CM_Master.blend`) along real anatomical
& crystal fracture boundaries into 8 standalone, locally centered, capped, Non-Nanite Chaos-ready StaticMeshes
reusing the existing Boss materials (`M_SymbioticHeart_Upper`, `M_SymbioticHeart_BoneLegs`, `M_SymbioticHeart_CrystalMeteor`)
for +0 MB extra texture VRAM:

  1. SM_SymbioticHeart_Death_CrownMain  - Fractured hero central sapphire crystal crown cluster
  2. SM_SymbioticHeart_Death_CrownSide  - Cleaved lateral sapphire crystal spire cluster
  3. SM_SymbioticHeart_Death_RibBasin   - Shattered central ribcage altar bowl & torn basalt collar rim
  4. SM_SymbioticHeart_Death_DeadHeart  - Detached ruptured heart core (darkened dead organ)
  5. SM_SymbioticHeart_Death_MinerL     - Detached left fossilized miner torso, skull/helmet & arm remnant
  6. SM_SymbioticHeart_Death_MinerR     - Detached right fossilized miner torso, skull/helmet & arm remnant
  7. SM_SymbioticHeart_Death_LegL       - Fractured left articulated bone femur/knee-crystal/shin limb
  8. SM_SymbioticHeart_Death_LegR       - Fractured right articulated bone femur/knee-crystal/shin limb

Dual-Drive Outputs:
  - FBX LOD0/LOD1: F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart/Exports/DeathParts/
  - QA Sheet:      F:/FPSGAMEData/ArtReviews/SymbioticHeart_20261210/SymbioticHeart_DeathSplitParts_8Panel_Sheet.png
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
import numpy as np

MON_SRC    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart")
MASTER_CM  = MON_SRC / "BlenderMaster" / "SK_SymbioticHeart_CM_Master.blend"
DEATH_DIR  = MON_SRC / "Exports" / "DeathParts"
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/SymbioticHeart_20261210")


def dominant_bone_for_vert(v: bpy.types.MeshVertex, vg_names: dict[int, str]) -> str:
    best_name = "spine_01"
    best_w = -1.0
    for g in v.groups:
        if g.weight > best_w:
            best_w = g.weight
            best_name = vg_names.get(g.group, "spine_01")
    return best_name


def classify_face_part(face: bpy.types.MeshPolygon, verts, v_bone: list[str]) -> str:
    """Assigns each face cleanly to one of the 8 realistic anatomical/crystal shatter pieces."""
    counts: dict[str, int] = {}
    center = Vector((0.0, 0.0, 0.0))
    for vi in face.vertices:
        b = v_bone[vi]
        counts[b] = counts.get(b, 0) + 1
        center += verts[vi].co
    center /= float(len(face.vertices))
    dom = max(counts.items(), key=lambda kv: kv[1])[0]

    # 1) Crystal crown split asymmetrically into Main central cluster + Side fractured cluster (strictly z > 188 cm!)
    if dom == "crystal_crown" and center.z > 188.0:
        return "SM_SymbioticHeart_Death_CrownSide" if center.x < -8.0 else "SM_SymbioticHeart_Death_CrownMain"
    # 2) Ruptured Heart Core!
    if dom == "heart_core":
        return "SM_SymbioticHeart_Death_DeadHeart"
    # 3) Left & Right Fused Miners (torso, head, mutated grasping arms — incl. right skull/torso above rib rim!)
    if dom.startswith("miner_l_") or (center.x > 26.0 and center.z > 164.0 and dom in ("spine_01", "spine_02")):
        return "SM_SymbioticHeart_Death_MinerL"
    if dom.startswith("miner_r_") or (center.x < -24.0 and center.z > 158.0 and dom in ("spine_01", "spine_02", "crystal_crown")):
        return "SM_SymbioticHeart_Death_MinerR"
    # 4) Left & Right Articulated Bone Legs (femur, knee crystal, tibia, clawed foot)
    if dom in ("thigh_l", "calf_l", "foot_l", "toe_l"):
        return "SM_SymbioticHeart_Death_LegL"
    if dom in ("thigh_r", "calf_r", "foot_r", "toe_r"):
        return "SM_SymbioticHeart_Death_LegR"
    # 5) Central Ribcage Altar Basin, Pelvis & Torn Basalt Collar
    return "SM_SymbioticHeart_Death_RibBasin"


def seal_all_boundary_loops_solid(bm: bmesh.types.BMesh) -> int:
    """Finds EVERY open boundary edge loop regardless of vertex count (24..2000+ edges!) and closes it with
    a solid slightly-recessed fractured rock/bone cross-section fan so ZERO death pieces ever look hollow!"""
    uv_layer = bm.loops.layers.uv.active
    col_layer = bm.loops.layers.color.active

    # Step 1: Remove any degenerate wire/loose edges first
    loose_e = [e for e in bm.edges if len(e.link_faces) == 0]
    if loose_e:
        bmesh.ops.delete(bm, geom=loose_e, context="EDGES")

    # Step 2: Trace every boundary loop via directed half-edge adjacency
    bm.edges.ensure_lookup_table()
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    if not boundary_edges:
        return 0

    # Build vertex -> outgoing boundary edges map (oriented consistently opposite existing face loop!)
    adj: dict[int, list[bmesh.types.BMEdge]] = {}
    for e in boundary_edges:
        adj.setdefault(e.verts[0].index, []).append(e)
        adj.setdefault(e.verts[1].index, []).append(e)

    visited_edges: set[int] = set()
    loops_verts: list[list[bmesh.types.BMVert]] = []
    loops_mat: list[int] = []

    for start_e in boundary_edges:
        if start_e.index in visited_edges:
            continue
        # Determine dominant material index from adjacent face
        mat_idx = start_e.link_faces[0].material_index if start_e.link_faces else 0
        # Orient edge opposite its existing face's loop direction so the new cap face points OUTWARD!
        f0 = start_e.link_faces[0]
        v_a, v_b = start_e.verts[0], start_e.verts[1]
        for lp in f0.loops:
            if lp.edge == start_e:
                # Existing face goes lp.vert -> lp.link_loop_next.vert; cap should go reverse!
                v_a = lp.link_loop_next.vert
                v_b = lp.vert
                break

        visited_edges.add(start_e.index)
        chain = [v_a, v_b]
        cur_v = v_b
        guard = 0
        while cur_v != v_a and guard < 4096:
            guard += 1
            nxt_e = None
            for cand in adj.get(cur_v.index, []):
                if cand.index not in visited_edges:
                    nxt_e = cand
                    break
            if nxt_e is None:
                break
            visited_edges.add(nxt_e.index)
            cur_v = nxt_e.other_vert(cur_v)
            if cur_v != v_a:
                chain.append(cur_v)

        if len(chain) >= 3:
            loops_verts.append(chain)
            loops_mat.append(mat_idx)

    # Step 3: Cap EVERY traced loop with a recessed 2-tier organic fracture cross-section (ZERO flat paper cap!)
    for loop_v, mat_idx in zip(loops_verts, loops_mat):
        n = len(loop_v)
        # Compute loop centroid & average outward cut normal (Newell's method)
        center = Vector((0.0, 0.0, 0.0))
        normal = Vector((0.0, 0.0, 0.0))
        for i in range(n):
            p0 = loop_v[i].co
            p1 = loop_v[(i + 1) % n].co
            center += p0
            normal.x += (p0.y - p1.y) * (p0.z + p1.z)
            normal.y += (p0.z - p1.z) * (p0.x + p1.x)
            normal.z += (p0.x - p1.x) * (p0.y + p1.y)
        center /= float(n)
        n_len = normal.length
        normal = (normal / n_len) if n_len > 1e-6 else Vector((0.0, 0.0, -1.0))

        # Always recess gently INWARD toward the part's own mass centroid (0,0,0) -> ZERO outward spikes on curved cuts!
        inward = (-center).normalized() if center.length > 1e-4 else Vector((0.0, 0.0, 0.0))
        avg_r = sum((v.co - center).length for v in loop_v) / float(n)
        recess = min(2.4, avg_r * 0.10)

        # Pick dark stone/bone UV coordinates inside the existing texture atlas so cut faces look solid & natural!
        cap_uv = (0.75, 0.75) if mat_idx == 1 else (0.18, 0.16)
        cap_col = (0.28, 0.12, 0.0, 1.0)  # Dark crevice AO (0.28) + zero glow!

        if n <= 6:
            v_c = bm.verts.new(center + inward * (recess * 0.5))
            for i in range(n):
                va, vb = loop_v[i], loop_v[(i + 1) % n]
                try:
                    nf = bm.faces.new((va, vb, v_c))
                    nf.material_index = mat_idx
                    nf.smooth = False
                    for lp in nf.loops:
                        if uv_layer: lp[uv_layer].uv = cap_uv
                        if col_layer: lp[col_layer] = cap_col
                except ValueError:
                    pass
        else:
            # Clean smooth concentric inset ring pulled gently toward the solid interior -> ZERO star spikes!
            inset_ring = []
            for i in range(n):
                p_in = loop_v[i].co.lerp(center, 0.50) + inward * (recess * 0.45)
                inset_ring.append(bm.verts.new(p_in))
            v_c = bm.verts.new(center + inward * recess)

            for i in range(n):
                ni = (i + 1) % n
                va, vb = loop_v[i], loop_v[ni]
                ia, ib = inset_ring[i], inset_ring[ni]
                for tri in ((va, vb, ib), (va, ib, ia), (ia, ib, v_c)):
                    try:
                        nf = bm.faces.new(tri)
                        nf.material_index = mat_idx
                        nf.smooth = False
                        for lp in nf.loops:
                            if uv_layer: lp[uv_layer].uv = cap_uv
                            if col_layer: lp[col_layer] = cap_col
                    except ValueError:
                        pass

    # Fallback sweep for any remaining tiny pinholes (e.g. non-manifold pinch vertices)
    rem_b = [e for e in bm.edges if e.is_boundary]
    if rem_b:
        try:
            bmesh.ops.holes_fill(bm, edges=rem_b, sides=512)
        except Exception:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return sum(1 for e in bm.edges if e.is_boundary)


def extract_and_export_part(
    src_obj: bpy.types.Object,
    part_name: str,
    face_indices: list[int],
) -> tuple[bpy.types.Object, dict]:
    """Extracts the exact subset of faces (preserving UVs, VertexColor `Col`, and exact Material Slots!),
    centers the part around its own mass centroid for clean Chaos rigid-body spinning, seals ALL open fracture
    cut loops into solid closed watertight chunks (ZERO hollow cavities!), and exports LOD0 + LOD1 native cm FBX."""
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = part_name
    dup.parent = None
    dup.modifiers.clear()
    dup.vertex_groups.clear()
    bpy.context.scene.collection.objects.link(dup)

    keep_set = set(face_indices)
    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bm.faces.ensure_lookup_table()
    to_del = [f for f in bm.faces if f.index not in keep_set]
    bmesh.ops.delete(bm, geom=to_del, context="FACES")

    # Strip tiny floating disconnected micro-islands (< 10% of largest connected component) so every piece is solid!
    visited = set()
    components = []
    for f in bm.faces:
        if f in visited:
            continue
        comp = []
        stack = [f]
        visited.add(f)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        stack.append(nf)
        components.append(comp)
    if len(components) > 1:
        max_len = max(len(c) for c in components)
        drop_faces = [f for c in components if len(c) < max(24, int(max_len * 0.12)) for f in c]
        if drop_faces:
            bmesh.ops.delete(bm, geom=drop_faces, context="FACES")

    # Remove any isolated orphan vertices/edges & weld microscopic UV-seam doubles before hole sealing!
    orphan_v = [v for v in bm.verts if not v.link_faces]
    if orphan_v:
        bmesh.ops.delete(bm, geom=orphan_v, context="VERTS")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.05)

    # Compute exact centroid in cm and shift vertices so local origin (0,0,0) == center of mass!
    if len(bm.verts) == 0:
        bm.free()
        raise RuntimeError(f"Empty death part: {part_name}")

    centroid = Vector((0.0, 0.0, 0.0))
    for v in bm.verts:
        centroid += v.co
    centroid /= float(len(bm.verts))

    for v in bm.verts:
        v.co -= centroid

    # Seal EVERY single fracture cut opening into a solid closed cross-section (ZERO hollow shells!)
    open_after = seal_all_boundary_loops_solid(bm)
    bmesh.ops.triangulate(bm, faces=bm.faces)

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    extent = [round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1), round(max(zs) - min(zs), 1)]

    # Keep only material slots actually referenced by this split piece!
    used_mats = sorted({f.material_index for f in bm.faces})
    mat_remap = {old_i: new_i for new_i, old_i in enumerate(used_mats)}
    orig_mats = list(dup.data.materials)
    for f in bm.faces:
        f.material_index = mat_remap[f.material_index]

    bm.to_mesh(dup.data)
    bm.free()
    dup.data.materials.clear()
    slot_names = []
    for old_i in used_mats:
        m = orig_mats[old_i] if old_i < len(orig_mats) else None
        dup.data.materials.append(m)
        slot_names.append(m.name if m else "None")
    dup.data.update()

    # Export LOD0 (capped cleanly <= 8k tris for fast Chaos rendering!) & LOD1 (42% decimate)
    DEATH_DIR.mkdir(parents=True, exist_ok=True)
    lod_receipts = []
    cur_tris = len(dup.data.polygons)
    base_ratio = min(1.0, 6500.0 / max(1.0, float(cur_tris)))
    for lod_idx, ratio in enumerate([base_ratio, base_ratio * 0.42]):
        ld = dup.copy()
        ld.data = dup.data.copy()
        ld.name = part_name if lod_idx == 0 else f"{part_name}_LOD{lod_idx}"
        bpy.context.scene.collection.objects.link(ld)
        if ratio < 0.995:
            mod = ld.modifiers.new("Dec", "DECIMATE")
            mod.ratio = max(0.08, ratio)
            mod.use_collapse_triangulate = True
            bpy.ops.object.select_all(action="DESELECT")
            ld.select_set(True)
            bpy.context.view_layer.objects.active = ld
            bpy.ops.object.modifier_apply(modifier=mod.name)

        bm2 = bmesh.new(); bm2.from_mesh(ld.data)
        bmesh.ops.triangulate(bm2, faces=bm2.faces)
        n_tris = len(bm2.faces)
        bm2.to_mesh(ld.data); bm2.free()

        out_fbx = DEATH_DIR / f"{part_name}_LOD{lod_idx}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        ld.select_set(True)
        bpy.context.view_layer.objects.active = ld
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
            use_tspace=True,
            colors_type="LINEAR",
        )
        lod_receipts.append({"lod": lod_idx, "tris": n_tris, "fbx": str(out_fbx)})
        bpy.data.objects.remove(ld, do_unlink=True)

    return dup, {
        "name": part_name,
        "rest_centroid_cm": [round(centroid.x, 1), round(centroid.y, 1), round(centroid.z, 1)],
        "extent_cm": extent,
        "open_boundary_edges": open_after,
        "material_slots": slot_names,
        "lods": lod_receipts,
    }


def render_8panel_death_parts_sheet(part_objs: list[bpy.types.Object]) -> Path:
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices: d.use = True
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    tw, th = 440, 440
    scene.render.resolution_x = tw
    scene.render.resolution_y = th
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("DeathPartsQAWorld")
    scene.world = world; world.use_nodes = True
    wnt = world.node_tree; wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs[0].default_value = (0.045, 0.05, 0.062, 1.0)
    wbg.inputs[1].default_value = 0.72
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    def add_light(name, loc, tgt, energy, col, sz):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.color = col; ld.size = sz
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

    add_light("Key",  (-220, -260, 210), (0, 0, 0), 3600000.0, (0.98, 0.94, 0.88), 160.0)
    add_light("Rim",  ( 240,  220, 180), (0, 0, 0), 2800000.0, (0.45, 0.72, 1.00), 140.0)
    add_light("Fill", ( 190, -190,  60), (0, 0, 0), 1500000.0, (0.95, 0.45, 0.46), 120.0)

    cam_d = bpy.data.cameras.new("PartCam"); cam_d.lens = 48; cam_d.clip_end = 4000.0
    cam = bpy.data.objects.new("PartCam", cam_d)
    scene.collection.objects.link(cam); scene.camera = cam

    # Hide original rig/mesh during QA renders
    for o in bpy.data.objects:
        if o not in part_objs and o.type == "MESH":
            o.hide_render = True

    pad = 8
    rows, cols = 2, 4
    sw = tw * cols + pad * (cols + 1)
    sh = th * rows + pad * (rows + 1)
    canvas = np.full((sh, sw, 4), [0.075, 0.08, 0.095, 1.0], dtype=np.float32)

    tmp = REVIEW_DIR / "_tmp_deathpart_tile.png"
    # Render BOTH Front-3Q sheet AND Underside/Cut-Face sheet to visually verify 0 hollow cavities on every piece!
    for suffix, cam_mul in [
        ("SymbioticHeart_DeathSplitParts_8Panel_Sheet.png", (-0.65, -0.85,  0.42)),
        ("SymbioticHeart_DeathSplitParts_CutFaceQA_Sheet.png", ( 0.62,  0.72, -0.58)),
    ]:
        canvas = np.full((sh, sw, 4), [0.075, 0.08, 0.095, 1.0], dtype=np.float32)
        for idx, po in enumerate(part_objs[:8]):
            for o in part_objs:
                o.hide_render = (o != po)
            po.location = Vector((0.0, 0.0, 0.0))
            dims = po.dimensions
            rad = max(25.0, max(dims.x, dims.y, dims.z) * 0.58)
            dist = rad * 3.1
            cam.location = Vector((dist * cam_mul[0], dist * cam_mul[1], dist * cam_mul[2]))
            cam.rotation_euler = (Vector((0.0, 0.0, 0.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()

            scene.render.filepath = str(tmp)
            bpy.ops.render.render(write_still=True)

            im = bpy.data.images.load(str(tmp)); im.colorspace_settings.name = "Non-Color"
            arr = np.empty(tw * th * 4, dtype=np.float32); im.pixels.foreach_get(arr)
            bpy.data.images.remove(im)
            arr = arr.reshape((th, tw, 4))
            r = idx // cols
            c = idx % cols
            y0 = sh - pad - (r + 1) * th - r * pad
            x0 = pad + c * (tw + pad)
            canvas[y0:y0 + th, x0:x0 + tw, :] = arr

        sheet_path = REVIEW_DIR / suffix
        sh_im = bpy.data.images.new("_DeathPartsSheet", width=sw, height=sh, alpha=False)
        sh_im.colorspace_settings.name = "Non-Color"
        sh_im.pixels.foreach_set(canvas.ravel())
        sh_im.filepath_raw = str(sheet_path); sh_im.file_format = "PNG"; sh_im.save()
        bpy.data.images.remove(sh_im)

    tmp.unlink(missing_ok=True)
    return REVIEW_DIR / "SymbioticHeart_DeathSplitParts_8Panel_Sheet.png"


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_CM))
    src_obj = bpy.data.objects["SK_SymbioticHeart"]
    arm_obj = bpy.data.objects["SK_SymbioticHeart_Armature"]
    # Reset armature to clean Rest Pose before splitting!
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
    for pb in arm_obj.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = Vector((1.0, 1.0, 1.0))
    bpy.context.view_layer.update()

    vg_names = {vg.index: vg.name for vg in src_obj.vertex_groups}
    verts = src_obj.data.vertices
    v_bone = [dominant_bone_for_vert(v, vg_names) for v in verts]

    buckets: dict[str, list[int]] = {}
    for f in src_obj.data.polygons:
        pname = classify_face_part(f, verts, v_bone)
        buckets.setdefault(pname, []).append(f.index)

    order = [
        "SM_SymbioticHeart_Death_CrownMain",
        "SM_SymbioticHeart_Death_CrownSide",
        "SM_SymbioticHeart_Death_RibBasin",
        "SM_SymbioticHeart_Death_DeadHeart",
        "SM_SymbioticHeart_Death_MinerL",
        "SM_SymbioticHeart_Death_MinerR",
        "SM_SymbioticHeart_Death_LegL",
        "SM_SymbioticHeart_Death_LegR",
    ]
    part_objs = []
    part_receipts = []
    for pname in order:
        f_ids = buckets.get(pname, [])
        po, rec = extract_and_export_part(src_obj, pname, f_ids)
        part_objs.append(po)
        part_receipts.append(rec)
        print(f"[DEATH_PART_OK] {json.dumps(rec)}", flush=True)

    sheet = render_8panel_death_parts_sheet(part_objs)
    summary = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "qa_sheet": str(sheet),
        "parts": part_receipts,
    }
    (MON_SRC / "symbiotic_heart_death_parts_receipt.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SYMBIOTIC_DEATH_PARTS_DONE=" + json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
