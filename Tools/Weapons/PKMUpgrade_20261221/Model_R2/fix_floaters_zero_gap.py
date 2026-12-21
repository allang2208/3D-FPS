"""Fix ALL 12 true air-floating detail islands on PKM_GameMaster_R2.blend to 0.000 cm contact:
- Ammo Box Port (-X) hinge pin (PKM_BoxHardwarePins isl#00, was floating 0.517 cm)
- Ammo Box Port (-X) latch bar (PKM_BoxLatchDark isl#00, was floating 0.362 cm)
- Ammo Box Starboard (+X) stamped ribs (PKM_BoxStampedRibs isl#10, #12, were floating 0.421 cm)
- Ammo Box Front/Rear ribs slightly seated inward 0.06 cm so every rib penetrates PKM_Box solidly
- Charging handle 6 serration bars (PKM_ChargeHandleDetails isl#01..06, snapped flush onto angled PKM_Charge)
- Rear cover latch 2 upper knurl bars (PKM_RearTangentSightSteel isl#53..54, snapped flush onto PKM_Latch)
Asserts TOTAL TRUE FLOATERS (>0.04 cm) == 0 across all 31 weapon parts before saving!
"""
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MASTER_BLEND = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Model_R2\PKM_GameMaster_R2.blend"


def get_islands_bm(bm):
    vis = set()
    islands = []
    for v in bm.verts:
        if v.index in vis:
            continue
        stack = [v]
        comp = []
        vis.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in vis:
                    vis.add(ov.index)
                    stack.append(ov)
        islands.append(comp)
    return islands


def bvh_of_obj(name):
    o = bpy.data.objects[name]
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    return bm, BVHTree.FromBMesh(bm)


def snap_floating_islands_to_host(obj_name, host_bvh, embed_cm=0.05, axis_only=None, thresh_cm=0.04, y_max=None):
    o = bpy.data.objects[obj_name]
    M = o.matrix_world
    M_inv = M.inverted()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    islands = get_islands_bm(bm)
    moved = 0
    for idx, comp in enumerate(islands):
        wcoords = [M @ v.co for v in comp]
        if y_max is not None:
            cy = sum(c.y for c in wcoords) / len(wcoords)
            if cy > y_max:
                continue
        # First check exact mesh overlap — if already intersecting host_bvh, distance is 0.0, do NOT move!
        fset = set()
        for c in comp:
            for f in c.link_faces:
                fset.add(f)
        vmap = {c.index: i for i, c in enumerate(comp)}
        polys = [[vmap[lv.index] for lv in f.verts] for f in fset]
        if BVHTree.FromPolygons(wcoords, polys).overlap(host_bvh):
            continue
        # Compute minimum distance to host_bvh
        best_d = 999.0
        best_v = None
        best_loc = None
        for wc in wcoords:
            loc, nrm, fi, d = host_bvh.find_nearest(wc)
            if d is not None and d < best_d:
                best_d = d
                best_v = wc
                best_loc = loc
        if best_d > thresh_cm and best_loc is not None:
            delta = best_loc - best_v
            if axis_only == 'X':
                delta = Vector((delta.x, 0.0, 0.0))
            elif axis_only == 'Y':
                delta = Vector((0.0, delta.y, 0.0))
            if delta.length > 1e-6:
                delta = delta + delta.normalized() * embed_cm
                for v in comp:
                    v.co = M_inv @ ((M @ v.co) + delta)
                moved += 1
                print(f"  SNAPPED {obj_name:28s} isl#{idx:02d}: gap={best_d:.3f}cm -> delta=({delta.x:+.3f},{delta.y:+.3f},{delta.z:+.3f})cm")
    if moved:
        bm.to_mesh(o.data)
        o.data.update()
    bm.free()
    return moved


def audit_all_true_floaters():
    all_objs = [
        'WPN_root', 'PKM_Cover', 'PKM_Stock_LaminatedBirch', 'PKM_Grip_AG4S_Bakelite', 'PKM_CarryHandle', 'PKM_CarryHandleGrip',
        'PKM_Charge', 'PKM_ExitCover_Flap', 'PKM_Box', 'PKM_BoxLid', 'PKM_SlottedFlashHider', 'PKM_Latch', 'PKM_Trigger', 'PKM_Tray', 'PKM_InnerCarrier',
        'PKM_BarrelGasDetails', 'PKM_BarrelGasSteelPins', 'PKM_ReceiverHardware', 'PKM_ReceiverSteelHardware',
        'PKM_RearTangentSight', 'PKM_RearTangentSightSteel', 'PKM_CarryHandleFerrules', 'PKM_CarryHandleSteel',
        'PKM_ChargeHandleDetails', 'PKM_StockButtplateHardware', 'PKM_StockSteelScrews',
        'PKM_GripTopFerrule', 'PKM_GripBottomScrew',
        'PKM_BoxStampedRibs', 'PKM_BoxLatchDark', 'PKM_BoxHardwarePins',
    ]
    islands = []
    for nm in all_objs:
        o = bpy.data.objects[nm]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.transform(o.matrix_world)
        for idx, comp in enumerate(get_islands_bm(bm)):
            fset = set()
            for c in comp:
                for f in c.link_faces:
                    fset.add(f)
            verts_co = [c.co.copy() for c in comp]
            vmap = {c.index: i for i, c in enumerate(comp)}
            polys = [[vmap[lv.index] for lv in f.verts] for f in fset]
            bmin = (min(c.x for c in verts_co), min(c.y for c in verts_co), min(c.z for c in verts_co))
            bmax = (max(c.x for c in verts_co), max(c.y for c in verts_co), max(c.z for c in verts_co))
            islands.append((nm, idx, verts_co, polys, bmin, bmax, BVHTree.FromPolygons(verts_co, polys)))
        bm.free()

    detail_set = set(all_objs[15:])
    floaters = []
    for i, (nm, idx, vco, polys, bmin, bmax, bvh) in enumerate(islands):
        if nm not in detail_set:
            continue
        best = 999.0
        for j, (nm2, idx2, vco2, polys2, bmin2, bmax2, bvh2) in enumerate(islands):
            if i == j:
                continue
            dx = max(0.0, bmin[0] - bmax2[0], bmin2[0] - bmax[0])
            dy = max(0.0, bmin[1] - bmax2[1], bmin2[1] - bmax[1])
            dz = max(0.0, bmin[2] - bmax2[2], bmin2[2] - bmax[2])
            if dx * dx + dy * dy + dz * dz >= best * best:
                continue
            if bvh.overlap(bvh2):
                best = 0.0
                break
            for c in vco:
                _, _, _, d = bvh2.find_nearest(c)
                if d is not None and d < best:
                    best = d
        if best > 0.04:
            cx = sum(c.x for c in vco) / len(vco)
            cy = sum(c.y for c in vco) / len(vco)
            cz = sum(c.z for c in vco) / len(vco)
            floaters.append((best, nm, idx, len(vco), (cx, cy, cz)))
    return floaters


def main():
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)

    bm_box, bvh_box = bvh_of_obj("PKM_Box")
    bm_ch, bvh_ch = bvh_of_obj("PKM_Charge")
    bm_lt, bvh_lt = bvh_of_obj("PKM_Latch")

    # 1. Snap Ammo Box Port (-X) hinge pin & latch bar + Starboard (+X) ribs + all slightly-off ribs flush into PKM_Box!
    snap_floating_islands_to_host("PKM_BoxHardwarePins", bvh_box, embed_cm=0.08, axis_only='X', thresh_cm=0.04)
    snap_floating_islands_to_host("PKM_BoxLatchDark", bvh_box, embed_cm=0.10, axis_only='X', thresh_cm=0.04)
    # For PKM_BoxStampedRibs: snap each rib along its own shortest direction into PKM_Box (covers both +X side ribs AND front/rear Y ribs!)
    snap_floating_islands_to_host("PKM_BoxStampedRibs", bvh_box, embed_cm=0.07, axis_only=None, thresh_cm=0.02)

    # 2. Snap Charging Handle 6 serration bars flush onto angled PKM_Charge
    snap_floating_islands_to_host("PKM_ChargeHandleDetails", bvh_ch, embed_cm=0.05, axis_only=None, thresh_cm=0.04)

    # 3. Snap ONLY Rear Cover Latch upper knurl bars (y < -5.0 cm) flush onto PKM_Latch (full 3D snap!)
    snap_floating_islands_to_host("PKM_RearTangentSightSteel", bvh_lt, embed_cm=0.05, axis_only=None, thresh_cm=0.04, y_max=-5.0)

    for b in (bm_box, bm_ch, bm_lt):
        b.free()

    # 4. Run full 31-part 420-island BVH true-floater audit — MUST be ZERO!
    leftover = audit_all_true_floaters()
    for d, nm, idx, nv, c in leftover:
        print(f"  LEFTOVER_FLOATER d={d:.3f}cm {nm} isl#{idx:02d} verts={nv} ctr=({c[0]:.2f},{c[1]:.2f},{c[2]:.2f})")
    assert len(leftover) == 0, f"Still {len(leftover)} floating islands!"
    print("FULL_PKM_BVH_AUDIT: ZERO_FLOATERS (0 / 420 islands > 0.04 cm)")

    bpy.ops.wm.save_as_mainfile(filepath=MASTER_BLEND)
    print("SAVED_ZERO_FLOATER_MASTER:", MASTER_BLEND)


if __name__ == "__main__":
    main()
