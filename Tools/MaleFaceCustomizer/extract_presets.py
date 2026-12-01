"""Extract UE 5.8 MetaHuman Preset face meshes and inspect SKM_Jason_head + Groom materials.

Pure Python stdlib (no numpy inside UE Python). Saves compact raw binary + JSON metadata
into F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/Presets/.
"""
from __future__ import annotations

import array
import json
import traceback
from pathlib import Path

import unreal as u

PROD_ROOT = Path("F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129")
OUT_DIR = PROD_ROOT / "Presets"
OUT_DIR.mkdir(parents=True, exist_ok=True)

JASON_HEAD_PATH = "/Game/AsianMale_Jason/Mesh/Head/SKM_Jason_head.SKM_Jason_head"
JASON_HAIR_PATH = "/Game/AsianMale_Jason/Character/Grooms/GA_Hair_S_CurlyFade_Jason.GA_Hair_S_CurlyFade_Jason"
JASON_BROW_PATH = "/Game/AsianMale_Jason/Character/Grooms/GA_Eyebrows_M_WideJason.GA_Eyebrows_M_WideJason"

PRESET_NAMES = [
    "Bo",
    "Bruce",
    "Cameron",
    "Dominic",
    "Isaiah",
    "Jorge",
    "Kelvin",
    "Lorenzo",
    "Mateo",
    "Mikel",
    "Omari",
    "Orlando",
    "Trey",
    "Victor",
    "Walter",
    "Aoi",
    "Aera",
    "Tuya",
]


def save_mesh_bin(stem: str, skm: u.SkeletalMesh) -> dict:
    G = u.GeometryScript_AssetUtils
    Q = u.GeometryScript_MeshQueries
    M = u.GeometryScript_Materials
    UV = u.GeometryScript_UVs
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

    sample_uv = []
    ntris = len(tris_arr)
    if ntris > 0:
        step = max(1, ntris // 256)
        for ti in range(0, ntris, step):
            ua, ub, uc, ok = Q.get_triangle_u_vs(dm, 0, ti)
            if ok:
                sample_uv.append([ti, float(ua.x), float(ua.y), float(ub.x), float(ub.y), float(uc.x), float(uc.y)])

    (OUT_DIR / f"{stem}_pos.f32").write_bytes(pos_f.tobytes())
    (OUT_DIR / f"{stem}_tri.i32").write_bytes(tri_i.tobytes())
    (OUT_DIR / f"{stem}_mat.i32").write_bytes(tmat_i.tobytes())

    slot_names = [str(s.material_slot_name) for s in skm.materials]
    meta = {
        "mesh_name": skm.get_name(),
        "verts": len(pts_arr),
        "tris": ntris,
        "slots": slot_names,
        "z_range": [round(min_z, 3), round(max_z, 3)],
        "sample_uv": sample_uv,
    }
    (OUT_DIR / f"{stem}_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def inspect_groom_materials(path: str) -> dict:
    asset = u.load_asset(path)
    if not asset:
        return {"error": f"missing {path}"}
    info = {"path": path, "materials": []}
    try:
        mats = asset.get_editor_property("hair_groups_materials")
        for m in mats:
            mi = m.get_editor_property("material")
            entry = {"slot": str(m.get_editor_property("slot_name")), "material": mi.get_path_name() if mi else None}
            if mi:
                try:
                    entry["scalars"] = [str(n) for n in u.MaterialEditingLibrary.get_scalar_parameter_names(mi)]
                    entry["vectors"] = [str(n) for n in u.MaterialEditingLibrary.get_vector_parameter_names(mi)]
                except Exception as ex:
                    entry["param_err"] = str(ex)
            info["materials"].append(entry)
    except Exception as ex:
        info["err"] = str(ex)
    return info


def main() -> None:
    report = {"jason": {}, "presets": {}, "grooms": {}, "errors": []}

    jason = u.load_asset(JASON_HEAD_PATH)
    if not jason:
        raise RuntimeError("Cannot load SKM_Jason_head")
    j_meta = save_mesh_bin("jason_head", jason)
    j_meta["existing_morph_targets"] = [str(mt.get_name()) for mt in jason.get_editor_property("morph_targets")]
    report["jason"] = {k: v for k, v in j_meta.items() if k != "sample_uv"}
    print("JASON_HEAD_EXTRACTED", json.dumps(report["jason"]), flush=True)

    for key, gp in [
        ("jason_hair", JASON_HAIR_PATH),
        ("jason_brow", JASON_BROW_PATH),
        ("opt_clean", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_Clean/Hair_S_Clean.Hair_S_Clean"),
        ("opt_side_swept", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_SideSweptFringe/Hair_S_SideSweptFringe.Hair_S_SideSweptFringe"),
        ("opt_beard_stubble", "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Beards/Beard_S_Stubble/Beard_S_Stubble.Beard_S_Stubble"),
    ]:
        report["grooms"][key] = inspect_groom_materials(gp)

    sub = u.get_editor_subsystem(u.MetaHumanCharacterEditorSubsystem)
    for name in PRESET_NAMES:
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
                comps = actor.get_components_by_class(u.SkeletalMeshComponent)
                for comp in comps:
                    skm = comp.get_skeletal_mesh_asset()
                    if not skm:
                        continue
                    cname = comp.get_name().lower()
                    sname = skm.get_name().lower()
                    if "face" in cname or "head" in cname or "face" in sname or "head" in sname:
                        face_skm = skm
                        break
            if not face_skm:
                report["errors"].append(f"No face skeletal mesh found on spawned actor for {name}")
                continue
            pmeta = save_mesh_bin(f"preset_{name}", face_skm)
            report["presets"][name] = {k: v for k, v in pmeta.items() if k != "sample_uv"}
            print(f"PRESET_EXTRACTED {name}: verts={pmeta['verts']} tris={pmeta['tris']} slots={pmeta['slots']}", flush=True)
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

    (OUT_DIR / "extract_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("EXTRACT_PRESETS_DONE", len(report["presets"]), "presets,", len(report["errors"]), "errors", flush=True)


if __name__ == "__main__":
    main()
