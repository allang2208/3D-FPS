"""Exact GeometryScript UE-cm authoring of re-raked SM_AKM_StableAntiSlipRearGrip & SM_PhantomRearGrip
with native UE 5.8 3-LOD reduction and strict bounding-box / triangle-count assertions.
Zero FBX/Interchange scale ambiguity!"""
import array, json
from pathlib import Path
import unreal as u

GRIP_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMTacticalDirectR3_20261223\RearGrips")
OUT_REC  = Path(r"D:\FPS3D\FPSGAME\Work\AKM_TacticalAndGripFix_20261223\reargrips_reimport_receipt.json")

E   = u.EditorAssetLibrary
SM  = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
AU  = u.GeometryScript_AssetUtils
ED  = u.GeometryScript_MeshEdits
LU  = u.GeometryScript_List
MATS = u.GeometryScript_Materials
NRM = u.GeometryScript_Normals
UVS = u.GeometryScript_UVs


def pick(result, cls):
    return next(x for x in result if isinstance(x, cls)) if isinstance(result, tuple) else result


def ids(fn, *args):
    return LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList))


def build_dm_from_bin(bin_path: Path):
    raw = bin_path.read_bytes()
    nl = raw.index(b"\n")
    head = json.loads(raw[:nl].decode("utf-8"))
    nv = int(head["vertices"])
    nt = int(head["triangles"])
    nuv = int(head["uv_sets"])
    mv = memoryview(raw)[nl + 1:]
    off = 0

    def take(tp, count):
        nonlocal off
        arr = array.array(tp)
        nb = count * arr.itemsize
        arr.frombytes(mv[off:off + nb])
        off += nb
        return arr

    pos = take("f", nv * 3)
    idx = take("I", nt * 3)
    nrm = take("f", nt * 9)
    mids = take("H", nt)
    uvs = [take("f", nt * 6) for _ in range(nuv)]

    # Weld coincident vertices cleanly while guarding non-manifold edges (proven R3 pattern)
    key_to_v = {}
    pos_list = []
    used_dir = set()
    tri_list = []
    for ti in range(nt):
        w_tri = []
        for k in range(3):
            vi = idx[ti * 3 + k]
            pk = (round(pos[vi * 3], 4), round(pos[vi * 3 + 1], 4), round(pos[vi * 3 + 2], 4))
            wi = key_to_v.get(pk)
            if wi is None:
                wi = len(pos_list)
                key_to_v[pk] = wi
                pos_list.append((pos[vi * 3], pos[vi * 3 + 1], pos[vi * 3 + 2]))
            w_tri.append(wi)
        a, b, c = w_tri[0], w_tri[1], w_tri[2]
        if a == b or b == c or c == a:
            continue
        if (a, b) in used_dir or (b, c) in used_dir or (c, a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
        used_dir.add((a, b)); used_dir.add((b, c)); used_dir.add((c, a))
        tri_list.append((a, b, c, ti))

    dm = u.DynamicMesh()
    UVS.set_num_uv_sets(dm, nuv)

    verts_in = LU.convert_array_to_vector_list([u.Vector(p[0], p[1], p[2]) for p in pos_list])
    v_ids = ids(ED.add_vertices_to_mesh, dm, verts_in, True)
    tris_in = LU.convert_array_to_triangle_list([
        u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for (a, b, c, _) in tri_list
    ])
    t_ids = ids(ED.add_triangles_to_mesh, dm, tris_in, 0, True)
    assert len(t_ids) == len(tri_list) and not any(t < 0 for t in t_ids), f"Add tris failed on {bin_path.name}"

    for tid, (_, _, _, orig_i) in zip(t_ids, tri_list):
        MATS.set_triangle_material_id(dm, tid, int(mids[orig_i]), True)
        b9 = orig_i * 9
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9],     nrm[b9 + 1], nrm[b9 + 2])
        gn.vector1 = u.Vector(nrm[b9 + 3], nrm[b9 + 4], nrm[b9 + 5])
        gn.vector2 = u.Vector(nrm[b9 + 6], nrm[b9 + 7], nrm[b9 + 8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        b6 = orig_i * 6
        for ch, ch_arr in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ch_arr[b6],     ch_arr[b6 + 1])
            guv.uv1 = u.Vector2D(ch_arr[b6 + 2], ch_arr[b6 + 3])
            guv.uv2 = u.Vector2D(ch_arr[b6 + 4], ch_arr[b6 + 5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)

    return dm, head


def main():
    jobs = [
        ("Stable",  "/Game/Weapons/StableRearGripV2_20261214/AKM/SM_AKM_StableAntiSlipRearGrip",
         GRIP_SRC / "SM_AKM_StableAntiSlipRearGrip.bin", [(1.0, 1.0), (0.55, 0.14), (0.25, 0.04)], 8500, -9.80, -9.55),
        ("Phantom", "/Game/Weapons/RearGripFinish20260913/AKM/phantom/SM_PhantomRearGrip",
         GRIP_SRC / "SM_PhantomRearGrip_AKM.bin",        [(1.0, 1.0), (0.30, 0.14), (0.10, 0.04)], 100000, -9.80, -9.50),
    ]
    report = {}
    for gname, asset_path, bin_path, lod_spec, min_lod0, exp_ymin_lo, exp_ymin_hi in jobs:
        assert bin_path.exists(), f"Missing .bin: {bin_path}"
        mesh = u.load_asset(asset_path)
        assert isinstance(mesh, u.StaticMesh), f"Missing existing asset: {asset_path}"
        saved_mats = [mesh.get_material(i) for i in range(len(mesh.static_materials))]
        saved_names = [str(m.material_slot_name) for m in mesh.static_materials]

        dm, head = build_dm_from_bin(bin_path)

        w_opts = u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=saved_mats,
            new_material_slot_names=saved_names,
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
        )
        _, st = AU.copy_mesh_to_static_mesh(dm, mesh, w_opts, u.GeometryScriptMeshWriteLOD())
        assert st == u.GeometryScriptOutcomePins.SUCCESS, f"copy_mesh_to_static_mesh failed: {asset_path}"

        ns = mesh.get_editor_property("nanite_settings")
        ns.enabled = False
        mesh.set_editor_property("nanite_settings", ns)
        mesh.set_editor_property("allow_cpu_access", False)
        SM.remove_collisions(mesh)

        red = u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size = False
        red.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=pct, screen_size=sz)
            for pct, sz in lod_spec
        ]
        SM.set_lods(mesh, red)
        for li in range(SM.get_lod_count(mesh)):
            cfg = SM.get_lod_build_settings(mesh, li)
            cfg.set_editor_property("remove_degenerates", False)
            cfg.set_editor_property("use_full_precision_u_vs", True)
            cfg.set_editor_property("use_high_precision_tangent_basis", True)
            cfg.set_editor_property("recompute_normals", False)
            cfg.set_editor_property("recompute_tangents", True)
            SM.set_lod_build_settings(mesh, li, cfg)

        for mi, mat_i in enumerate(saved_mats):
            if mi < len(mesh.static_materials) and mat_i:
                mesh.set_material(mi, mat_i)

        mesh.modify()
        assert E.save_loaded_asset(mesh, False), f"Save failed: {asset_path}"

        lods = [int(mesh.get_num_triangles(i)) for i in range(mesh.get_num_lods())]
        bb = mesh.get_bounding_box()
        h_cm = float(bb.max.z - bb.min.z)
        w_cm = float(bb.max.x - bb.min.x)
        u.log(f"REARGRIP_REIMPORT_OK {gname} lods={lods} h={h_cm:.2f}cm w={w_cm:.2f}cm bbox_min=({bb.min.x:.2f},{bb.min.y:.2f},{bb.min.z:.2f}) bbox_max=({bb.max.x:.2f},{bb.max.y:.2f},{bb.max.z:.2f})")

        assert lods[0] >= min_lod0, f"{gname} LOD0 too low: {lods}"
        assert len(lods) == 3 and lods[1] >= 2000 and lods[2] >= 1000, f"{gname} bad LOD chain: {lods}"
        assert 9.5 <= h_cm <= 12.0 and 2.5 <= w_cm <= 3.6, f"{gname} bad bounds: h={h_cm} w={w_cm}"
        assert exp_ymin_lo <= bb.min.y <= exp_ymin_hi, f"{gname} re-rake Y_min not applied! got {bb.min.y:.3f}"

        report[asset_path] = {
            "lods": lods,
            "bbox_min": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
            "bbox_max": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
            "mats": [mesh.get_material(i).get_path_name() for i in range(len(mesh.static_materials))],
        }

    OUT_REC.write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log("AKM_REARGRIPS_CLEAN_REIMPORT_DONE")


if __name__ == "__main__":
    main()
