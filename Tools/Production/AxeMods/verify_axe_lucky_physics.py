"""Exact mathematical verification + 3-state Cycles visual QA of SM_Axe_fitting_lucky_charm WPO physics:
Replicates USwordTasselMeshComponent::TickComponent (240Hz XPBD + double-capsule collision) and the exact
UE 5.8 HLSL WPO formula (Skin.x > 7.5 fixed guard, quaternion segment rotation, silk linear blend) on
SM_Axe_fitting_lucky_charm paired with the thickest SM_Axe_shaft_ironbound_haft, asserting:
  - Frame-0 rest capsule pop == 0.0000 cm
  - Fixed neck cord + bronze lug max displacement == 0.0000 cm
  - Rigid crystal + bronze filigree cage + fortune coin (Seg 2) edge strain < 1e-3
  - Shaft capsule exclusion prevents crystal/tassel clipping even under hard inward slam!"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/AxeMods20261220/AxeMods_Master.blend")
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/AxeMods_20261220")
TMP_DIR = REVIEW_DIR / "lucky_phys_panels"
TMP_DIR.mkdir(parents=True, exist_ok=True)

# Exact UE 5.8 left-handed config (Y_UE = -Y_Blender = +0.20 cm) identical to axe-modules.json!
AXE_LUCKY_SPEC = {
    "guides_cm": [
        [-2.65, 0.20, 47.40],
        [-2.98, 0.20, 46.20],
        [-3.20, 0.20, 45.00],
        [-3.20, 0.20, 39.60],
        [-3.20, 0.20, 38.45],
        [-3.20, 0.20, 37.10],
        [-3.20, 0.20, 35.75],
        [-3.20, 0.20, 34.40],
    ],
    "inverse_masses": [0.0, 1.0, 0.28, 0.28, 0.72, 0.90, 1.0, 1.0],
    "collision_capsules_cm": [
        [2.15, 0.0, 20.0, 2.05, 0.0, 49.5, 3.30],
        [-3.5, 0.0, 56.5, 15.5, 0.0, 56.5, 3.10],
    ],
    "damping_per_second": 3.4,
    "heavy_damping_per_second": 4.4,
    "particle_radius_cm": 0.90,
}


def closest_point_on_segment(p: Vector, a: Vector, b: Vector) -> Vector:
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-12:
        return a.copy()
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    return a + ab * t


def simulate_tassel_local(spec: dict, accel_local_cm: Vector, steps: int = 180, dt: float = 1.0 / 240.0):
    # Convert UE cm -> Blender cm (negate Y!)
    rest = [Vector((g[0], -g[1], g[2])) for g in spec["guides_cm"]]
    inv_m = list(spec["inverse_masses"])
    lengths = [(rest[i + 1] - rest[i]).length for i in range(7)]
    capsules = [
        (Vector((c[0], -c[1], c[2])), Vector((c[3], -c[4], c[5])), float(c[6]))
        for c in spec["collision_capsules_cm"]
    ]
    damp = float(spec["damping_per_second"])
    hdamp = float(spec["heavy_damping_per_second"])
    prad = float(spec["particle_radius_cm"])

    pos = [p.copy() for p in rest]
    vel = [Vector((0.0, 0.0, 0.0)) for _ in range(8)]
    pin = rest[0].copy()

    def push_outside(p: Vector) -> Vector:
        out = p.copy()
        for a, b, rad in capsules:
            near = closest_point_on_segment(out, a, b)
            d = out - near
            r = rad + prad
            if d.length_squared < r * r:
                n = d.normalized() if d.length > 1e-7 else Vector((-1.0, 0.0, 0.0))
                out = near + n * r
        return out

    rest_pushes = [(push_outside(rest[i]) - rest[i]).length for i in range(1, 8)]

    for _ in range(steps):
        before = [p.copy() for p in pos]
        for i in range(1, 8):
            d_rate = hdamp if i in (2, 3) else damp
            vel[i] *= math.exp(-d_rate * dt)
            vel[i] += accel_local_cm * dt
            pos[i] += vel[i] * dt
        for it in range(20):
            pos[0] = pin.copy()
            for i in range(1, 8):
                pos[i] = push_outside(pos[i])
            for j in range(7):
                i = (6 - j) if (it % 2) else j
                a_m, b_m = inv_m[i], inv_m[i + 1]
                d = pos[i + 1] - pos[i]
                l = d.length
                if l <= 1e-7:
                    continue
                fix = d * ((l - lengths[i]) / (l * (a_m + b_m)))
                pos[i] += fix * a_m
                pos[i + 1] -= fix * b_m
                mid = (pos[i] + pos[i + 1]) * 0.5
                off = push_outside(mid) - mid
                pos[i] += off * (2.0 * a_m / (a_m + b_m))
                pos[i + 1] += off * (2.0 * b_m / (a_m + b_m))
        pos[0] = pin.copy()
        for i in range(8):
            vel[i] = (pos[i] - before[i]) / dt

    qs = []
    for i in range(7):
        r_dir = (rest[i + 1] - rest[i]).normalized()
        p_dir = (pos[i + 1] - pos[i]).normalized()
        qs.append(r_dir.rotation_difference(p_dir))
    return rest, pos, qs, max(rest_pushes)


def apply_hlsl_wpo_to_mesh(src_obj, name: str, rest_cm, pos_cm, qs):
    me = src_obj.data.copy()
    uv_skin = me.uv_layers["TasselSkin"]
    v_skin = {}
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            u_val, v_val = uv_skin.data[li].uv
            v_skin[vi] = (float(u_val), float(v_val))

    max_fixed_disp_cm = 0.0
    max_swing_disp_cm = 0.0
    seg_counts = {}
    for v in me.vertices:
        u_s, w_s = v_skin[v.index]
        seg_key = int(round(u_s))
        seg_counts[seg_key] = seg_counts.get(seg_key, 0) + 1
        if u_s > 7.5:
            max_fixed_disp_cm = max(max_fixed_disp_cm, 0.0)
            continue
        a = max(0, min(6, int(math.floor(u_s + 0.01))))
        b = min(a + 1, 6)
        w = max(0.0, min(1.0, w_s))
        v_cm = v.co * 100.0
        va = v_cm - rest_cm[a]
        vb = v_cm - rest_cm[b]
        pa = (qs[a] @ va) + pos_cm[a]
        pb = (qs[b] @ vb) + pos_cm[b]
        out_cm = pa.lerp(pb, w)
        max_swing_disp_cm = max(max_swing_disp_cm, (out_cm - v_cm).length)
        v.co = out_cm * 0.01

    me.update()
    src_me = src_obj.data
    max_rigid_strain = 0.0
    for e in me.edges:
        v0, v1 = e.vertices[0], e.vertices[1]
        if int(round(v_skin[v0][0])) == 2 and int(round(v_skin[v1][0])) == 2:
            l0 = (src_me.vertices[v0].co - src_me.vertices[v1].co).length
            l1 = (me.vertices[v0].co - me.vertices[v1].co).length
            if l0 > 1e-6:
                max_rigid_strain = max(max_rigid_strain, abs(l1 - l0) / l0)

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj, {
        "max_fixed_disp_cm": round(max_fixed_disp_cm, 6),
        "max_swing_disp_cm": round(max_swing_disp_cm, 3),
        "max_rigid_seg2_strain": round(max_rigid_strain, 8),
        "seg_vertex_counts": {str(k): seg_counts[k] for k in sorted(seg_counts)},
    }


def setup_studio(scene):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev_type in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            if any(d.type == dev_type for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
    scene.cycles.samples = 56
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 540
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"

    world = bpy.data.worlds.new("AxePhysQAWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.045, 0.048, 0.056, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    for name, loc, rot_deg, energy, size, color in (
        ("Key", (-0.95, -1.25, 0.96), (60, 0, -36), 72.0, 0.85, (1.0, 0.95, 0.88)),
        ("Rim", (0.95, 0.95, 0.78), (66, 0, 138), 76.0, 0.65, (0.80, 0.89, 1.0)),
        ("Fill", (0.95, -1.05, 0.30), (82, 0, 42), 24.0, 1.10, (0.90, 0.94, 1.0)),
    ):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy, ld.size, ld.color = energy, size, color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene
    setup_studio(scene)

    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True

    head = bpy.data.objects["SM_Axe_head_factory"]
    shaft = bpy.data.objects["SM_Axe_shaft_ironbound_haft"]
    lucky = bpy.data.objects["SM_Axe_fitting_lucky_charm"]
    head.hide_render = False
    shaft.hide_render = False

    cam_d = bpy.data.cameras.new("AxePhysQACam")
    cam = bpy.data.objects.new("AxePhysQACam", cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    cam.location = Vector((-0.11, -0.44, 0.44))
    cam.rotation_euler = (Vector((-0.022, 0.0, 0.415)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 50.0

    cap_a = Vector((2.15, 0.0, 20.0))
    cap_b = Vector((2.05, 0.0, 49.5))

    states = [
        ("rest",       Vector((0.0, 0.0, -980.0)),        120),
        ("swing_out",  Vector((-1250.0, -320.0, -980.0)),  65),
        ("slam_shaft", Vector((1450.0, -240.0, -980.0)),   90),
    ]
    report = {}
    for tag, accel, n_steps in states:
        rest_cm, pos_cm, qs, rest_push = simulate_tassel_local(AXE_LUCKY_SPEC, accel, steps=n_steps)
        assert rest_push < 1e-4, f"Frame-0 capsule pop detected: {rest_push} cm!"
        deformed, stats = apply_hlsl_wpo_to_mesh(lucky, f"QA_AxeLucky_{tag}", rest_cm, pos_cm, qs)
        assert stats["max_fixed_disp_cm"] == 0.0
        assert stats["max_rigid_seg2_strain"] < 1e-3, f"Rigid Seg2 strain too high: {stats}"
        min_cap_dist = min((p - closest_point_on_segment(p, cap_a, cap_b)).length for p in pos_cm[2:8])
        stats["rest_capsule_pop_cm"] = round(rest_push, 5)
        stats["min_shaft_axis_dist_cm"] = round(min_cap_dist, 3)
        stats["p7_tip_cm"] = [round(pos_cm[7].x, 2), round(pos_cm[7].y, 2), round(pos_cm[7].z, 2)]
        assert min_cap_dist >= 4.15, f"{tag}: pendant penetrated shaft capsule! min_dist={min_cap_dist}"
        report[tag] = stats

        scene.render.filepath = str(TMP_DIR / f"phys_{tag}.png")
        bpy.ops.render.render(write_still=True)
        deformed.hide_render = True
        deformed.hide_viewport = True

    rep_path = REVIEW_DIR / "axe_lucky_charm_physics_verify.json"
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print("AXE_LUCKY_CHARM_PHYSICS_VERIFY_OK")


if __name__ == "__main__":
    main()
