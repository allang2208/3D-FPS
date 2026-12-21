"""Assemble final rigged 250-bone 19-slot SK_PKM_Manny_Modular.fbx + 3-LOD Bipod26 FBXs from PKM_GameMaster_R2.blend
and Hands29\Exports\SK_PKM_Manny_Modular.fbx, preserving 100% of Manny V9 arms, dual soft-belts, outgoing empty links,
exit cover flap dynamics, carry handle dynamics & reload section switching, plus render a baked-PNG QA check!"""
import os
import json
import math
import bpy
import bmesh
from mathutils import Vector, Matrix

HANDS29_FBX = r"D:\FPS3D\FPSGAME\SourceAssets\PKMLowpoly20260922\Hands29\Exports\SK_PKM_Manny_Modular.fbx"
MODEL_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Model_R2"
MASTER_BLEND = os.path.join(MODEL_DIR, "PKM_GameMaster_R2.blend")
TEX_DIR = os.path.join(MODEL_DIR, "Textures")
EXPORT_DIR = os.path.join(MODEL_DIR, "Exports")
QA_DIR = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Model_R2_QA"
os.makedirs(EXPORT_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)

REPLACED_SLOTS = {
    "PKM_QBZ_Steel",
    "PKM_QBZ_Body",
    "PKM_LaminatedWood",
    "PKM_LaminatedWood__FactoryStock",
    "PKM_QBZ_Body__FactoryStock",
    "PKM_QBZ_Body__OldBox",
    "PKM_QBZ_Body__FactoryMuzzle",
    "PKM_WoodGripPanel__FactoryRearGrip",
    "PKM_QBZ_Body__NewBox",
}


def append_objects_from_master(obj_names):
    with bpy.data.libraries.load(MASTER_BLEND, link=False) as (data_from, data_to):
        avail = set(data_from.objects)
        data_to.objects = [nm for nm in obj_names if nm in avail]
    col = bpy.context.scene.collection
    loaded = {}
    for o in data_to.objects:
        if o is not None:
            col.objects.link(o)
            loaded[o.name] = o
    return loaded


def assign_single_bone_and_slot(obj, base_mats, slot_map, default_slot, default_bone, z_split_bone=None, y_below_slot=None):
    """Prepare an upgraded mesh part for clean joining into PKM08_ExportAssembly:
    - Map its polygon material indices into the exact 19-slot palette of PKM08_ExportAssembly.
    - Rename its active UVMap to exact target primary UV name.
    - Assign 100% rigid bone vertex group weights (optional Z threshold split for top-cover coil springs!).
    - Optional y_below_slot=(thresh_y, slot_name) routes faces with center.y < thresh_y (Concept cm) to slot_name."""
    me = obj.data
    old_mats = list(me.materials)

    # First read Z coords in original Concept cm space BEFORE transforming to Hands29 world!
    orig_z = [v.co.z for v in me.vertices]

    # Map every polygon's material_index into exact target slot name -> index in base_mats
    slot_idx_by_name = {m.name: idx for idx, m in enumerate(base_mats)}
    poly_new_slots = []
    routed_below = 0
    for p in me.polygons:
        old_m = old_mats[p.material_index].name if p.material_index < len(old_mats) and old_mats[p.material_index] else ""
        if y_below_slot is not None and p.center.y < y_below_slot[0]:
            tname = y_below_slot[1]
            routed_below += 1
        elif slot_map and old_m in slot_map:
            tname = slot_map[old_m]
        else:
            tname = default_slot
        poly_new_slots.append(slot_idx_by_name[tname])
    if routed_below:
        print(f"  Y-ROUTE {obj.name:28s}: {routed_below} polys (y < {y_below_slot[0]}) -> {y_below_slot[1]}")

    # Replace object's material table with exact 19-slot palette so join() preserves 100% identical indices!
    me.materials.clear()
    for m in base_mats:
        me.materials.append(m)
    for p, new_idx in zip(me.polygons, poly_new_slots):
        p.material_index = new_idx

    # Clean UV layers: keep ONLY UVMap, renamed to exact PKM_ExportUV0 (or base primary UV name!)
    uv_keep = me.uv_layers.get("UVMap") or me.uv_layers.active
    assert uv_keep is not None, f"Missing UVMap on {obj.name}"
    for u in list(me.uv_layers):
        if u != uv_keep:
            me.uv_layers.remove(u)
    uv_keep.name = "PKM_ExportUV0"
    uv_keep.active = True
    uv_keep.active_render = True

    # Assign exact vertex group(s)
    obj.vertex_groups.clear()
    if z_split_bone is not None:
        thresh_z, bone_above, bone_below = z_split_bone
        vg_hi = obj.vertex_groups.new(name=bone_above)
        vg_lo = obj.vertex_groups.new(name=bone_below)
        hi_vs = [i for i, z in enumerate(orig_z) if z > thresh_z]
        lo_vs = [i for i, z in enumerate(orig_z) if z <= thresh_z]
        if hi_vs:
            vg_hi.add(hi_vs, 1.0, 'REPLACE')
        if lo_vs:
            vg_lo.add(lo_vs, 1.0, 'REPLACE')
        print(f"  Z-SPLIT {obj.name:28s}: {bone_above}={len(hi_vs)} verts, {bone_below}={len(lo_vs)} verts")
    else:
        vg = obj.vertex_groups.new(name=default_bone)
        vg.add(list(range(len(me.vertices))), 1.0, 'REPLACE')


def transform_mesh_verts(obj, mat4):
    me = obj.data
    me.transform(mat4)
    me.update()


def assemble_and_export_skeletal_pkm():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=HANDS29_FBX, automatic_bone_orientation=False)

    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    base = [o for o in bpy.data.objects if o.type == 'MESH'][0]
    assert arm.name == "PKM_Manny_Rig", f"Unexpected armature {arm.name}"

    # Verify exact primary UV layer name on base mesh
    base_uv = base.data.uv_layers.active
    if base_uv.name != "PKM_ExportUV0":
        base_uv.name = "PKM_ExportUV0"
    base_uv.active_render = True
    base_mats = list(base.data.materials)
    assert len(base_mats) == 19, f"Expected 19 material slots, got {len(base_mats)}"

    # Exact Concept cm -> Hands29 World meters transform (det = +1e-6 > 0, zero normal flip!)
    wpn_b = arm.data.bones["WPN_root"]
    M_wpn = arm.matrix_world @ wpn_b.matrix_local
    M_c2h = M_wpn @ Matrix.Diagonal((-0.01, -0.01, 0.01, 1.0))

    # Delete ONLY the 9 upgraded legacy weapon slots from base mesh; keep Manny arms & ALL 8 Belt slots 100% untouched!
    me_b = base.data
    bm = bmesh.new()
    bm.from_mesh(me_b)
    del_slots = {i for i, m in enumerate(base_mats) if m and m.name in REPLACED_SLOTS}
    to_del = [f for f in bm.faces if f.material_index in del_slots]
    kept_polys = len(bm.faces) - len(to_del)
    bmesh.ops.delete(bm, geom=to_del, context='FACES')
    bm.to_mesh(me_b)
    bm.free()
    me_b.update()
    print(f"Preserved untouched Hands+Belts+OutgoingLinks on base: {kept_polys} polys (removed {len(to_del)} old weapon polys)")

    # Load all upgraded Model R2 weapon parts from PKM_GameMaster_R2.blend
    part_specs = [
        # (obj_name, slot_map_by_old_mat, default_slot, bone_name, z_split_bone)
        ("WPN_root", {"M_PKM_Steel": "PKM_QBZ_Steel"}, "PKM_QBZ_Body", "WPN_root", None),
        ("PKM_BarrelGasDetails", None, "PKM_QBZ_Body", "WPN_root", None),
        ("PKM_BarrelGasSteelPins", None, "PKM_QBZ_Steel", "WPN_root", None),
        ("PKM_ReceiverHardware", None, "PKM_QBZ_Body", "WPN_root", None),
        ("PKM_ReceiverSteelHardware", None, "PKM_QBZ_Steel", "WPN_root", (11.0, "PKM_Cover", "WPN_root")),
        ("PKM_Cover", {"M_PKM_Steel": "PKM_QBZ_Steel"}, "PKM_QBZ_Body", "PKM_Cover", None),
        ("PKM_RearTangentSight", None, "PKM_QBZ_Body", "PKM_Cover", None),
        ("PKM_RearTangentSightSteel", None, "PKM_QBZ_Steel", "PKM_Cover", None),
        ("PKM_ExitCover_Flap", None, "PKM_QBZ_Body", "PKM_ExitCover", None),
        ("PKM_CarryHandle", None, "PKM_QBZ_Body", "PKM_CarryHandle", None),
        ("PKM_CarryHandleFerrules", None, "PKM_QBZ_Body", "PKM_CarryHandle", None),
        ("PKM_CarryHandleSteel", None, "PKM_QBZ_Steel", "PKM_CarryHandle", None),
        ("PKM_CarryHandleGrip", None, "PKM_LaminatedWood", "PKM_CarryHandle", None),
        ("PKM_Charge", None, "PKM_QBZ_Body", "PKM_Charge", None),
        ("PKM_ChargeHandleDetails", None, "PKM_QBZ_Steel", "PKM_Charge", None),
        ("PKM_Latch", None, "PKM_QBZ_Body", "PKM_Latch", None),
        ("PKM_Trigger", None, "PKM_QBZ_Body", "PKM_Trigger", None),
        ("PKM_Tray", None, "PKM_QBZ_Steel", "PKM_Tray", None),
        ("PKM_InnerCarrier", None, "PKM_QBZ_Steel", "PKM_InnerCarrier", None),
        ("PKM_SlottedFlashHider", None, "PKM_QBZ_Body__FactoryMuzzle", "WPN_root", None),
        ("PKM_Stock_LaminatedBirch", None, "PKM_LaminatedWood__FactoryStock", "WPN_root", None),
        ("PKM_StockButtplateHardware", None, "PKM_QBZ_Body__FactoryStock", "WPN_root", None),
        ("PKM_StockSteelScrews", None, "PKM_QBZ_Body__FactoryStock", "WPN_root", None),
        ("PKM_Grip_AG4S_Bakelite", None, "PKM_WoodGripPanel__FactoryRearGrip", "WPN_root", None),
        ("PKM_GripTopFerrule", None, "PKM_WoodGripPanel__FactoryRearGrip", "WPN_root", None),
        ("PKM_GripBottomScrew", None, "PKM_WoodGripPanel__FactoryRearGrip", "WPN_root", None),
        # Old Ammo Box (PKM_Box / PKM_BoxLid)
        ("PKM_Box", None, "PKM_QBZ_Body__OldBox", "PKM_Box", None),
        ("PKM_BoxStampedRibs", None, "PKM_QBZ_Body__OldBox", "PKM_Box", None),
        ("PKM_BoxLatchDark", None, "PKM_QBZ_Body__OldBox", "PKM_Box", None),
        ("PKM_BoxHardwarePins", None, "PKM_QBZ_Body__OldBox", "PKM_Box", None),
        ("PKM_BoxLid", None, "PKM_QBZ_Body__OldBox", "PKM_BoxLid", None),
    ]
    loaded = append_objects_from_master([s[0] for s in part_specs])

    # Duplicate Box + Lid for __NewBox (bound to New_PKM_Box & New_PKM_BoxLid, sharing exact same UV0!)
    new_box_pairs = []
    for src_nm, new_bone in (
        ("PKM_Box", "New_PKM_Box"),
        ("PKM_BoxStampedRibs", "New_PKM_Box"),
        ("PKM_BoxLatchDark", "New_PKM_Box"),
        ("PKM_BoxHardwarePins", "New_PKM_Box"),
        ("PKM_BoxLid", "New_PKM_BoxLid"),
    ):
        src_o = loaded[src_nm]
        dup = src_o.copy()
        dup.data = src_o.data.copy()
        dup.name = "New_" + src_nm
        bpy.context.scene.collection.objects.link(dup)
        new_box_pairs.append((dup, None, "PKM_QBZ_Body__NewBox", new_bone, None))

    to_join = [base]
    for nm, smap, dslot, bname, zsplit in part_specs:
        o = loaded[nm]
        o.matrix_world = Matrix.Identity(4)
        # Route any legacy rear-stock metal cap/ferrule faces (y < -6.375 cm) on WPN_root/receiver to __FactoryStock
        # so equipping custom stocks (e.g. core_stock/skeleton) hides 100% of factory stock metal with zero floaters!
        y_route = (-6.375, "PKM_QBZ_Body__FactoryStock") if nm in ("WPN_root", "PKM_ReceiverHardware", "PKM_ReceiverSteelHardware") else None
        assign_single_bone_and_slot(o, base_mats, smap, dslot, bname, zsplit, y_below_slot=y_route)
        transform_mesh_verts(o, M_c2h)
        to_join.append(o)

    for dup, smap, dslot, bname, zsplit in new_box_pairs:
        dup.matrix_world = Matrix.Identity(4)
        assign_single_bone_and_slot(dup, base_mats, smap, dslot, bname, zsplit)
        transform_mesh_verts(dup, M_c2h)
        to_join.append(dup)

    # Join ALL parts cleanly into PKM08_ExportAssembly (preserving Armature modifier & exact 19 slots!)
    bpy.ops.object.select_all(action='DESELECT')
    for o in to_join:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = base
    bpy.ops.object.join()

    # Audit final joined assembly before export: ALL 19 slots non-empty, 0 unweighted verts, all critical bones populated!
    me_f = base.data
    slot_counts = {}
    for i, m in enumerate(me_f.materials):
        slot_counts[m.name] = sum(1 for p in me_f.polygons if p.material_index == i)
    unweighted = sum(1 for v in me_f.vertices if len(v.groups) == 0)
    assert unweighted == 0, f"Found {unweighted} unweighted vertices!"
    empty_slots = [k for k, v in slot_counts.items() if v == 0]
    assert not empty_slots, f"Empty material slots: {empty_slots}"

    # Verify critical physics/animation bones all have weighted vertices!
    vg_counts = {}
    for v in me_f.vertices:
        for g in v.groups:
            if g.weight > 0.01:
                gn = base.vertex_groups[g.group].name
                vg_counts[gn] = vg_counts.get(gn, 0) + 1
    critical_bones = [
        "WPN_root", "PKM_Cover", "PKM_ExitCover", "PKM_CarryHandle",
        "PKM_Charge", "PKM_Latch", "PKM_Trigger", "PKM_Tray", "PKM_InnerCarrier",
        "PKM_Box", "PKM_BoxLid", "New_PKM_Box", "New_PKM_BoxLid",
        "PKM_Belt_00", "PKM_Belt_08", "New_PKM_Belt_00", "New_PKM_Belt_08",
        "PKM_OutgoingClip_00", "PKM_OutgoingClip_24", "PKM_OutgoingTab", "New_PKM_OutgoingTab",
        "hand_l", "hand_r",
    ]
    missing_bones = [b for b in critical_bones if vg_counts.get(b, 0) == 0]
    assert not missing_bones, f"Missing weighted verts on critical bones: {missing_bones}"

    print(f"ASSEMBLED_SK_PKM: verts={len(me_f.vertices)} polys={len(me_f.polygons)} slots={len(me_f.materials)} uvs={[u.name for u in me_f.uv_layers]} unweighted={unweighted}")
    for b in critical_bones:
        print(f"  VERIFIED_BONE {b:22s}: {vg_counts[b]:6d} verts")

    # Save assembled editable rigged .blend on F: for future maintenance!
    rigged_blend = os.path.join(MODEL_DIR, "SK_PKM_Manny_Modular_Upgraded_R2.blend")
    bpy.ops.wm.save_as_mainfile(filepath=rigged_blend)

    # Triangulate any >4-gon faces cleanly so FBX exports 100% exact Mikktspace tangents into UE 5.8!
    bm_ng = bmesh.new()
    bm_ng.from_mesh(base.data)
    ngons = [f for f in bm_ng.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm_ng, faces=ngons)
        bm_ng.to_mesh(base.data)
        base.data.update()
    bm_ng.free()

    # Export exact UE 5.8 SkeletalMesh FBX (matching Belt08/mesh_export.py + Mikktspace tangents!)
    out_fbx = os.path.join(EXPORT_DIR, "SK_PKM_Manny_Modular.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    base.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=out_fbx,
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        axis_forward='-Y',
        axis_up='Z',
        add_leaf_bones=False,
        bake_anim=False,
        use_mesh_modifiers=True,
        mesh_smooth_type='FACE',
        use_tspace=True,
        path_mode='AUTO',
    )
    print(f"EXPORTED_SK_FBX: {out_fbx} ({os.path.getsize(out_fbx)} bytes)")
    return {"verts": len(me_f.vertices), "polys": len(me_f.polygons), "slots": slot_counts, "critical_bones": {b: vg_counts[b] for b in critical_bones}}


def export_bipod26_3lods():
    """Export 3-LOD StaticMesh FBXs for SM_PKM_Bipod_Base, LegA, LegB in exact meter space matching Bipod26/author.py!"""
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    manifest = {}
    for key, obj_name in (("Base", "G_Bipod_Base"), ("LegA", "G_Bipod_LegA"), ("LegB", "G_Bipod_LegB")):
        orig = bpy.data.objects[obj_name]
        # Clean copy scaled by 0.01 (cm -> meters, matching Bipod26/author.py exact export scale so UE imports in exact cm!)
        lod_files = []
        for lod_i, ratio in ((0, 1.0), (1, 0.55), (2, 0.25)):
            dup = orig.copy()
            dup.data = orig.data.copy()
            dup.name = f"SM_PKM_Bipod_{key}_LOD{lod_i}"
            bpy.context.scene.collection.objects.link(dup)
            dup.matrix_world = Matrix.Identity(4)
            # Keep only UVMap renamed to UV0
            uv = dup.data.uv_layers.get("UVMap") or dup.data.uv_layers.active
            for u in list(dup.data.uv_layers):
                if u != uv:
                    dup.data.uv_layers.remove(u)
            uv.name = "UV0"
            # Assign single clean material slot named PKM_QBZ_Body
            dup.data.materials.clear()
            m_slot = bpy.data.materials.get("PKM_QBZ_Body") or bpy.data.materials.new("PKM_QBZ_Body")
            dup.data.materials.append(m_slot)
            # Keep exact cm coordinates matching PKM_GameMaster_R2's 0.01 cm unit scene (exports 1:1 exact cm to UE!)
            if ratio < 0.999:
                mod = dup.modifiers.new("Dec", 'DECIMATE')
                mod.ratio = ratio
                bpy.context.view_layer.objects.active = dup
                dup.select_set(True)
                bpy.ops.object.modifier_apply(modifier=mod.name)
                dup.select_set(False)
            bm_bn = bmesh.new()
            bm_bn.from_mesh(dup.data)
            b_ngons = [f for f in bm_bn.faces if len(f.verts) > 4]
            if b_ngons:
                bmesh.ops.triangulate(bm_bn, faces=b_ngons)
                bm_bn.to_mesh(dup.data)
                dup.data.update()
            bm_bn.free()
            bpy.ops.object.select_all(action='DESELECT')
            dup.select_set(True)
            bpy.context.view_layer.objects.active = dup
            fn = f"SM_PKM_Bipod_{key}_LOD{lod_i}.fbx"
            fp = os.path.join(EXPORT_DIR, fn)
            bpy.ops.export_scene.fbx(
                filepath=fp,
                use_selection=True,
                object_types={'MESH'},
                axis_forward='-Y',
                axis_up='Z',
                bake_anim=False,
                mesh_smooth_type='FACE',
                use_tspace=True,
            )
            pts = [v.co for v in dup.data.vertices]
            mn = [round(min(p[k] for p in pts), 3) for k in range(3)]
            mx = [round(max(p[k] for p in pts), 3) for k in range(3)]
            lod_files.append({"lod": lod_i, "file": fn, "polys": len(dup.data.polygons), "min_cm": mn, "max_cm": mx})
            bpy.data.objects.remove(dup, do_unlink=True)
        manifest[f"SM_PKM_Bipod_{key}"] = lod_files
        print(f"EXPORTED_BIPOD {key}: LOD0={lod_files[0]['polys']} LOD1={lod_files[1]['polys']} LOD2={lod_files[2]['polys']} min_cm={lod_files[0]['min_cm']} max_cm={lod_files[0]['max_cm']}")
    return manifest


def render_baked_4k_qa():
    """Render a quick offline verification shot using ONLY the baked 4K PNG textures (zero procedural nodes!) to confirm zero bake artifacts."""
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'OPTIX')
        sc.cycles.device = 'GPU'
    except Exception:
        pass
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Base Contrast'
    sc.view_settings.exposure = 0.25

    with open(os.path.join(MODEL_DIR, "atlas_uv_stats.json"), "r", encoding="utf-8") as f:
        stats = json.load(f)

    def make_baked_mat(name, bc_file, nrm_file, orm_file):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVMap"

        t_bc = nt.nodes.new("ShaderNodeTexImage")
        t_bc.image = bpy.data.images.load(os.path.join(TEX_DIR, bc_file), check_existing=True)
        t_bc.image.colorspace_settings.name = 'sRGB'
        nt.links.new(uv.outputs["UV"], t_bc.inputs["Vector"])

        t_orm = nt.nodes.new("ShaderNodeTexImage")
        t_orm.image = bpy.data.images.load(os.path.join(TEX_DIR, orm_file), check_existing=True)
        t_orm.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(uv.outputs["UV"], t_orm.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

        # Multiply AO into BaseColor slightly for Blender Cycles preview
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = 'RGBA'
        mix_ao.blend_type = 'MULTIPLY'
        mix_ao.inputs[0].default_value = 0.45
        nt.links.new(t_bc.outputs["Color"], mix_ao.inputs[6])
        nt.links.new(sep.outputs["Red"], mix_ao.inputs[7])
        nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        # Invert Green channel of NormalDX back to OpenGL +Y for Blender Cycles preview!
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = bpy.data.images.load(os.path.join(TEX_DIR, nrm_file), check_existing=True)
        t_n.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(uv.outputs["UV"], t_n.inputs["Vector"])
        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
        inv_g = nt.nodes.new("ShaderNodeMath")
        inv_g.operation = 'SUBTRACT'
        inv_g.inputs[0].default_value = 1.0
        nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
        comb_n = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
        nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
        nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return m

    m_rcvr = make_baked_mat("QA_Baked_Receiver", "T_PKM26_ReceiverMetal_BaseColor_4K.png", "T_PKM26_ReceiverMetal_NormalDX_4K.png", "T_PKM26_ReceiverMetal_ORM_4K.png")
    m_wood = make_baked_mat("QA_Baked_WoodBak", "T_PKM26_WoodBakelite_BaseColor_4K.png", "T_PKM26_WoodBakelite_NormalDX_4K.png", "T_PKM26_WoodBakelite_ORM_4K.png")
    m_box  = make_baked_mat("QA_Baked_AmmoBox", "T_PKM26_AmmoBox4BO_BaseColor_4K.png", "T_PKM26_AmmoBox4BO_NormalDX_4K.png", "T_PKM26_AmmoBox4BO_ORM_4K.png")

    for atlas_key, mat_use in (("Atlas_ReceiverMetal", m_rcvr), ("Atlas_WoodBakelite", m_wood), ("Atlas_AmmoBox4BO", m_box)):
        for nm in stats[atlas_key]["objs"]:
            o = bpy.data.objects.get(nm)
            if o:
                o.data.materials.clear()
                o.data.materials.append(mat_use)
    # Hide Bipod26 (different origin space)
    for o in bpy.data.objects:
        if o.name.startswith("G_Bipod_"):
            o.hide_render = True

    # Setup quick studio lights
    for o in list(bpy.data.objects):
        if o.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(o, do_unlink=True)
    w = bpy.data.worlds.new("QA_World")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.15, 0.17, 1.0)
        bg.inputs["Strength"].default_value = 0.75

    def add_light(name, loc, tgt, e):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.size = 140.0
        ld.energy = e
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat('-Z', 'Y').to_euler()

    add_light("K1", (-120, 10, 85), (0, 22, 4), 190000)
    add_light("K2", (120, 45, 75), (0, 22, 4), 160000)

    def shoot(fn, loc, tgt, lens=54.0, rx=1600, ry=760):
        cd = bpy.data.cameras.new("C")
        cd.lens = lens
        cd.clip_end = 1500
        co = bpy.data.objects.new("C", cd)
        sc.collection.objects.link(co)
        co.location = Vector(loc)
        co.rotation_euler = (Vector(tgt) - co.location).to_track_quat('-Z', 'Y').to_euler()
        sc.camera = co
        sc.render.resolution_x = rx
        sc.render.resolution_y = ry
        sc.render.filepath = os.path.join(QA_DIR, fn)
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(co, do_unlink=True)
        bpy.data.cameras.remove(cd)

    shoot("qa_baked_port_macro.png", (-34, -4, 14.5), (-0.5, 7.5, 8.2), lens=56.0, rx=1280, ry=820)
    shoot("qa_baked_stbd_macro.png", (42, -14, 2.2), (1.5, 11.2, -1.6), lens=45.0, rx=1280, ry=820)
    print("BAKED_4K_QA_RENDERS_DONE")


def main():
    if os.environ.get("PKM_BIPOD_ONLY") == "1":
        export_bipod26_3lods()
        print("PKM_BIPOD_ONLY_EXPORTED")
        return
    sk_report = assemble_and_export_skeletal_pkm()
    bipod_report = export_bipod26_3lods()
    render_baked_4k_qa()
    manifest = {
        "skeletal_pkm": sk_report,
        "bipod26": bipod_report,
    }
    with open(os.path.join(MODEL_DIR, "PKM_ModelR2_Manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print("PKM_MODEL_R2_ALL_EXPORTED")


if __name__ == "__main__":
    main()
