"""Extract exact LOD1 (18,649-vert, 1-to-1 identical with SKM_MHC_Kaitlin_FaceMesh) geometry
from all 14 UE 5.8 Female MetaHuman Presets into Presets_LOD1/.
Also inspects SKM_MHC_Kaitlin_FaceMesh LOD count & section material mapping.
"""
from __future__ import annotations

import array
import json
import traceback
from pathlib import Path

import unreal as u

PROD_ROOT = Path("F:/FPSGAMEData/ArtProduction/FemaleFaceCustomizer20261130")
OUT_DIR = PROD_ROOT / "Presets_LOD1"
OUT_DIR.mkdir(parents=True, exist_ok=True)

KAITLIN_HEAD_PATH = "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Face/SKM_MHC_Kaitlin_FaceMesh.SKM_MHC_Kaitlin_FaceMesh"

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


def dump_lod(stem: str, skm: u.SkeletalMesh, lod_idx: int) -> dict:
    G = u.GeometryScript_AssetUtils
    Q = u.GeometryScript_MeshQueries
    L = u.GeometryScript_List

    dm, status = G.copy_mesh_from_skeletal_mesh(
        skm,
        u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False, request_tangents=False, ignore_remove_degenerates=True),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=lod_idx),
    )
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_from_skeletal_mesh failed for {skm.get_path_name()} lod={lod_idx}")

    _, plist, _ = Q.get_all_vertex_positions(dm, False)
    pts_arr = L.convert_vector_list_to_array(plist)
    pos_f = array.array("f")
    for p in pts_arr:
        pos_f.append(float(p.x))
        pos_f.append(float(p.y))
        pos_f.append(float(p.z))

    _, tlist, _ = Q.get_all_triangle_indices(dm, False)
    tris_arr = L.convert_triangle_list_to_array(tlist)
    tri_i = array.array("i")
    for t in tris_arr:
        tri_i.append(int(t.x))
        tri_i.append(int(t.y))
        tri_i.append(int(t.z))

    (OUT_DIR / f"{stem}_pos.f32").write_bytes(pos_f.tobytes())
    (OUT_DIR / f"{stem}_tri.i32").write_bytes(tri_i.tobytes())
    return {"verts": len(pts_arr), "tris": len(tris_arr)}


def main() -> None:
    report = {"kaitlin_lods": [], "presets": {}, "errors": []}

    kaitlin = u.load_asset(KAITLIN_HEAD_PATH)
    for lod_i in range(8):
        try:
            info = dump_lod(f"kaitlin_lod{lod_i}", kaitlin, lod_i)
            report["kaitlin_lods"].append({"lod": lod_i, **info})
        except Exception:
            break
    print("KAITLIN_LODS:", json.dumps(report["kaitlin_lods"]), flush=True)

    sub = u.get_editor_subsystem(u.MetaHumanCharacterEditorSubsystem)
    for name in FEMALE_PRESETS:
        pkg = f"/MetaHumanCharacter/Optional/Presets/{name}.{name}"
        ch = u.load_asset(pkg)
        if not ch:
            report["errors"].append(f"Cannot load {pkg}")
            continue
        added = False
        actor = None
        try:
            added = sub.try_add_object_to_edit(ch)
            if not added:
                report["errors"].append(f"try_add_object_to_edit failed {name}")
                continue
            actor = sub.spawn_meta_human_actor(ch, True)
            face_skm = None
            if actor:
                for comp in actor.get_components_by_class(u.SkeletalMeshComponent):
                    skm = comp.get_skeletal_mesh_asset()
                    if not skm:
                        continue
                    if "face" in comp.get_name().lower() or "face" in skm.get_name().lower():
                        face_skm = skm
                        break
            if not face_skm:
                report["errors"].append(f"No face skm {name}")
                continue
            info = dump_lod(f"preset_{name}", face_skm, 1)
            report["presets"][name] = info
            print(f"LOD1_EXTRACTED {name}: {info}", flush=True)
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

    (OUT_DIR / "lod1_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("LOD1_EXTRACT_DONE", len(report["presets"]), "errors=", len(report["errors"]), flush=True)


if __name__ == "__main__":
    main()
