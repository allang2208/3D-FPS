"""Author SM_WoodenBuckler_Boss_Spiked (尖刺锻铁盾芯) V2 from SM_WoodenBuckler_Boss_Factory.

V2 refinements:
  * Smooth circular hammered collar lip (R=7.38cm, inside 8 rivets at R>=7.65cm) cleanly
    covers the boolean dome-cut transition -> zero sawtooth edge on flange.
  * Rear buried mounting sleeve (X<8.18cm outward faces) remapped to pure dark forged iron UV
    so solo views & workbench icons show 100% clean forged steel with zero wood-cut stripe.
  * Preserves welded watertight topology (comps=1, bnd=0, non_man=0) in exported FBX using
    smooth-group sharp edges (no EdgeSplit topology cracking during UE5 LOD1/LOD2 reduction).
  * Wider icon camera framing so the full 8-rivet circular flange + dramatic 8-ridged spike
    fit completely inside the 1024x1024 frame with zero top/bottom clipping.
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler")
MOD_DIR = ROOT / "Modules"
TEX_DIR = ROOT / "Textures"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerSpikedBoss20261206")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

FACTORY_BOSS_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Factory.fbx"
WOOD_BODY_FBX = MOD_DIR / "SM_WoodenBuckler_WoodBody.fbx"
RIM_FBX = MOD_DIR / "SM_WoodenBuckler_Rim_Factory.fbx"
GRIP_STRAP_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_Factory.fbx"

OUT_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Spiked.fbx"
OUT_BLEND = MOD_DIR / "SM_WoodenBuckler_Boss_Spiked.blend"
OUT_META = MOD_DIR / "buckler_spiked_boss_meta.json"

# Pure forged-iron UV patches verified on T_WoodenBuckler_BaseColor + ORM (met>=0.65, zero wood)
IRON_DARK_UV = (0.082, 0.138, 0.762, 0.832)   # dark hammered iron (skirt, collar, rear sleeve)
IRON_SPIKE_UV = (0.860, 0.915, 0.218, 0.270)  # slightly brighter burnished iron (fluted spike)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_fbx_single(filepath: Path, name: str):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(filepath))
    added = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    if not added:
        raise RuntimeError(f"No mesh imported from {filepath}")
    obj = added[0]
    obj.name = name
    obj.data.name = name
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    return obj


def build_pbr_material(name: str = "M_WoodenBuckler_Boss"):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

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


def make_revolved_solid(name: str, rings: list, segs: int = 64, radial_fn=None):
    bm = bmesh.new()
    ring_verts = []
    for ri, (x_m, r_m) in enumerate(rings):
        if r_m <= 1e-6:
            v = bm.verts.new((x_m, 0.0, 0.0))
            ring_verts.append([v])
        else:
            rv = []
            for s in range(segs):
                theta = (2.0 * math.pi * s) / segs
                ax, ar = radial_fn(x_m, r_m, theta, ri) if radial_fn else (x_m, r_m)
                rv.append(bm.verts.new((ax, ar * math.cos(theta), ar * math.sin(theta))))
            ring_verts.append(rv)

    for i in range(len(ring_verts) - 1):
        a = ring_verts[i]
        b = ring_verts[i + 1]
        if len(a) == 1 and len(b) == 1:
            continue
        elif len(a) == 1:
            v0 = a[0]
            for s in range(segs):
                bm.faces.new((v0, b[(s + 1) % segs], b[s]))
        elif len(b) == 1:
            v1 = b[0]
            for s in range(segs):
                bm.faces.new((a[s], a[(s + 1) % segs], v1))
        else:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((a[s], a[sn], b[sn], b[s]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_dome_cutter():
    """Cleanly removes ONLY the front spherical dome (r <= 7.20cm, x >= floor(r)),
    strictly inside the 8-rivet ring (rivets sit at r ~ 7.7..9.1cm) and safely in front
    of the rear concave finger cavity."""
    rings = [
        (0.1208, 0.0),
        (0.1193, 0.014),
        (0.1162, 0.024),
        (0.1114, 0.034),
        (0.1050, 0.044),
        (0.0970, 0.054),
        (0.0902, 0.063),
        (0.0890, 0.0720),
        (0.1750, 0.0720),
        (0.1750, 0.0),
    ]
    return make_revolved_solid("DomeCutter", rings, segs=64)


def build_forged_spike_solid():
    """Forged medieval 8-ridged fluted war spike + circular bead collar (R=7.42cm) covering seam cleanly."""
    rings = [
        # Rear floor strictly in front of rear concave cavity (+0.42cm wall clearance everywhere)
        (0.1196, 0.0),      # 0
        (0.1178, 0.016),    # 1
        (0.1140, 0.028),    # 2
        (0.1078, 0.040),    # 3
        (0.0988, 0.052),    # 4
        (0.0862, 0.065),    # 5
        (0.0862, 0.0740),   # 6: cleanly overlaps the 7.20cm cut rim (sits flush on flat flange, clears rivets r>=7.68cm)
        # Circular hammered base bead lip (completely masks boolean junction with crisp forged rim)
        (0.0892, 0.0744),   # 7: seated onto flange surface
        (0.0924, 0.0732),   # 8: raised forged bead shoulder
        (0.0942, 0.0702),   # 9: bead inner bevel
        (0.0954, 0.0672),   # 10: skirt root crease
        # Concave-flared forged iron conical boss skirt
        (0.0996, 0.0612),   # 11
        (0.1045, 0.0544),   # 12
        (0.1098, 0.0474),   # 13
        (0.1150, 0.0410),   # 14
        (0.1198, 0.0355),   # 15: neck into collar
        # Forged octagonal collar ring
        (0.1214, 0.0365),   # 16
        (0.1238, 0.0400),   # 17: lower chamfer
        (0.1278, 0.0400),   # 18: upper chamfer
        (0.1304, 0.0355),   # 19
        (0.1322, 0.0324),   # 20: spike root groove
        # 8-ridged fluted medieval war spike (X=13.22 -> 20.45cm, +5.94cm past factory round dome)
        (0.1382, 0.0300),   # 21
        (0.1462, 0.0264),   # 22
        (0.1552, 0.0224),   # 23
        (0.1652, 0.0182),   # 24
        (0.1752, 0.0139),   # 25
        (0.1852, 0.0096),   # 26
        (0.1942, 0.0056),   # 27
        (0.2008, 0.0025),   # 28
        (0.2040, 0.0009),   # 29
        (0.2048, 0.0),      # 30: tip apex
    ]

    def radial_shape(x_m, r_m, theta, ri):
        if ri <= 10:
            return x_m, r_m

        s4 = abs(math.sin(4.0 * theta))
        flute = 1.0 - (1.0 - s4) ** 1.45
        cardinal_boost = 0.045 * (math.cos(4.0 * theta) * 0.5 + 0.5)

        if 11 <= ri <= 15:
            blend = (ri - 10) / 5.0
            blend = blend * blend * (3.0 - 2.0 * blend)
            hammer = 0.00024 * math.sin(12.0 * theta + ri * 1.3) * math.cos(7.0 * theta - ri * 0.9)
            scale = 1.0 - blend * (0.075 * flute) + blend * (0.025 * cardinal_boost)
            return x_m, r_m * scale + hammer

        if 16 <= ri <= 19:
            sector = ((theta + math.pi / 8.0) % (math.pi / 4.0)) - (math.pi / 8.0)
            oct_scale = math.cos(math.pi / 8.0) / max(0.5, math.cos(sector))
            scale = 0.15 + 0.85 * oct_scale
            return x_m, r_m * scale

        if ri == 20:
            scale = 1.0 - 0.14 * flute + 0.03 * cardinal_boost
            return x_m, r_m * scale

        if 21 <= ri <= 29:
            tip_t = (ri - 21) / 8.0
            flute_depth = 0.185 * (1.0 - 0.35 * (tip_t ** 2.2))
            hammer = 0.00016 * (1.0 - tip_t) * math.sin(16.0 * theta + ri * 2.1)
            scale = 1.0 - flute_depth * flute + (0.055 * (1.0 - 0.4 * tip_t)) * cardinal_boost
            return x_m, max(0.0004, r_m * scale + hammer)

        return x_m, r_m

    return make_revolved_solid("ForgedSpikeSolid", rings, segs=64, radial_fn=radial_shape)


def map_uv_box(bm, faces, uv_layer, box, x0, x1):
    u0, u1, v0, v1 = box
    dx = max(1e-5, x1 - x0)
    for f in faces:
        for l in f.loops:
            co = l.vert.co
            ang = math.atan2(co.z, co.y)
            fold = abs(((ang / (math.pi * 0.5)) % 2.0) - 1.0)
            tx = max(0.0, min(1.0, (co.x - x0) / dx))
            l[uv_layer].uv = (u0 + (u1 - u0) * (0.06 + 0.88 * fold),
                              v0 + (v1 - v0) * (0.06 + 0.88 * tx))


def assign_uvs_to_spike(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()
    skirt_faces = [f for f in bm.faces if f.calc_center_median().x < 0.1310]
    spike_faces = [f for f in bm.faces if f.calc_center_median().x >= 0.1310]
    map_uv_box(bm, skirt_faces, uv_layer, IRON_DARK_UV, 0.0860, 0.1320)
    map_uv_box(bm, spike_faces, uv_layer, IRON_SPIKE_UV, 0.1310, 0.2050)
    bm.to_mesh(obj.data)
    bm.free()


def clean_rear_sleeve_uvs(obj):
    """Remap the buried rear mounting cylinder & flange-back faces (which inherited wood-cut UVs
    in the original split) to pure dark forged iron so solo & icon renders are 100% pure steel."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()
    rear_outer = []
    for f in bm.faces:
        c = f.calc_center_median()
        r = math.hypot(c.y, c.z)
        # Rear outer sleeve (x < 0.0845, r > 0.066) or flange underside facing -X
        if c.x < 0.0845 and (r > 0.0665 or (r > 0.060 and f.normal.x < -0.5)):
            # Check outward radial or -X normal (leave the inner concave cup facing inward untouched!)
            rad_dir = Vector((0.0, c.y, c.z)).normalized() if r > 1e-5 else Vector((0, 0, 0))
            if f.normal.dot(rad_dir) > 0.20 or f.normal.x < -0.55:
                rear_outer.append(f)
    map_uv_box(bm, rear_outer, uv_layer, IRON_DARK_UV, 0.0340, 0.0860)
    bm.to_mesh(obj.data)
    bm.free()


def mesh_stats(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bnd = sum(1 for e in bm.edges if e.is_boundary)
    non_man = sum(1 for e in bm.edges if not e.is_manifold)
    visited = set()
    comps = 0
    for v in bm.verts:
        if v.index in visited:
            continue
        comps += 1
        q = [v]
        visited.add(v.index)
        while q:
            cur = q.pop()
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in visited:
                    visited.add(o.index)
                    q.append(o)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bmin = [round(min(xs) * 100.0, 2), round(min(ys) * 100.0, 2), round(min(zs) * 100.0, 2)]
    bmax = [round(max(xs) * 100.0, 2), round(max(ys) * 100.0, 2), round(max(zs) * 100.0, 2)]
    bsize = [round(bmax[i] - bmin[i], 2) for i in range(3)]
    bm.free()
    return dict(verts=len(obj.data.vertices), tris=tris, comps=comps, bnd=bnd, non_man=non_man,
                bounds_min_cm=bmin, bounds_max_cm=bmax, size_cm=bsize)


def apply_boolean(target, tool, operation: str):
    mod = target.modifiers.new(name=f"Bool_{operation}", type="BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.use_self = False
    mod.use_hole_tolerant = False
    mod.object = tool
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)


def mark_sharp_by_angle(obj, angle_deg: float = 38.0):
    """Mark hard specular creases WITHOUT splitting mesh topology (keeps comps=1, bnd=0 for clean UE5 LODs!)."""
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    thresh = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            e.smooth = (ang < thresh)
        else:
            e.smooth = False
    bm.to_mesh(obj.data)
    bm.free()


def setup_cycles_studio(transparent: bool = False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.35

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.055, 0.062, 0.075, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    add_area("KeyLight", (1.2, 0.9, 1.0), (0.08, 0.0, 0.0), 160.0, 0.9, (1.0, 0.95, 0.88))
    add_area("FillLight", (0.9, -1.1, 0.4), (0.08, 0.0, 0.0), 65.0, 1.2, (0.78, 0.88, 1.0))
    add_area("RimLight", (-0.8, 0.3, 1.1), (0.08, 0.0, 0.0), 130.0, 0.8, (0.90, 0.94, 1.0))
    add_area("BackLight", (-1.1, -0.5, -0.4), (0.0, 0.0, 0.0), 75.0, 1.0, (1.0, 0.92, 0.84))


def add_camera(name: str, loc, target, lens: float = 55.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.01
    cd.clip_end = 50.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return co


def render_view(cam, out_path: Path, res_x: int, res_y: int):
    scene = bpy.context.scene
    scene.camera = cam
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def export_spiked_fbx(boss):
    bpy.ops.object.select_all(action="DESELECT")
    boss.select_set(True)
    bpy.context.view_layer.objects.active = boss
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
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
    boss.select_set(False)


def main():
    clear_scene()
    boss_raw = import_fbx_single(FACTORY_BOSS_FBX, "SM_WoodenBuckler_Boss_Spiked")
    cutter = build_dome_cutter()
    spike = build_forged_spike_solid()

    mat = build_pbr_material("M_WoodenBuckler_Boss")
    for o in (boss_raw, cutter, spike):
        o.data.materials.clear()
        o.data.materials.append(mat)
    assign_uvs_to_spike(spike)
    assign_uvs_to_spike(cutter)

    apply_boolean(boss_raw, cutter, "DIFFERENCE")
    bpy.data.objects.remove(cutter, do_unlink=True)
    apply_boolean(boss_raw, spike, "UNION")
    bpy.data.objects.remove(spike, do_unlink=True)

    bm = bmesh.new()
    bm.from_mesh(boss_raw.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00015)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Ensure every face on the new dome/collar/spike (r < 7.45cm, x > 8.80cm) maps purely inside iron UV
    uv_layer = bm.loops.layers.uv.verify()
    fix_dark, fix_spike = [], []
    for f in bm.faces:
        c = f.calc_center_median()
        r = math.hypot(c.y, c.z)
        if r < 0.0745 and c.x > 0.0882:
            bad = False
            for l in f.loops:
                uv = l[uv_layer].uv
                in_dark = (IRON_DARK_UV[0] - 0.004 <= uv.x <= IRON_DARK_UV[1] + 0.004 and
                           IRON_DARK_UV[2] - 0.004 <= uv.y <= IRON_DARK_UV[3] + 0.004)
                in_spike = (IRON_SPIKE_UV[0] - 0.004 <= uv.x <= IRON_SPIKE_UV[1] + 0.004 and
                            IRON_SPIKE_UV[2] - 0.004 <= uv.y <= IRON_SPIKE_UV[3] + 0.004)
                if not (in_dark or in_spike):
                    bad = True
                    break
            if bad:
                (fix_spike if c.x >= 0.1310 else fix_dark).append(f)
    map_uv_box(bm, fix_dark, uv_layer, IRON_DARK_UV, 0.0860, 0.1320)
    map_uv_box(bm, fix_spike, uv_layer, IRON_SPIKE_UV, 0.1310, 0.2050)
    bm.to_mesh(boss_raw.data)
    bm.free()

    # Clean rear hidden mounting cylinder UVs so solo/icon views have zero wood-cut stripe
    clean_rear_sleeve_uvs(boss_raw)
    # Mark sharp creases without breaking watertight topology
    mark_sharp_by_angle(boss_raw, angle_deg=38.0)

    stats = mesh_stats(boss_raw)
    export_spiked_fbx(boss_raw)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    meta = {
        "revision": "WoodenBucklerSpikedBoss20261206-V2",
        "part_id": "spiked_iron_boss",
        "slot": "boss",
        "material_slot": "M_WoodenBuckler_Boss",
        "fbx": str(OUT_FBX),
        "blend": str(OUT_BLEND),
        "exported_mesh": stats,
        "spike_tip_x_cm": stats["bounds_max_cm"][0],
        "factory_dome_x_cm": 14.51,
        "extra_protrusion_cm": round(stats["bounds_max_cm"][0] - 14.51, 2),
    }
    OUT_META.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SPIKED_BOSS_V2_EXPORTED: {json.dumps(meta)}")

    # === 1. Transparent Solo Icon Renders (Spiked Boss + Factory Boss, full flange visible!) ===
    setup_cycles_studio(transparent=True)
    bpy.context.scene.cycles.samples = 64
    # More frontal 3/4 angle & backed off so 100% of circular flange + spike fit cleanly inside frame
    icon_cam = add_camera("IconCam", (0.44, 0.34, 0.15), (0.115, 0.0, 0.0), lens=62.0)
    render_view(icon_cam, REVIEW_DIR / "icon_raw_boss_spiked.png", 1024, 1024)

    boss_raw.hide_render = True
    factory_boss = import_fbx_single(FACTORY_BOSS_FBX, "FactoryBossRef")
    factory_boss.data.materials.clear()
    factory_boss.data.materials.append(mat)
    # Clean rear sleeve UV on the icon reference copy too so factory medallion icon is pure steel
    clean_rear_sleeve_uvs(factory_boss)
    icon_cam_fac = add_camera("IconCamFactory", (0.44, 0.28, 0.14), (0.095, 0.0, 0.0), lens=65.0)
    render_view(icon_cam_fac, REVIEW_DIR / "icon_raw_boss_factory.png", 1024, 1024)

    # === 2. Solo 4-View QA Renders of Spiked Boss ===
    bpy.context.scene.render.film_transparent = False
    bpy.context.scene.render.image_settings.color_mode = "RGB"
    bpy.context.scene.cycles.samples = 36
    factory_boss.hide_render = True
    boss_raw.hide_render = False
    solo_views = [
        ("solo_front", (0.44, 0.0, 0.0), (0.11, 0.0, 0.0), 58.0),
        ("solo_34", (0.34, 0.28, 0.12), (0.115, 0.0, 0.0), 58.0),
        ("solo_side", (0.12, 0.38, 0.02), (0.12, 0.0, 0.0), 58.0),
        ("solo_rear", (-0.32, 0.15, 0.06), (0.075, 0.0, 0.0), 58.0),
    ]
    for vname, loc, tgt, lens in solo_views:
        cam = add_camera(vname, loc, tgt, lens)
        render_view(cam, REVIEW_DIR / f"_{vname}.png", 640, 640)

    # === 3. Full Assembled Buckler 6-View QA Renders ===
    wood = import_fbx_single(WOOD_BODY_FBX, "WoodBodyRef")
    rim = import_fbx_single(RIM_FBX, "RimRef")
    grip = import_fbx_single(GRIP_STRAP_FBX, "GripStrapRef")
    for o in (wood, rim, grip):
        o.data.materials.clear()
        o.data.materials.append(mat)

    assembled_views = [
        ("asm_front", (0.95, 0.0, 0.0), (0.06, 0.0, 0.0), 52.0),
        ("asm_34", (0.76, 0.52, 0.16), (0.07, 0.0, 0.0), 52.0),
        ("asm_side", (0.07, 0.92, 0.02), (0.07, 0.0, 0.0), 52.0),
        ("asm_back", (-0.88, 0.28, 0.10), (0.02, 0.0, 0.0), 52.0),
        ("asm_closeup", (0.34, 0.32, 0.12), (0.12, 0.0, 0.0), 55.0),
    ]
    for vname, loc, tgt, lens in assembled_views:
        cam = add_camera(vname, loc, tgt, lens)
        render_view(cam, REVIEW_DIR / f"_{vname}.png", 640, 640)

    # 6th tile: Left=Factory Round Boss (+Y), Right=Spiked Boss (-Y) (camera at +X, +Y looks toward -X)
    # Wait: camera at (1.05, 0.62, 0.22) looking at (0.08, 0, 0) has +Y to the LEFT and -Y to the RIGHT? No, +X->-X looking: right is +Y, left is -Y!
    # Put Factory at -Y (-0.30, screen left) and Spiked at +Y (+0.30, screen right) so label matches left/right!
    boss_raw.location = Vector((0.0, 0.30, 0.0))
    wood.location = Vector((0.0, 0.30, 0.0))
    rim.location = Vector((0.0, 0.30, 0.0))
    grip.location = Vector((0.0, 0.30, 0.0))

    wood2 = import_fbx_single(WOOD_BODY_FBX, "WoodBodyRef2")
    rim2 = import_fbx_single(RIM_FBX, "RimRef2")
    grip2 = import_fbx_single(GRIP_STRAP_FBX, "GripStrapRef2")
    for o in (wood2, rim2, grip2):
        o.data.materials.clear()
        o.data.materials.append(mat)
        o.location = Vector((0.0, -0.30, 0.0))
    factory_boss.hide_render = False
    factory_boss.location = Vector((0.0, -0.30, 0.0))

    cam_cmp = add_camera("asm_compare", (1.10, 0.58, 0.22), (0.08, 0.0, 0.0), 46.0)
    render_view(cam_cmp, REVIEW_DIR / "_asm_compare.png", 640, 640)
    print("SPIKED_BOSS_V2_RENDERS_DONE")


if __name__ == "__main__":
    main()
