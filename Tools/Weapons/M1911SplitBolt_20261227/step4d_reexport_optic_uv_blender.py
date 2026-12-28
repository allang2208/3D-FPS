"""Step 4d (Game R3): Re-export SM_SB2_MicroReflex_M1911_LOD{0,1,2}.fbx with explicit named UV0 'UVMap'
on SB2_Optic_ReticleQuad (fixing Blender 5.1 bmesh.uv.verify() empty layer name dropped during join())
and clean canonical slot names ['M_SB2_OpticHousing', 'M_SB2_OpticGlass', 'M_SB2_OpticReticle'].
Asserts exact [0,1]x[0,1] UV0 coverage on Slot 2 AFTER bpy.ops.object.join()!
"""
import json
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector

MM = 0.001
PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227")
BAKED_BLEND = PROD / "Model_R2" / "M1911_SB2_Baked4K_Master.blend"
GAME_DIR = PROD / "Game_R3"
OPTIC_FBX_DIR = GAME_DIR / "FBX_Optic"
OPTIC_ORIGIN_MM = Vector((0.0, 19.0, 47.9))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

with bpy.data.libraries.load(str(BAKED_BLEND), link=False) as (src_d, dst_d):
    dst_d.objects = ["SB2_07_BuiltinOptic_Base", "SB2_08a_BuiltinOptic_Lens"]

opt_base, opt_lens = dst_d.objects[0], dst_d.objects[1]
scene.collection.objects.link(opt_base)
scene.collection.objects.link(opt_lens)

# Clear preloaded materials so names have zero .001 suffixes
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m, do_unlink=True)

m_opt_housing = bpy.data.materials.new("M_SB2_OpticHousing")
m_opt_glass   = bpy.data.materials.new("M_SB2_OpticGlass")
m_opt_reticle = bpy.data.materials.new("M_SB2_OpticReticle")

opt_base.data.materials.clear(); opt_base.data.materials.append(m_opt_housing)
opt_lens.data.materials.clear(); opt_lens.data.materials.append(m_opt_glass)
for o in (opt_base, opt_lens):
    for p in o.data.polygons:
        p.material_index = 0
    if not o.data.uv_layers:
        o.data.uv_layers.new(name="UVMap")
    else:
        o.data.uv_layers[0].name = "UVMap"

M_OPTIC = Matrix.Rotation(math.pi * 0.5, 4, "Z") @ Matrix.Translation(-OPTIC_ORIGIN_MM * MM)
for o in (opt_base, opt_lens):
    o.data.transform(M_OPTIC @ o.matrix_world)
    o.matrix_world = Matrix.Identity(4)

lxs = [v.co.x * 1000.0 for v in opt_lens.data.vertices]
RET_X_MM = 0.5 * (min(lxs) + max(lxs)) - 0.15
RET_Z_MM = 7.00
RET_HALF_W = 6.60
RET_HALF_H = 6.20

bm_r = bmesh.new()
uv_r = bm_r.loops.layers.uv.new("UVMap")   # EXPLICIT name matching opt_base/opt_lens 'UVMap'!
v0 = bm_r.verts.new((RET_X_MM * MM, +RET_HALF_W * MM, (RET_Z_MM - RET_HALF_H) * MM))
v1 = bm_r.verts.new((RET_X_MM * MM, -RET_HALF_W * MM, (RET_Z_MM - RET_HALF_H) * MM))
v2 = bm_r.verts.new((RET_X_MM * MM, -RET_HALF_W * MM, (RET_Z_MM + RET_HALF_H) * MM))
v3 = bm_r.verts.new((RET_X_MM * MM, +RET_HALF_W * MM, (RET_Z_MM + RET_HALF_H) * MM))
f_ret = bm_r.faces.new((v0, v1, v2, v3))
for lp, uv in zip(f_ret.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
    lp[uv_r].uv = uv
bmesh.ops.triangulate(bm_r, faces=bm_r.faces)
me_ret = bpy.data.meshes.new("SB2_Optic_ReticleQuad")
bm_r.to_mesh(me_ret); bm_r.free()
me_ret.materials.append(m_opt_reticle)
opt_ret = bpy.data.objects.new("SB2_Optic_ReticleQuad", me_ret)
scene.collection.objects.link(opt_ret)

optic_lod_files = []
for lod_idx, ratio in [(0, 1.0), (1, 0.55), (2, 0.28)]:
    dups = []
    for src_o in (opt_base, opt_lens, opt_ret):
        d = src_o.copy(); d.data = src_o.data.copy()
        scene.collection.objects.link(d)
        if ratio < 1.0 and src_o != opt_ret and len(d.data.polygons) > 30:
            md = d.modifiers.new("Dec", "DECIMATE")
            md.decimate_type = "COLLAPSE"; md.ratio = ratio; md.use_collapse_triangulate = True
            bpy.ops.object.select_all(action="DESELECT"); d.select_set(True); bpy.context.view_layer.objects.active = d
            bpy.ops.object.modifier_apply(modifier=md.name)
        mt = d.modifiers.new("Tri", "TRIANGULATE")
        mt.keep_custom_normals = True
        bpy.ops.object.select_all(action="DESELECT"); d.select_set(True); bpy.context.view_layer.objects.active = d
        bpy.ops.object.modifier_apply(modifier=mt.name)
        dups.append(d)

    bpy.ops.object.select_all(action="DESELECT")
    for d in dups:
        d.select_set(True)
    bpy.context.view_layer.objects.active = dups[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = f"SM_SB2_MicroReflex_M1911_LOD{lod_idx}"

    # STRICT ASSERTION: Verify Slot 2 (M_SB2_OpticReticle) UV0 spans exact [0,1]x[0,1]!
    uv_data = joined.data.uv_layers["UVMap"].data
    ret_polys = [p for p in joined.data.polygons if p.material_index == 2]
    assert len(ret_polys) == 2, f"Expected 2 reticle tris on LOD{lod_idx}, got {len(ret_polys)}"
    us = [uv_data[li].uv.x for p in ret_polys for li in p.loop_indices]
    vs = [uv_data[li].uv.y for p in ret_polys for li in p.loop_indices]
    assert min(us) == 0.0 and max(us) == 1.0 and min(vs) == 0.0 and max(vs) == 1.0, f"Bad reticle UVs: u={us} v={vs}"
    print(f"LOD{lod_idx}_RETICLE_UV_VERIFIED u=[{min(us)},{max(us)}] v=[{min(vs)},{max(vs)}] mats={[m.name for m in joined.data.materials]}", flush=True)

    out_p = OPTIC_FBX_DIR / f"SM_SB2_MicroReflex_M1911_LOD{lod_idx}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_p), use_selection=True, use_mesh_modifiers=True,
        mesh_smooth_type="FACE", use_tspace=True, axis_forward="-Y", axis_up="Z",
        global_scale=1.0, apply_unit_scale=True, path_mode="STRIP",
    )
    optic_lod_files.append({"lod": lod_idx, "file": str(out_p), "tris": len(joined.data.polygons), "bytes": out_p.stat().st_size})
    me_j = joined.data
    bpy.data.objects.remove(joined, do_unlink=True); bpy.data.meshes.remove(me_j, do_unlink=True)

man_p = GAME_DIR / "optic_manifest.json"
man = json.loads(man_p.read_text(encoding="utf-8"))
man["lods"] = optic_lod_files
man_p.write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")
print("STEP4D_OPTIC_UV_REEXPORT_OK", flush=True)
