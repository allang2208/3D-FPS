"""Extract Kaitlin face mesh, materials, groom transfer sources, and all 14 UE 5.8 Female MetaHuman Presets.

Pure Python stdlib (no numpy inside UE Python). Saves compact raw binary + JSON metadata
into F:/FPSGAMEData/ArtProduction/FemaleFaceCustomizer20261130/Presets/.
"""
from __future__ import annotations

import array
import json
import traceback
from pathlib import Path

import unreal as u

PROD_ROOT = Path("F:/FPSGAMEData/ArtProduction/FemaleFaceCustomizer20261130")
OUT_DIR = PROD_ROOT / "Presets"
OUT_DIR.mkdir(parents=True, exist_ok=True)

KAITLIN_HEAD_PATH = "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Face/SKM_MHC_Kaitlin_FaceMesh.SKM_MHC_Kaitlin_FaceMesh"
KAITLIN_BODY_PATH = "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base.SK_Kaitlin_Base"

FEMALE_PRESETS = [
    "Ada",
    "Aera",
    "Aoi",
    "Asha",
    "Celeste",
    "Etta",
    "Grace",
    "Jelena",
    "Lani",
    "Sook-ja",
    "Sunita",
    "Tuya",
    "Vivian",
    "Zuri",
]

GROOM_PROBE_LIST = [
    ("Hair", "long_straight", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/Hair_L_Straight", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/Hair_L_Straight_Binding"),
    ("Hair", "long_bangs", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_L_StraightBangs/Hair_L_StraightBangs", None),
    ("Hair", "low_ponytail", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_LowPonytail/Hair_S_LowPonytail", None),
    ("Hair", "updo_bun", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_Updo/Hair_S_Updo", None),
    ("Hair", "updo_buns", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_UpdoBuns/Hair_S_UpdoBuns", None),
    ("Hair", "updo_braids", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_UpdoBraids/Hair_S_UpdoBraids", None),
    ("Hair", "bob_straight", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_M_BobStraight/Hair_M_BobStraight", None),
    ("Hair", "bob_bangs", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_M_BobBangs/Hair_M_BobBangs", None),
    ("Hair", "bob_curly", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_M_BobCurly/Hair_M_BobCurly", None),
    ("Hair", "pixie", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_Pixie/Hair_S_Pixie", None),
    ("Hair", "side_swept_mid", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_M_SideSweptFringe/Hair_M_SideSweptFringe", None),
    ("Hair", "bob_layered", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_BobLayered/Hair_S_BobLayered", None),
    ("Eyebrows", "default", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/Eyebrows_L_Shaded", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/Eyebrows_L_Shaded_Binding"),
    ("Eyebrows", "slight_arch", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_SlightArch/Eyebrows_M_SlightArch", None),
    ("Eyebrows", "fine", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_Fine/Eyebrows_M_Fine", None),
    ("Eyebrows", "flat_thin", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_S_FlatThin/Eyebrows_S_FlatThin", None),
    ("Eyebrows", "natural", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_Natural/Eyebrows_M_Natural", None),
    ("Eyebrows", "shaded_m", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_Shaded/Eyebrows_M_Shaded", None),
    ("Eyelashes", "thick_curl", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/Eyelashes_L_ThickCurl", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/Eyelashes_L_ThickCurl_Binding"),
    ("Eyelashes", "curl", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_L_Curl/Eyelashes_L_Curl", None),
    ("Eyelashes", "slight_curl", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_L_SlightCurl/Eyelashes_L_SlightCurl", None),
    ("Eyelashes", "fine", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_S_Fine/Eyelashes_S_Fine", None),
    ("Eyelashes", "thin", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_S_Thin/Eyelashes_S_Thin", None),
    ("Eyelashes", "sparse", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_S_Sparse/Eyelashes_S_Sparse", None),
]


def save_mesh_bin(stem: str, skm: u.SkeletalMesh) -> dict:
    G = u.GeometryScript_AssetUtils
    Q = u.GeometryScript_MeshQueries
    M = u.GeometryScript_Materials
    L = u.GeometryScript_List

    dm, status = G.copy_mesh_from_skeletal_mesh(
        skm,
        u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(),
        u.GeometryScriptMeshReadLOD(lod_index=0),
    )
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_from_skeletal_mesh failed for {skm.get_path_name()}")

    _, plist, _ = Q.get_all_vertex_positions(dm, False)
    pts_arr = L.convert_vector_list_to_array(plist)
    pos_f = array.array("f")
    min_z, max_z = 1e9, -1e9
    for p in pts_arr:
        pos_f.append(float(p.x))
        pos_f.append(float(p.y))
        pos_f.append(float(p.z))
        if p.z < min_z:
            min_z = float(p.z)
        if p.z > max_z:
            max_z = float(p.z)

    _, tlist, _ = Q.get_all_triangle_indices(dm, False)
    tris_arr = L.convert_triangle_list_to_array(tlist)
    tri_i = array.array("i")
    for t in tris_arr:
        tri_i.append(int(t.x))
        tri_i.append(int(t.y))
        tri_i.append(int(t.z))

    _, mlist, _ = M.get_all_triangle_material_i_ds(dm)
    mats_arr = L.convert_index_list_to_array(mlist)
    tmat_i = array.array("i", (int(x) for x in mats_arr))

    # Material ID vertex index ranges (verify exact MetaHuman slice alignment!)
    mat_vert_ranges = {}
    for ti in range(len(tris_arr)):
        mid = int(tmat_i[ti])
        a, b, c = int(tri_i[3 * ti]), int(tri_i[3 * ti + 1]), int(tri_i[3 * ti + 2])
        lo, hi = min(a, b, c), max(a, b, c)
        if mid not in mat_vert_ranges:
            mat_vert_ranges[mid] = [lo, hi]
        else:
            if lo < mat_vert_ranges[mid][0]:
                mat_vert_ranges[mid][0] = lo
            if hi > mat_vert_ranges[mid][1]:
                mat_vert_ranges[mid][1] = hi

    (OUT_DIR / f"{stem}_pos.f32").write_bytes(pos_f.tobytes())
    (OUT_DIR / f"{stem}_tri.i32").write_bytes(tri_i.tobytes())
    (OUT_DIR / f"{stem}_mat.i32").write_bytes(tmat_i.tobytes())

    slot_names = [str(s.material_slot_name) for s in skm.materials]
    slot_mats = [s.material_interface.get_path_name() if s.material_interface else None for s in skm.materials]
    meta = {
        "mesh_name": skm.get_name(),
        "verts": len(pts_arr),
        "tris": len(tris_arr),
        "slots": slot_names,
        "slot_mats": slot_mats,
        "mat_vert_ranges": mat_vert_ranges,
        "z_range": [round(min_z, 3), round(max_z, 3)],
    }
    (OUT_DIR / f"{stem}_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def inspect_material(path: str) -> dict:
    mi = u.load_asset(path)
    if not mi:
        return {"error": f"missing {path}"}
    mel = u.MaterialEditingLibrary
    parent = None
    try:
        p = mi.get_editor_property("parent")
        parent = p.get_path_name() if p else None
    except Exception:
        pass
    out = {"class": mi.get_class().get_name(), "parent": parent, "scalars": {}, "vectors": {}, "switches": {}}
    try:
        for n in mel.get_scalar_parameter_names(mi):
            out["scalars"][str(n)] = round(float(mel.get_material_instance_scalar_parameter_value(mi, n)), 4)
        for n in mel.get_vector_parameter_names(mi):
            v = mel.get_material_instance_vector_parameter_value(mi, n)
            out["vectors"][str(n)] = [round(v.r, 3), round(v.g, 3), round(v.b, 3), round(v.a, 3)]
        for n in mel.get_static_switch_parameter_names(mi):
            out["switches"][str(n)] = bool(mel.get_material_instance_static_switch_parameter_value(mi, n))
    except Exception as ex:
        out["err"] = str(ex)
    return out


def main() -> None:
    report = {"kaitlin": {}, "body_mats": [], "materials": {}, "grooms": {}, "presets": {}, "errors": []}

    kaitlin = u.load_asset(KAITLIN_HEAD_PATH)
    if not kaitlin:
        raise RuntimeError(f"Cannot load {KAITLIN_HEAD_PATH}")
    k_meta = save_mesh_bin("kaitlin_head", kaitlin)
    k_meta["existing_morph_count"] = len(kaitlin.get_all_morph_target_names())
    report["kaitlin"] = k_meta
    print("KAITLIN_HEAD_EXTRACTED", json.dumps(k_meta), flush=True)

    # Also save reference GroomHead meshes (Legacy01, Legacy02, MH_Groom_Head) for transfer-source verification
    for tag, rpath in [
        ("ref_legacy01", "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy01"),
        ("ref_legacy02", "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy02"),
        ("ref_mh_groom_head", "/MetaHumanCharacter/Optional/Grooms/GroomMesh/MH_Groom_Head"),
    ]:
        rm = u.load_asset(rpath)
        if rm:
            report[tag] = save_mesh_bin(tag, rm)

    body = u.load_asset(KAITLIN_BODY_PATH)
    if body:
        for idx, s in enumerate(body.materials):
            mi = s.material_interface
            mp = mi.get_path_name() if mi else None
            report["body_mats"].append({"idx": idx, "slot": str(s.material_slot_name), "mat": mp})
            if mp:
                report["materials"][f"body_{idx}_{s.material_slot_name}"] = inspect_material(mp.split(".")[0])

    for label, mpath in [
        ("face_lod1", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Face/Materials/MI_Face_Skin_Baked_LOD1"),
        ("eye_l", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Face/Materials/MI_EyeL_Baked"),
        ("eye_r", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Face/Materials/MI_EyeR_Baked"),
        ("kaitlin_hair", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/MI_WI_Hair_L_Straight_Hair"),
        ("kaitlin_brow", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/MI_WI_Eyebrows_L_Shaded_Hair"),
        ("kaitlin_brow_facial", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/MI_WI_Eyebrows_L_Shaded_Facial_Hair"),
        ("kaitlin_lash", "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Grooms/MI_WI_Eyelashes_L_ThickCurl_Hair"),
    ]:
        report["materials"][label] = inspect_material(mpath)

    # Probe all candidate female grooms + inspect their official WardrobeItem / Binding reference mesh!
    eal = u.EditorAssetLibrary
    ar = u.AssetRegistryHelpers.get_asset_registry()
    for cat, key, gpath, bpath in GROOM_PROBE_LIST:
        g = u.load_asset(gpath)
        info = {"path": gpath, "loaded": bool(g)}
        if g:
            try:
                b = g.get_editor_property("hair_groups_info")
                info["groups"] = len(b) if b else 0
            except Exception:
                pass
            try:
                # Inspect bounding box of groom in its authored coordinate space!
                # Check WardrobeItem binding in /MetaHumanCharacter/Optional/Grooms/Bindings/
                gname = gpath.rsplit("/", 1)[-1]
                wi_dir = f"/MetaHumanCharacter/Optional/Grooms/Bindings"
                bind_candidates = []
                if bpath:
                    bind_candidates.append(bpath)
                else:
                    # Search all assets in /MetaHumanCharacter/Optional/Grooms/Bindings containing gname
                    for ap in eal.list_assets(wi_dir, recursive=True, include_folder=False):
                        if gname in ap:
                            bind_candidates.append(ap.split(".")[0])
                info["official_bindings"] = []
                for bp in bind_candidates[:3]:
                    bo = u.load_asset(bp)
                    if bo:
                        src_skm = bo.get_editor_property("source_skeletal_mesh")
                        tgt_skm = bo.get_editor_property("target_skeletal_mesh")
                        info["official_bindings"].append({
                            "binding": bp,
                            "source_skm": src_skm.get_path_name() if src_skm else None,
                            "target_skm": tgt_skm.get_path_name() if tgt_skm else None,
                        })
            except Exception as ex:
                info["bind_err"] = str(ex)
        report["grooms"][f"{cat}/{key}"] = info
        print(f"GROOM_PROBED {cat}/{key}: {info.get('official_bindings')}", flush=True)

    # Extract all 14 Female MetaHuman presets
    sub = u.get_editor_subsystem(u.MetaHumanCharacterEditorSubsystem)
    for name in FEMALE_PRESETS:
        pkg = f"/MetaHumanCharacter/Optional/Presets/{name}.{name}"
        ch = u.load_asset(pkg)
        if not ch:
            report["errors"].append(f"Cannot load preset {pkg}")
            continue
        added = False
        actor = None
        try:
            added = sub.try_add_object_to_edit(ch)
            if not added:
                report["errors"].append(f"try_add_object_to_edit failed for {name}")
                continue
            actor = sub.spawn_meta_human_actor(ch, True)
            face_skm = None
            if actor:
                for comp in actor.get_components_by_class(u.SkeletalMeshComponent):
                    skm = comp.get_skeletal_mesh_asset()
                    if not skm:
                        continue
                    cname = comp.get_name().lower()
                    sname = skm.get_name().lower()
                    if "face" in cname or "head" in cname or "face" in sname or "head" in sname:
                        face_skm = skm
                        break
            if not face_skm:
                report["errors"].append(f"No face skm for {name}")
                continue
            pmeta = save_mesh_bin(f"preset_{name}", face_skm)
            report["presets"][name] = {k: v for k, v in pmeta.items() if k != "slot_mats"}
            print(f"FEMALE_PRESET_EXTRACTED {name}: verts={pmeta['verts']} tris={pmeta['tris']} z={pmeta['z_range']}", flush=True)
        except Exception:
            report["errors"].append(f"{name}: {traceback.format_exc()}")
        finally:
            if actor:
                try:
                    actor.destroy_actor()
                except Exception:
                    pass
            if added:
                try:
                    sub.remove_object_to_edit(ch)
                except Exception:
                    pass

    (OUT_DIR / "extract_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("FEMALE_EXTRACT_DONE", len(report["presets"]), "presets,", len(report["errors"]), "errors", flush=True)


if __name__ == "__main__":
    main()
