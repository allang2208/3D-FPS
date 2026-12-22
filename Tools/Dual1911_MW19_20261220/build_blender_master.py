"""Build editable Blender 5.1 master Dual1911_MW19_V9_R1.blend and run read-back BVHTree mesh audit."""
from pathlib import Path
from mathutils import Matrix
from mathutils.bvhtree import BVHTree
import bpy
import json
import math
import os
import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
MASTER_WORK = WORK / "Master"
SHOWCASE = MASTER_WORK / "Showcase"
LOCAL_CLIPS = WORK / "LocalClips"

ART_ROOT = Path(os.environ.get("FPS_WEAPON_ART_ROOT", "F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons"))
PROD_MASTER = ART_ROOT / HERE.name / "Master"
PROD_MASTER.mkdir(parents=True, exist_ok=True)
N9_MAPS = ART_ROOT / "NightjarN9_20261217/Game_R1/Export/Maps"
V9_MAPS = PROJECT / "SourceAssets/BareSkinV9M4_20261017/Work"
BLEND_OUT = PROD_MASTER / "Dual1911_MW19_V9_R2.blend"


def build_master():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ctx = bpy.context
    ctx.preferences.filepaths.save_version = 0
    scene = ctx.scene
    scene.name = "Dual1911_MW19_Showcase"
    tl = json.loads((MASTER_WORK / "Timeline.json").read_text(encoding="utf8"))

    scene.render.fps = 60
    scene.frame_start = 1
    scene.frame_end = tl["frames"]
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01

    mats = {}

    def surface(slot):
        label = "V9" if slot < 3 else ["T_N9_Crown", "T_N9_Chassis", "T_N9_Walnut", "T_N9_Magazine"][slot - 3]
        if label in mats:
            return mats[label]
        m = bpy.data.materials.new(label)
        m.use_nodes = True
        nt = m.node_tree
        links = nt.links
        bs = nt.nodes.get("Principled BSDF")
        folder = N9_MAPS if label != "V9" else V9_MAPS
        dx = label != "V9"
        src = [label + "_" + role + ".png" for role in ("BaseColor", "NormalDX", "ORM")] if dx else ["T_M4SkinV9_Colour.png", "normal_gl16.png", "T_M4SkinV9_Masks.png"]
        layers = []
        for i, fname in enumerate(src):
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.location = (-1100, 440 - 380 * i)
            tex.image = bpy.data.images.load(str(folder / fname), check_existing=True)
            tex.image.colorspace_settings.name = "sRGB" if i == 0 else "Non-Color"
            tex.image.pack()
            tex.image.filepath = "//Textures/" + fname
            layers.append(tex.outputs[0])
        color = layers[0]
        if label == "V9":
            mix_n = nt.nodes.new("ShaderNodeMix")
            mix_n.data_type = "RGBA"
            mix_n.blend_type = "MULTIPLY"
            mix_n.inputs["Factor"].default_value = 1.0
            mix_n.inputs[7].default_value = (0.57, 0.525, 0.501, 1.0)
            links.new(color, mix_n.inputs[6])
            color = mix_n.outputs[2]
        links.new(color, bs.inputs["Base Color"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        n_sock = layers[1]
        if dx:
            flip = nt.nodes.new("ShaderNodeVectorMath")
            flip.operation = "MULTIPLY_ADD"
            links.new(n_sock, flip.inputs[0])
            flip.inputs[1].default_value = (1.0, -1.0, 1.0)
            flip.inputs[2].default_value = (0.0, 1.0, 0.0)
            n_sock = flip.outputs[0]
        links.new(n_sock, nm.inputs["Color"])
        links.new(nm.outputs[0], bs.inputs["Normal"])
        arm = nt.nodes.new("ShaderNodeSeparateColor")
        links.new(layers[2], arm.inputs[0])
        links.new(arm.outputs[1], bs.inputs["Roughness"])
        if label != "V9":
            links.new(arm.outputs[2], bs.inputs["Metallic"])
        mats[label] = m
        return m

    def make_action(obj, label, bind=True):
        a = bpy.data.actions.new(label)
        a.use_fake_user = True
        slot = a.slots.new(id_type="OBJECT", name=obj.name)
        if bind:
            ad = obj.animation_data or obj.animation_data_create()
            ad.action = a
            ad.action_slot = slot
        return a.layers.new("60 Hz").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)

    def add_curve(bag, path, axis, x, y, step=False):
        f = bag.fcurves.new(path, index=axis)
        pts = f.keyframe_points
        pts.add(len(x))
        pts.foreach_set("co", np.stack([x, y], 1).astype("f4").ravel())
        for p in pts:
            p.interpolation = "CONSTANT" if step else "LINEAR"
        f.update()

    def write_xform(bag, obj, times, values):
        obj.rotation_mode = "QUATERNION"
        for j, y in enumerate(values.T):
            if abs(y - (1.0 if j == 3 else 0.0)).max() < 1e-6:
                continue
            u = [0, len(y) - 1] if np.ptp(y) < 1e-7 else slice(None)
            key = "location" if j < 3 else "rotation_quaternion"
            path = key if isinstance(obj, bpy.types.Object) else obj.path_from_id(key)
            add_curve(bag, path, j if j < 3 else j - 3, times[u], y[u])

    rigs = {}
    for side in ("r", "l"):
        mesh_d = np.load(WORK / f"N{side}_mesh.npz")
        names = mesh_d["names"].tolist()
        label = f"Dual1911_{side.upper()}"
        arm = bpy.data.armatures.new(label)
        rig = bpy.data.objects.new(label, arm)
        scene.collection.objects.link(rig)
        ctx.view_layer.objects.active = rig
        rig.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        eb = []
        for n, r_m in zip(names, mesh_d["rest"]):
            bone = arm.edit_bones.new(n)
            bone.head = (0, 0, 0)
            bone.tail = (0, 1, 0)
            bone.matrix = Matrix(r_m.tolist())
            bone.length = 2.0
            eb.append(bone)
        for i, j in enumerate(mesh_d["parents"]):
            if j >= 0:
                eb[i].parent = eb[j]
        bpy.ops.object.mode_set(mode="OBJECT")
        arm.display_type = "STICK"
        rig.select_set(False)

        m = bpy.data.meshes.new(label + "_Mesh")
        m.from_pydata(mesh_d["points"].tolist(), [], mesh_d["tri"].tolist())
        m.update()
        m.uv_layers.new(name="UVMap").data.foreach_set("uv", np.ascontiguousarray(mesh_d["uv"], "f4").ravel())
        m.polygons.foreach_set("use_smooth", np.ones(len(mesh_d["tri"]), bool))
        m.set_sharp_from_angle(angle=0.78)
        ob = bpy.data.objects.new(label + "_V9_1911", m)
        scene.collection.objects.link(ob)
        slots, imp = np.unique(mesh_d["mat"], return_inverse=True)
        for sl in slots:
            ob.data.materials.append(surface(int(sl)))
        ob.data.polygons.foreach_set("material_index", np.ascontiguousarray(imp, "i4").ravel())
        ob.parent = rig
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = rig
        for i, wcol in enumerate(mesh_d["w"].T):
            ids = np.where(wcol > 1e-5)[0]
            if not len(ids):
                continue
            vg = ob.vertex_groups.new(name=names[i])
            if wcol[ids].min() > 0.99999:
                vg.add(ids.tolist(), 1.0, "REPLACE")
            else:
                for z in ids:
                    vg.add([int(z)], float(wcol[z]), "REPLACE")

        # Write Showcase active action
        bag = make_action(rig, f"{label}_Showcase", bind=True)
        vals = np.load(SHOWCASE / f"{side}_local.npy")
        t_arr = np.arange(1, len(vals) + 1, dtype="f4")
        for i, n in enumerate(names):
            write_xform(bag, rig.pose.bones[n], t_arr, vals[:, i])

        props = np.load(SHOWCASE / f"props_{side}.npz")
        # Hide WPN_Bullet when empty & hide Magazine/Follower/Bullet during offscreen reload swap
        for bname, mask_arr in [("WPN_Bullet", (~props["empty"]) & props["mag_vis"]),
                                ("WPN_SOCKET_Magazine", props["mag_vis"]),
                                ("WPN_Follower", props["mag_vis"])]:
            if bname in rig.pose.bones:
                pb = rig.pose.bones[bname].path_from_id("scale")
                sc = np.where(mask_arr, 1.0, 1e-5).astype("f4")
                for ax in range(3):
                    add_curve(bag, pb, ax, t_arr, sc, step=True)

        # Also store all 24 standalone clip Actions inside the same master .blend for clean downstream UE export!
        for cname in tl["clips"]:
            cd = np.load(LOCAL_CLIPS / f"{cname}.npz")
            cvals = cd[side]
            ct = np.arange(1, len(cvals) + 1, dtype="f4")
            cbag = make_action(rig, f"A_Dual1911_{side.upper()}_{cname}", bind=False)
            for i, n in enumerate(names):
                write_xform(cbag, rig.pose.bones[n], ct, cvals[:, i])
        rigs[side] = (rig, ob)

    # Camera
    cam_d = bpy.data.cameras.new("Camera")
    cam_d.lens_unit = "FOV"
    cam_d.angle = math.radians(74.0)
    cam_d.clip_start = 2.0
    cam_d.clip_end = 500.0
    cam_ob = bpy.data.objects.new("Camera", cam_d)
    scene.collection.objects.link(cam_ob)
    scene.camera = cam_ob
    c_vals = np.load(SHOWCASE / "CameraKeys.npy")
    c_t = np.arange(1, len(c_vals) + 1, dtype="f4")
    cbag = make_action(cam_ob, "Camera_Showcase", bind=True)
    write_xform(cbag, cam_ob, c_t, c_vals)

    # Embed mixed 48 kHz WAV in VSE (Blender 5.1 uses seq.strips)
    seq = scene.sequence_editor_create()
    snd_p = SHOWCASE / "Sound.wav"
    if snd_p.exists():
        strips = getattr(seq, "strips", None) or getattr(seq, "sequences", None)
        if strips is not None:
            st = strips.new_sound("Mix48k", str(snd_p), 1, 1)
            st.sound.pack()

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT), compress=True)
    print(f"Saved editable master: {BLEND_OUT} ({BLEND_OUT.stat().st_size / 1048576:.2f} MB)")


def audit_readback():
    """Re-open saved .blend from disk and run true BVHTree triangle-vs-triangle overlap check on key poses."""
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_OUT))
    ctx = bpy.context
    scene = ctx.scene
    tl = json.loads((MASTER_WORK / "Timeline.json").read_text(encoding="utf8"))
    by_key = {}
    for m in tl["marks"]:
        by_key.setdefault(m["key"], []).append(m)

    ob_r = bpy.data.objects["Dual1911_R_V9_1911"]
    ob_l = bpy.data.objects["Dual1911_L_V9_1911"]

    def split_bvh(ob, depsgraph):
        eo = ob.evaluated_get(depsgraph)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        mw = eo.matrix_world
        verts = [mw @ v.co for v in me.vertices]
        hand_tris, gun_tris = [], []
        for lt in me.loop_triangles:
            mat_name = eo.material_slots[lt.material_index].material.name
            tri = (lt.vertices[0], lt.vertices[1], lt.vertices[2])
            if mat_name == "V9":
                hand_tris.append(tri)
            else:
                gun_tris.append(tri)
        b_hand = BVHTree.FromPolygons(verts, hand_tris)
        b_gun = BVHTree.FromPolygons(verts, gun_tris)
        eo.to_mesh_clear()
        return b_hand, b_gun, len(hand_tris), len(gun_tris)

    check_frames = [
        ("draw_first_rack", by_key["draw_first"][0]["start"] + 46),
        ("idle", by_key["idle"][0]["start"] + 25),
        ("fire_r_peak", by_key["fire_combo"][0]["start"] + 15),
        ("fire_l_peak", by_key["fire_combo"][0]["start"] + 49),
        ("reload_emp_drop", by_key["reload_empty"][0]["start"] + 22),
        ("reload_emp_release", by_key["reload_empty"][0]["start"] + 154),
        ("sprint_r_up", by_key["sprint_loop"][0]["start"] + 10),
        ("super_sprint_r_up", by_key["super_sprint_loop"][0]["start"] + 10),
        ("inspect_a", by_key["inspect"][0]["start"] + 70),
        ("inspect_b", by_key["inspect"][0]["start"] + 160),
        ("melee1", by_key["melee"][0]["start"] + 12),
        ("melee2", by_key["melee2"][0]["start"] + 12),
    ]

    report = []
    for label, f0 in check_frames:
        scene.frame_set(int(f0) + 1)
        dg = ctx.evaluated_depsgraph_get()
        hr, gr, nh, ng = split_bvh(ob_r, dg)
        hl, gl, _, _ = split_bvh(ob_l, dg)
        gun_vs_gun = len(gr.overlap(gl))
        hand_vs_hand = len(hr.overlap(hl))
        handR_vs_gunL = len(hr.overlap(gl))
        handL_vs_gunR = len(hl.overlap(gr))
        # Soft-tissue grip contact pair count (measured relative to approved idle baseline!)
        handR_vs_gunR = len(hr.overlap(gr))
        handL_vs_gunL = len(hl.overlap(gl))
        row = dict(
            label=label,
            frame=int(f0),
            gun_vs_gun=gun_vs_gun,
            hand_vs_hand=hand_vs_hand,
            handR_vs_gunL=handR_vs_gunL,
            handL_vs_gunR=handL_vs_gunR,
            grip_contact_R=handR_vs_gunR,
            grip_contact_L=handL_vs_gunL,
        )
        report.append(row)
        print(f"  BVH {label:20s} [f{f0:4d}]: gun-gun={gun_vs_gun:4d} hand-hand={hand_vs_hand:4d} hR-gL={handR_vs_gunL:4d} hL-gR={handL_vs_gunR:4d} | grip_tris(R,L)=({handR_vs_gunR},{handL_vs_gunL})")

    (WORK / "qa_mesh_audit.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(f"Saved BVHTree read-back audit: {WORK / 'qa_mesh_audit.json'}")


if __name__ == "__main__":
    build_master()
    audit_readback()
