"""Build Super 90 4K PBR Hero Speedloader Assets in Blender 5.1 (+0.0 MB VRAM — shares M870 4K PBR Hero material &
SM_M870_Speedloader_Dropped spent drop mesh!):
  1. SK_Super90_Speedloader_Hero_LOD{0,1,2}.fbx (skinned 1:1 to SK_Super90_MW19_Manny's WPN_Shell & WPN_SOCKET_Magazine)
  2. SM_Super90_LoaderGuide_Hero_LOD{0,1,2}.fbx (sculpted CNC beveled funnel fitted to Super90's exact measured receiver port)
"""
from pathlib import Path
import json, sys
import bpy, bmesh
import numpy as np

PRJ = Path(r"D:\FPS3D\FPSGAME")
sys.path.insert(0, str(PRJ / "Tools/M870_MW19_Game_20261222"))
import build_m870_speedloader_hero as hero

MANNY_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Super90_MW22_20261222\MannyRig\SK_Super90_MW19_Manny.blend")
OUT_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Super90_MW22_20261222\Speedloader_Hero")
OUT_SRC.mkdir(parents=True, exist_ok=True)
PROBE = json.loads((PRJ / "Work/Super90_MW22_20261222/Probe/super90_probe.json").read_text(encoding="utf8"))
M870_TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221\Speedloader_Hero_20261222\Textures_4K")


def build_super90_loader_guide_bmesh(detail=2):
    """Build sleek CNC beveled loading funnel matching exact live SM_Super90_LoaderGuide receiver underside footprint."""
    bm = bmesh.new()
    gb = PROBE["guide_old"]
    # UE cm -> Blender meters (x, -y, z) * 0.01
    p_min_ue = np.array(gb["min"], dtype="d")
    p_max_ue = np.array(gb["max"], dtype="d")
    xmin, xmax = p_min_ue[0] * 0.01, p_max_ue[0] * 0.01
    ymin, ymax = -p_max_ue[1] * 0.01, -p_min_ue[1] * 0.01
    zmin, zmax = p_min_ue[2] * 0.01, p_max_ue[2] * 0.01
    half_x = 0.5 * (xmax - xmin)
    yc = 0.5 * (ymin + ymax)
    ylen = 0.5 * (ymax - ymin)
    zc = 0.5 * (zmin + zmax)

    # 1. Sculpted satin-anodized side cheeks hugging Benelli M4 receiver flanks + flared brushed-steel entry wings
    cheek_x = max(0.0175, half_x - 0.0028)
    for sx in (-1.0, 1.0):
        hero.add_box(bm, (sx * cheek_x, yc, zc + 0.0018), (0.0028, ylen * 0.94, 0.0080), 0, bevel_w=0.0012 if detail >= 1 else 0.0)
        hero.add_box(bm, (sx * (cheek_x - 0.0027), yc - 0.004, zmin + 0.0046), (0.0030, ylen * 0.80, 0.0040), 1,
                     bevel_w=0.0010 if detail >= 1 else 0.0, rot_euler=(0.0, sx * 0.28, 0.0))
        if detail >= 1:
            hero.add_box(bm, (sx * (cheek_x + 0.0025), yc, zc + 0.0025), (0.0009, ylen * 0.70, 0.0030), 1, bevel_w=0.0003)
            if detail == 2:
                for yb in (ymin + 0.016, yc, ymax - 0.016):
                    hero.add_cyl_axis(bm, (sx * (cheek_x + 0.0027), yb, zc + 0.0026), 0.0021, 0.0022, "X", 6, 1, smooth=False)

    # 2. Chamfered brushed-steel rear feed ramp + front tie bridge + crimson entry-lip index bar
    hero.add_box(bm, (0.0, ymin + 0.009, zmin + 0.0062), (cheek_x - 0.0017, 0.0090, 0.0032), 1,
                 bevel_w=0.0010 if detail >= 1 else 0.0, rot_euler=(0.38, 0.0, 0.0))
    hero.add_box(bm, (0.0, ymax - 0.006, zmax - 0.0036), (cheek_x - 0.0013, 0.0056, 0.0028), 0,
                 bevel_w=0.0008 if detail >= 1 else 0.0)
    if detail >= 1:
        hero.add_box(bm, (0.0, ymin + 0.0025, zmin + 0.0042), (0.0110, 0.0015, 0.0012), 3, bevel_w=0.0003)

    hero.finalize_bmesh_uvs(bm, scale=16.0)
    return bm


def main():
    bpy.ops.wm.open_mainfile(filepath=str(MANNY_BLEND), load_ui=False)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    for o in list(bpy.data.objects):
        if o != arm:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)

    p_bc = M870_TEX_DIR / "T_M870_Speedloader_BC.png"
    p_nrm = M870_TEX_DIR / "T_M870_Speedloader_N.png"
    p_orm = M870_TEX_DIR / "T_M870_Speedloader_ORM.png"
    mats = hero.make_pbr_materials(p_bc, p_nrm, p_orm)

    M_shell = arm.matrix_world @ arm.data.bones["WPN_Shell"].matrix_local
    M_mag = arm.matrix_world @ arm.data.bones["WPN_SOCKET_Magazine"].matrix_local

    manifest = {"shared_material": "/Game/Weapons/M870_MW19_20261222/Speedloader/M_M870_Speedloader_Hero",
                "shared_drop_mesh": "/Game/Weapons/M870_MW19_20261222/Speedloader/SM_M870_Speedloader_Dropped",
                "skeletal": [], "guide": []}
    lod_cfg = [(0, 48, 32, 2), (1, 28, 20, 1), (2, 16, 12, 0)]

    # 1. SK_Super90_Speedloader_Hero (3 Non-Nanite LODs skinned 1:1 to SK_Super90_MW19_Manny)
    for li, s_tube, s_plun, det in lod_cfg:
        bm_t = hero.build_speedloader_tube_bmesh(segs=s_tube, detail=det, include_shell_preview=True)
        bm_p = hero.build_speedloader_plunger_bmesh(segs=s_plun, detail=det)
        bmesh.ops.transform(bm_t, matrix=M_shell, verts=bm_t.verts[:])
        bmesh.ops.transform(bm_p, matrix=M_mag, verts=bm_p.verts[:])
        me = bpy.data.meshes.new(f"SK_Super90_Speedloader_Hero_LOD{li}")
        for m in mats:
            me.materials.append(m)
        n_t = len(bm_t.verts)
        bm_all = bmesh.new()
        for src_bm in (bm_t, bm_p):
            tmp = bpy.data.meshes.new("_tmp")
            src_bm.to_mesh(tmp)
            bm_all.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
            src_bm.free()
        bm_all.to_mesh(me)
        bm_all.free()
        me.update()
        ob = bpy.data.objects.new(f"SK_Super90_Speedloader_Hero_LOD{li}", me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = arm
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        ob.vertex_groups.new(name="WPN_Shell").add(list(range(0, n_t)), 1.0, "REPLACE")
        ob.vertex_groups.new(name="WPN_SOCKET_Magazine").add(list(range(n_t, len(me.vertices))), 1.0, "REPLACE")
        fbx_p = OUT_SRC / f"SK_Super90_Speedloader_Hero_LOD{li}.fbx"
        hero.export_fbx_clean([arm, ob], fbx_p, is_skeletal=True)
        manifest["skeletal"].append({"lod": li, "file": str(fbx_p), "tris": len(me.polygons), "verts": len(me.vertices)})
        print(f"EXPORTED SK_Super90_Speedloader_Hero_LOD{li}: tris={len(me.polygons)} verts={len(me.vertices)}", flush=True)
        if li > 0:
            bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.meshes.remove(me)

    # 2. SM_Super90_LoaderGuide_Hero (3 Non-Nanite LODs fitted to Super90 port)
    for li, _, _, det in lod_cfg:
        bm_g = build_super90_loader_guide_bmesh(detail=det)
        me_g = bpy.data.meshes.new(f"SM_Super90_LoaderGuide_Hero_LOD{li}")
        for m in mats:
            me_g.materials.append(m)
        bm_g.to_mesh(me_g)
        bm_g.free()
        me_g.update()
        ob_g = bpy.data.objects.new(f"SM_Super90_LoaderGuide_Hero_LOD{li}", me_g)
        bpy.context.scene.collection.objects.link(ob_g)
        fbx_g = OUT_SRC / f"SM_Super90_LoaderGuide_Hero_LOD{li}.fbx"
        hero.export_fbx_clean([ob_g], fbx_g, is_skeletal=False)
        manifest["guide"].append({"lod": li, "file": str(fbx_g), "tris": len(me_g.polygons), "verts": len(me_g.vertices)})
        print(f"EXPORTED SM_Super90_LoaderGuide_Hero_LOD{li}: tris={len(me_g.polygons)} verts={len(me_g.vertices)}", flush=True)
        if li > 0:
            bpy.data.objects.remove(ob_g, do_unlink=True)
            bpy.data.meshes.remove(me_g)

    blend_out = OUT_SRC / "Super90_Speedloader_Hero_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    manifest["master_blend"] = str(blend_out)
    (OUT_SRC / "speedloader_hero_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"SUPER90_SPEEDLOADER_HERO_DONE -> {blend_out}", flush=True)


if __name__ == "__main__":
    main()
