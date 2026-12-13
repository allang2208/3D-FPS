"""SE(3) Rigid-Attachment-Preserving 3P Belt Refitter for `ue_bandit_tunic`.
Fits ALL 4 wearable 3P belts (Tactical, Quiver, Melee, Arcane) x BOTH bodies (Jason, Kaitlin) x 3 LODs
against the REAL authored `tunic_{Jason,Kaitlin}_world.json.gz` outer surface (oiled-leather O-ring waist belt,
knotted rawhide waist cord, right-hip leather utility pouch, left-hip dagger sheath, and 4-panel split tasset skirt)!
"""
import gzip
import json
import sys
from pathlib import Path
import numpy as np

ROOT = Path(r"D:\FPS3D\FPSGAME")
sys.path.insert(0, str(ROOT / "Tools/ArchmageRobe20261208"))
from bm_geom import find_native_body
from refit_belts_archmage import (
    DELIVERIES,
    MO,
    build_envelope_from_meshes,
    refit_single_lod,
    shift_quiver_motion,
)

AUTH = Path(r"F:/FPSGAMEData/ArtProduction/BanditMarksmanSet20261209/Tunic/Authored")
PANTS_AUTH = Path(r"F:/FPSGAMEData/ArtProduction/BanditMarksmanSet20261209/Pants/Authored")
OUT_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/BanditMarksmanSet20261209/BeltFits")
GEO_OUT = OUT_ROOT / "Geometry"
GEO_OUT.mkdir(parents=True, exist_ok=True)


def read_doc(fp: Path):
    raw = fp.read_bytes()
    return json.loads(gzip.decompress(raw) if fp.suffix == ".gz" else raw)


def main():
    manifest = {"profile": "ue_bandit_tunic", "records": []}
    envelopes = {}
    for body_low, rig in (("jason", "Jason"), ("kaitlin", "Kaitlin")):
        body_d = json.loads(find_native_body(rig).read_text(encoding="utf-8"))
        tunic_d = read_doc(AUTH / f"tunic_{rig}_world.json.gz")
        pants_d = read_doc(PANTS_AUTH / f"pants_{rig}.json.gz")
        pel = next(b["position"] for b in body_d["bones"] if b["name"] == "pelvis")
        cx, cy = float(pel[0]), float(pel[1])

        b_pts = np.asarray(body_d["positions"], dtype=np.float32)
        b_tris = np.asarray(body_d["triangles"], dtype=np.int32)
        p_pts = np.asarray(pants_d["positions"], dtype=np.float32)
        p_tris = np.asarray(pants_d["triangles"], dtype=np.int32)
        r_pts = np.asarray(tunic_d["positions"], dtype=np.float32)
        r_tris = np.asarray(tunic_d["triangles"], dtype=np.int32)
        raw_env, sm_env = build_envelope_from_meshes([(b_pts, b_tris, True), (p_pts, p_tris, True), (r_pts, r_tris, True)], cx, cy)
        envelopes[rig] = (cx, cy, raw_env, sm_env)
        print(f"Built BanditTunic 3D waist/pouch/sheath envelope for {rig}: pelvis=({cx:.2f}, {cy:.2f})", flush=True)

    for belt_id, (short_name, deliv_fp) in DELIVERIES.items():
        deliv = json.loads(deliv_fp.read_text(encoding="utf-8-sig"))
        rec_by_body = {r["body"]: r for r in deliv["records"]}
        for body_low, rig in (("jason", "Jason"), ("kaitlin", "Kaitlin")):
            cx, cy, raw_env, sm_env = envelopes[rig]
            src_rec = rec_by_body[rig]
            mo_items = MO["items"] if body_low == "jason" else MO["body_variants"]["kaitlin"]["items"]
            base_qm = mo_items[belt_id].get("quiver_motion")
            q_out = base_qm["outward"] if base_qm else None
            src_lods = [json.loads(Path(row["file"]).read_text(encoding="utf-8-sig")) for row in src_rec["lods"]]

            out_dir = GEO_OUT / short_name / rig / "ue_bandit_tunic"
            out_dir.mkdir(parents=True, exist_ok=True)
            lod_files, lod0_stats, locked_qshift = [], None, None
            for lod_i, src_d in enumerate(src_lods):
                new_d, st = refit_single_lod(
                    src_d, raw_env, sm_env, cx, cy, 0.0, 0.52, 0.62, 1.22,
                    quiver_outward=q_out, forced_quiver_shift=locked_qshift,
                )
                fp = out_dir / f"LOD{lod_i}.json"
                fp.write_text(json.dumps(new_d, separators=(",", ":")), encoding="utf-8")
                lod_files.append(str(fp))
                if lod_i == 0:
                    lod0_stats = st
                    locked_qshift = st["quiver_shift_cm"]

            qm_out = shift_quiver_motion(base_qm, lod0_stats["quiver_shift_cm"]) if (base_qm and lod0_stats["quiver_shift_cm"]) else None
            print(
                f"  {short_name:8s} {rig:7s} ue_bandit_tunic | worst={lod0_stats['worst_clear_cm']:+6.3f}cm "
                f"pen={lod0_stats['pen_pct']:5.2f}% strapMed={lod0_stats['strap_med_cm']:+5.2f}cm "
                f"rigid={lod0_stats['rigid_assemblies']:2d}",
                flush=True,
            )
            manifest["records"].append({
                "belt_id": belt_id,
                "short_name": short_name,
                "body": rig,
                "profile": "ue_bandit_tunic",
                "shirt_id": "ue_bandit_tunic",
                "source_skel_mesh": mo_items[belt_id]["rig_meshes"][rig],
                "lods": lod_files,
                "stats_lod0": lod0_stats,
                "quiver_motion": qm_out,
            })

    man_fp = OUT_ROOT / "refit_manifest.json"
    man_fp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nBM_8_BELT_REFITS_DONE -> {man_fp}", flush=True)


if __name__ == "__main__":
    main()
