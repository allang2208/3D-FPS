"""Quick measure of M1911 grip angle, front-strap curve, dust-cover profile, trigger guard, and M_N9_Walnut bounds
so our CNC Titanium-Tungsten frame & forged-carbon grip panels match SK_N9_Manny + SM_M1911_GripSurface to 0.1 mm.
"""
import json, math
from pathlib import Path
import bpy

SK_SINGLE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolFamily_20261217\Game_R3\Export\M1911\Single\SK_N9_Manny.fbx")
OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\RefExport\m1911_grip_profile.json")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SK_SINGLE), use_custom_normals=True, ignore_leaf_bones=False)
mesh_obj = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
me = mesh_obj.data
mw = mesh_obj.matrix_world
vgs = {vg.index: vg.name for vg in mesh_obj.vertex_groups}

def get_mat_pts(mat_sub, vg_allow=None):
    pts = []
    for p in me.polygons:
        mn = me.materials[p.material_index].name if p.material_index < len(me.materials) and me.materials[p.material_index] else ""
        if mat_sub.lower() not in mn.lower():
            continue
        for vi in p.vertices:
            if vg_allow:
                best_g, best_w = "", 0.0
                for g in me.vertices[vi].groups:
                    if g.weight > best_w:
                        best_w = g.weight; best_g = vgs.get(g.group, "")
                if best_g not in vg_allow:
                    continue
            pts.append(mw @ me.vertices[vi].co)
    return pts

chassis_pts = get_mat_pts("M_N9_Chassis", {"WPN_root"})
walnut_pts = get_mat_pts("M_N9_Walnut", {"WPN_root"})
mag_pts = get_mat_pts("M_N9_Magazine", {"WPN_SOCKET_Magazine"})

# Slice grip by Z every 10mm from -95 to +10
grip_z_slices = {}
for z in range(-95, 15, 10):
    ch = [p for p in chassis_pts if abs(p.z * 1000 - z) <= 3.0 and p.y * 1000 > -15.0]
    wa = [p for p in walnut_pts if abs(p.z * 1000 - z) <= 3.0]
    mg = [p for p in mag_pts if abs(p.z * 1000 - z) <= 3.0]
    rec = {}
    if ch:
        rec["chassis_x"] = [round(min(v.x for v in ch)*1000, 2), round(max(v.x for v in ch)*1000, 2)]
        rec["chassis_y"] = [round(min(v.y for v in ch)*1000, 2), round(max(v.y for v in ch)*1000, 2)]
    if wa:
        rec["walnut_x"] = [round(min(v.x for v in wa)*1000, 2), round(max(v.x for v in wa)*1000, 2)]
        rec["walnut_y"] = [round(min(v.y for v in wa)*1000, 2), round(max(v.y for v in wa)*1000, 2)]
    if mg:
        rec["mag_x"] = [round(min(v.x for v in mg)*1000, 2), round(max(v.x for v in mg)*1000, 2)]
        rec["mag_y"] = [round(min(v.y for v in mg)*1000, 2), round(max(v.y for v in mg)*1000, 2)]
    if rec:
        grip_z_slices[str(z)] = rec

# Dust cover slices along Y from -145 to -5
dust_y_slices = {}
for y in range(-145, 0, 10):
    ch = [p for p in chassis_pts if abs(p.y * 1000 - y) <= 4.0]
    if ch:
        dust_y_slices[str(y)] = {
            "x": [round(min(v.x for v in ch)*1000, 2), round(max(v.x for v in ch)*1000, 2)],
            "z": [round(min(v.z for v in ch)*1000, 2), round(max(v.z for v in ch)*1000, 2)],
        }

# Compute grip axis angle from magazine front/centerline at z=-20 vs z=-80
if "-25" in grip_z_slices and "-85" in grip_z_slices and "chassis_y" in grip_z_slices["-25"] and "chassis_y" in grip_z_slices["-85"]:
    y1 = grip_z_slices["-25"]["chassis_y"][0]
    y2 = grip_z_slices["-85"]["chassis_y"][0]
    ang_deg = math.degrees(math.atan2(y2 - y1, 60.0))
else:
    ang_deg = 17.5

res = {"grip_angle_deg": round(ang_deg, 3), "grip_z_slices": grip_z_slices, "dust_y_slices": dust_y_slices}
OUT.write_text(json.dumps(res, indent=2), encoding="utf-8")
print(json.dumps(res, indent=2))
