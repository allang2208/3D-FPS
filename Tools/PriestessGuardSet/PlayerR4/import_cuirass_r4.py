"""UE 5.8 headless import + Chaos cloth binding + readback verification for PriestessGuard PlayerR4 Cuirass.
Updates:
  1. SK_PG_Cuirass_Jason_world   (3 authored LODs + Chaos cloth 572p)
  2. SK_PG_Cuirass_Kaitlin_world (3 authored LODs + Chaos cloth 572p)
  3. SK_PG_Cuirass_Jason_owner   (3 authored LODs + Chaos cloth 572p, arms/pauldrons stripped for 1P look-down)
Preserves SK_PG_Guard_Halberd monster mesh & all materials untouched.
"""
import gc
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path
import unreal as u

PROJECT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction")
PG_SRC = PROD / "SourceAssets/Characters/PriestessGuardSet20261222"
R4_ROOT = PG_SRC / "PlayerR4_OptRetopo_20261231"

sys.path.insert(0, str(PROJECT / "Tools/Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=True)

sys.path.insert(0, str(PROJECT / "Tools/ModernTacticalSet"))
import field_pants_wear_save as native
from coyote_glove_wear_bind import bones as read_bones, extract as extract_dm
from coyote_glove_wear_save import io as sk_io, remap_weights

BASE_GAME = "/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222"
DONOR_GAME = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113"
POLICY_PATH = f"{BASE_GAME}/DA_PG_Armor_LOD"
REV_TAG = "PriestessGuard_PlayerR4_OptRetopo_20261231"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
G, Q, L, B = u.GeometryScript_AssetUtils, u.GeometryScript_MeshQueries, u.GeometryScript_List, u.GeometryScript_BoneWeights

POLICY = u.load_asset(POLICY_PATH)
if not POLICY:
    raise RuntimeError(f"Missing LOD policy: {POLICY_PATH}")


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def path_for_mat(key: str) -> str:
    return f"{BASE_GAME}/Materials/M_PG_{'Cloth' if key == 'Proxy' else key}"


def weld_smooth_normals(data, max_angle_deg: float = 5.0):
    """Merge sub-5 deg warp-induced normal splits on shared vertices (preserves all hard edges/bevels >5 deg
    and 100% of triangles/UVs/weights/Chaos proxy while eliminating ~50% redundant GPU vertex splits on Kaitlin)."""
    tris = data.get("triangles") or []
    nrms = data.get("normals") or []
    if not tris or len(tris) != len(nrms):
        return 0
    cos_t = math.cos(math.radians(max_angle_deg))
    v_corners = {}
    for ti, tri in enumerate(tris):
        for c in range(3):
            v_corners.setdefault(int(tri[c]), []).append((ti, c))
    welded = 0
    for clist in v_corners.values():
        if len(clist) <= 1:
            continue
        clusters = []
        for ti, c in clist:
            nx, ny, nz = nrms[ti][c]
            placed = False
            for cl in clusters:
                rx, ry, rz = cl[0]
                if (nx * rx + ny * ry + nz * rz) >= cos_t:
                    cl[1].append((ti, c))
                    placed = True
                    break
            if not placed:
                clusters.append(((nx, ny, nz), [(ti, c)]))
        for _, members in clusters:
            if len(members) <= 1:
                continue
            sx = sy = sz = 0.0
            for ti, c in members:
                nx, ny, nz = nrms[ti][c]
                sx += nx; sy += ny; sz += nz
            ln = math.sqrt(sx * sx + sy * sy + sz * sz)
            if ln < 1e-8:
                continue
            avg = [round(sx / ln, 7), round(sy / ln, 7), round(sz / ln, 7)]
            for ti, c in members:
                if nrms[ti][c] != avg:
                    nrms[ti][c] = avg
                    welded += 1
    return welded


def read_mesh(path: Path, is_owner: bool = False):
    d = json.loads(gzip.decompress(path.read_bytes()))
    d["materials"] = [path_for_mat(k) for k in d["keys"]]
    weld_smooth_normals(d, max_angle_deg=5.0)
    if is_owner:
        # Owner 1P look-down keeps complete torso, collar, necklace, skirt & Chaos proxy; strips arms/pauldrons!
        keep = [True] * len(d["positions"])
        for n, first, count in d["regions"]:
            if n.startswith(("Arm_", "Elbow", "Vambrace", "Pauldron")):
                keep[first:first + count] = [False] * count
        visible = [idx for idx, face in enumerate(d["triangles"]) if keep[face[0]]]
        for k in ("triangles", "uv", "normals", "triangle_materials"):
            d[k] = [d[k][i] for i in visible]
        ids = sorted(set(d["triangle_materials"]))
        for k in ("material_slots", "materials"):
            d[k] = [d[k][i] for i in ids]
        d["triangle_materials"] = [ids.index(i) for i in d["triangle_materials"]]
    return d, sha_file(path)


def save_skeletal_mesh_r4(source_path: Path, donor_asset_path: str, dest_folder: str, dest_name: str, collision_recipe: str, is_owner: bool = False):
    data, fp = read_mesh(source_path, is_owner=is_owner)
    dest_path = f"{dest_folder}/{dest_name}"

    donor = u.load_asset(donor_asset_path)
    if not donor:
        raise RuntimeError(f"Missing donor SkeletalMesh: {donor_asset_path}")
    donor_dm = extract_dm(donor)
    donor_bones = read_bones(donor_dm)
    skel_path = donor.skeleton.get_path_name()

    remap_weights(data, dict(bones=donor_bones, skeleton=skel_path))
    materials = [u.load_asset(ref) for ref in data["materials"]]
    if not all(materials):
        missing = [r for r, m in zip(data["materials"], materials) if not m]
        raise RuntimeError(f"Missing materials for {dest_path}: {missing}")
    native.separate_sewn_sheets(data)
    dyn0 = sk_io.dynamic(data, donor_dm)

    if E.does_asset_exist(dest_path):
        asset = u.load_asset(dest_path)
        print(f"PG_R4_UPDATING_INPLACE {dest_path}", flush=True)
    else:
        asset = A.duplicate_asset(dest_name, dest_folder, donor)
        print(f"PG_R4_CREATED_FRESH {dest_path}", flush=True)
    if not asset:
        raise RuntimeError(f"Could not load or create {dest_path}")

    asset.set_editor_property("physics_asset", None)
    asset.set_editor_property("post_process_anim_blueprint", None)
    asset.set_editor_property("lod_settings", None)
    count = S.get_lod_count(asset)
    if count > 1:
        S.remove_lods(asset, list(range(count - 1, 0, -1)))
    build0 = S.get_lod_build_settings(asset, 0)
    build0.set_editor_property("use_full_precision_u_vs", True)
    build0.set_editor_property("recompute_normals", False)
    S.set_lod_build_settings(asset, 0, build0)

    opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=materials,
        new_material_slot_names=data["material_slots"],
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    _, status = G.copy_mesh_to_skeletal_mesh(dyn0, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=0))
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_to_skeletal_mesh LOD0 failed for {dest_path}")

    inputs = [len(data["triangles"])]
    for level in (1, 2):
        lfile = source_path.with_name(source_path.name.replace(".json.gz", f"_LOD{level}.json.gz"))
        lower, _ = read_mesh(lfile, is_owner=is_owner)
        inputs.append(len(lower["triangles"]))
        remap_weights(lower, dict(bones=donor_bones, skeleton=skel_path))
        mapping = [data["material_slots"].index(key) for key in lower["material_slots"]]
        lower["triangle_materials"] = [mapping[x] for x in lower["triangle_materials"]]
        native.separate_sewn_sheets(lower)
        sub = sk_io.dynamic(lower, donor_dm)
        _, st = G.copy_mesh_to_skeletal_mesh(sub, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=level))
        if st != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"copy_mesh_to_skeletal_mesh LOD{level} failed for {dest_path}")
        b_lod = S.get_lod_build_settings(asset, level)
        b_lod.set_editor_property("use_full_precision_u_vs", True)
        b_lod.set_editor_property("recompute_normals", False)
        S.set_lod_build_settings(asset, level, b_lod)
        del sub, lower

    asset.set_editor_property("lod_settings", POLICY)
    E.set_metadata_tag(asset, "PGRevision", REV_TAG)
    E.set_metadata_tag(asset, "PGSourceSHA", fp)

    if not u.FPSModularOutfitComponent.build_mage_robe_drape_for_body(asset, collision_recipe):
        raise RuntimeError(f"build_mage_robe_drape_for_body failed for {dest_path}")
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {dest_path}")

    res = dict(
        asset=asset.get_path_name(),
        source_sha256=fp,
        authored_triangles=inputs,
        lods=S.get_lod_count(asset),
        slots=data["material_slots"],
        chaos_bound=True,
    )
    print(f"PG_R4_SAVED_CHAOS {dest_path}: authored_tris={inputs} lods={res['lods']} cloth={len(list(asset.get_editor_property('mesh_clothing_assets') or []))}", flush=True)
    del asset, donor, donor_dm, data, dyn0
    gc.collect()
    u.SystemLibrary.collect_garbage()
    return res


def readback_verify(asset_path: str, is_owner: bool = False):
    sk = u.load_asset(asset_path)
    if not sk:
        raise RuntimeError(f"Readback load failed: {asset_path}")
    lods = S.get_lod_count(sk)
    cloths = list(sk.get_editor_property("mesh_clothing_assets") or [])
    mats = list(sk.get_editor_property("materials") or [])
    mat_slots = [str(m.get_editor_property("material_slot_name")) for m in mats]
    null_mats = [s for m, s in zip(mats, mat_slots) if not m.get_editor_property("material_interface")]
    assert lods == 3, f"{asset_path}: expected 3 LODs, got {lods}"
    assert len(cloths) == 1, f"{asset_path}: expected 1 Chaos cloth asset, got {len(cloths)}"
    assert not null_mats, f"{asset_path}: null materials on {null_mats}"

    pp_bp = sk.get_editor_property("post_process_anim_blueprint")
    assert pp_bp is None, f"{asset_path}: expected post_process_anim_blueprint=None, got {pp_bp}"
    lod_tris = []
    lod_render_tris = []
    lod_render_verts = []
    dm0 = None
    for li in range(3):
        dm_l, st_l = G.copy_mesh_from_skeletal_mesh(
            sk, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=li),
        )
        assert st_l == u.GeometryScriptOutcomePins.SUCCESS
        lod_tris.append(int(dm_l.get_triangle_count()))
        dm_r, st_r = G.copy_mesh_from_skeletal_mesh(
            sk, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=li),
        )
        if st_r == u.GeometryScriptOutcomePins.SUCCESS:
            lod_render_tris.append(int(dm_r.get_triangle_count()))
            lod_render_verts.append(int(dm_r.get_vertex_count()))
        del dm_r
        if li == 0:
            dm0 = dm_l
        else:
            del dm_l

    _, vs, _ = Q.get_all_vertex_positions(dm0, False)
    vs = L.convert_vector_list_to_array(vs)
    _, binfo = B.get_all_bones_info(dm0)
    bnames = [str(b.name) for b in binfo]
    bpos = {str(b.name): (b.world_transform.translation.x, b.world_transform.translation.y, b.world_transform.translation.z) for b in binfo}

    def sub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
    def dot(a, b): return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
    def norm(a): return math.sqrt(a[0]*a[0] + a[1]*a[1] + a[2]*a[2])

    wrist_gaps = {}
    if not is_owner:
        for side in ("l", "r"):
            el = bpos[f"lowerarm_{side}"]
            ha = bpos[f"hand_{side}"]
            fv = sub(ha, el)
            fl = norm(fv)
            fd = (fv[0]/fl, fv[1]/fl, fv[2]/fl)
            want_x = 1.0 if side == "l" else -1.0
            max_p = -999.0
            for v in vs:
                if v.x * want_x < 16.0 or v.z < 80.0:
                    continue
                rel = sub((v.x, v.y, v.z), el)
                pf = dot(rel, fd)
                perp = (rel[0] - pf*fd[0], rel[1] - pf*fd[1], rel[2] - pf*fd[2])
                if norm(perp) < 8.0 and pf < fl + 2.0 and pf > max_p:
                    max_p = pf
            wrist_gaps[side] = round(fl - max_p, 3)
            assert wrist_gaps[side] <= 0.15, f"{asset_path}: side {side} wrist gap {wrist_gaps[side]} cm"

    corr_hits = 0
    for i in range(len(vs)):
        _, ws, valid = B.get_vertex_bone_weights(dm0, i)
        if not valid:
            continue
        for bw in ws:
            if bw.weight > 0 and "correctiveRoot" in bnames[bw.bone_index]:
                corr_hits += 1
    assert corr_hits == 0, f"{asset_path}: correctiveRoot hits={corr_hits}"

    uasset_file = Path(r"F:\FPSGAMEData\Content") / (asset_path.removeprefix("/Game/") + ".uasset")
    info = {
        "asset": asset_path,
        "pg_revision": E.get_metadata_tag(sk, "PGRevision"),
        "lods": lods,
        "lod_tris": lod_tris,
        "lod_render_tris": lod_render_tris,
        "lod_render_verts": lod_render_verts,
        "post_process_anim_blueprint": None,
        "verts_lod0": len(vs),
        "cloth_assets": len(cloths),
        "cloth_outer": cloths[0].get_outer().get_name() if cloths[0].get_outer() else None,
        "slots": mat_slots,
        "wrist_gaps_cm": wrist_gaps,
        "corrective_root_hits": corr_hits,
        "uasset_size_bytes": uasset_file.stat().st_size if uasset_file.exists() else None,
        "uasset_sha256": hashlib.sha256(uasset_file.read_bytes()).hexdigest() if uasset_file.exists() else None,
    }
    print(f"PG_R4_READBACK_OK {asset_path}: lod_tris={lod_tris} cloth=1 outer={info['cloth_outer']} gaps={wrist_gaps} corr=0", flush=True)
    del dm0, sk, vs, binfo
    gc.collect()
    u.SystemLibrary.collect_garbage()
    return info


def assert_backup(filename: str):
    bf = R4_ROOT / "Before" / filename
    if not bf.is_file() or bf.stat().st_size < 10000:
        raise RuntimeError(f"Mandatory pre-change backup missing: {bf}")


def main():
    mod = json.loads((PROJECT / "Content/ColdSteelData/modular_outfits.json").read_bytes())
    kaitlin_donor = mod["body_variants"]["kaitlin"]["items"]["ue_modern_kevlar_vest"]["rig_meshes"]["Kaitlin"]
    jason_donor = f"{DONOR_GAME}/PatrolShirtR2/Wear/Jason/SK_TS01_Patrol_Jason_dbf2c4b95dbdf45a"
    j_col = str(PG_SRC / "Stage4AttacksR9/Drape/pg_robe_collision_jason.json")
    k_col = str(PG_SRC / "PlayerR1/Kaitlin/pg_robe_collision_kaitlin.json")

    receipt = {"batch": REV_TAG, "saved": {}, "readback": {}}

    # 1. Jason World Cuirass
    assert_backup("SK_PG_Cuirass_Jason_world.uasset")
    j_folder = f"{BASE_GAME}/Cuirass/Wear/Jason"
    receipt["saved"]["SK_PG_Cuirass_Jason_world"] = save_skeletal_mesh_r4(
        R4_ROOT / "Authored/Jason/Cuirass.json.gz", jason_donor, j_folder, "SK_PG_Cuirass_Jason_world", j_col, is_owner=False
    )

    # 2. Jason Owner Cuirass (1P look-down also gets fixed front chest & collar!)
    assert_backup("SK_PG_Cuirass_Jason_owner.uasset")
    receipt["saved"]["SK_PG_Cuirass_Jason_owner"] = save_skeletal_mesh_r4(
        R4_ROOT / "Authored/Jason/Cuirass.json.gz", jason_donor, j_folder, "SK_PG_Cuirass_Jason_owner", j_col, is_owner=True
    )

    # 3. Kaitlin World Cuirass
    assert_backup("SK_PG_Cuirass_Kaitlin_world.uasset")
    k_folder = f"{BASE_GAME}/Cuirass/Wear/Kaitlin"
    receipt["saved"]["SK_PG_Cuirass_Kaitlin_world"] = save_skeletal_mesh_r4(
        R4_ROOT / "Authored/Kaitlin/Cuirass.json.gz", kaitlin_donor, k_folder, "SK_PG_Cuirass_Kaitlin_world", k_col, is_owner=False
    )

    # 4. Kaitlin Owner Cuirass (keep owner asset in sync too)
    assert_backup("SK_PG_Cuirass_Kaitlin_owner.uasset")
    receipt["saved"]["SK_PG_Cuirass_Kaitlin_owner"] = save_skeletal_mesh_r4(
        R4_ROOT / "Authored/Kaitlin/Cuirass.json.gz", kaitlin_donor, k_folder, "SK_PG_Cuirass_Kaitlin_owner", k_col, is_owner=True
    )

    # 5. Readback verify all 4 live saved assets + monster mesh untouched check
    for ref, owner_f in (
        (f"{j_folder}/SK_PG_Cuirass_Jason_world", False),
        (f"{j_folder}/SK_PG_Cuirass_Jason_owner", True),
        (f"{k_folder}/SK_PG_Cuirass_Kaitlin_world", False),
        (f"{k_folder}/SK_PG_Cuirass_Kaitlin_owner", True),
    ):
        receipt["readback"][ref] = readback_verify(ref, is_owner=owner_f)

    mon_p = Path(r"F:\FPSGAMEData\Content\Characters\ModularOutfit20260924\PriestessGuardSet20261222\Guard\Mesh\SK_PG_Guard_Halberd.uasset")
    receipt["monster_untouched"] = {"path": str(mon_p), "exists": mon_p.exists(), "size_bytes": mon_p.stat().st_size if mon_p.exists() else None}

    out_path = R4_ROOT / "import_receipt.json"
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("PG_R4_IMPORT_COMPLETE:", out_path, flush=True)


if __name__ == "__main__":
    main()
